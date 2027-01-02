"use client";

import Image from "next/image";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { ApiError, ChatErrorCode, ChatMessage, getChatMessages, Source, Step, streamChat } from "@/lib/api";
import { useUi } from "@/lib/ui";
import { Skeleton, SkeletonGroup } from "@/components/Skeleton";
import MessageBubble from "@/components/MessageBubble";
import Suggestions from "@/components/Suggestions";

type ChatBoxProps = {
  workspaceId: string;
  /** The sessions or documents are not known yet. */
  isLoading: boolean;
  activeSessionId: string | null;
  onSessionChange: (sessionId: string | null) => void;
  onSessionsChanged: () => void;
  /** The documents to search in, out of all that can be searched. */
  selectedIds: string[];
  searchableCount: number;
  /** A question from another tab. The user can change it before sending it. */
  draft: string | null;
  onDraftUsed: () => void;
  /** Show something that the AI has created, in the study tab. */
  onOpenStudy: (artifactId: string) => void;
};

const ERROR_TEXT = {
  search_unavailable: "chatErrorSearch",
  model_unavailable: "chatErrorModel",
  internal: "chatErrorInternal",
} as const satisfies Record<ChatErrorCode, string>;

const STARTERS = ["starterSummary", "starterTopics", "starterConcepts"] as const;

const MAX_QUESTION_CHARS = 20_000; // The backend has the same limit in chat/schemas.py
const END_MARGIN = 24; // Pixels from the end that still count as the end

export default function ChatBox({
  workspaceId,
  isLoading,
  activeSessionId,
  onSessionChange,
  onSessionsChanged,
  selectedIds,
  searchableCount,
  draft,
  onDraftUsed,
  onOpenStudy,
}: ChatBoxProps) {
  const { t, language } = useUi();
  const [question, setQuestion] = useState("");
  const questionLength = question.trim().length;
  const isLongQuestion = questionLength > MAX_QUESTION_CHARS * 0.8;
  const isTooLong = questionLength > MAX_QUESTION_CHARS;
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  // The answer while the AI works on it. It joins `messages` when it is complete.
  const [live, setLive] = useState<ChatMessage | null>(null);
  const [isHybridSearch, setIsHybridSearch] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  // Follow the answer as it grows, until the user scrolls up to read something else.
  const followRef = useRef(true);
  const lastTopRef = useRef(0);
  const requestRef = useRef<AbortController | null>(null);
  // The session this box is chatting in, whose messages are already on screen.
  const liveSessionRef = useRef<string | null>(null);

  // With nothing selected, the AI answers from general knowledge and says so itself.
  const allSelected = selectedIds.length > 0 && selectedIds.length === searchableCount;

  const hasMessages = useMemo(() => messages.length > 0, [messages]);
  // Only for the latest answer. Older ones are about what the user has already moved on from.
  const suggestions = live ? [] : messages[messages.length - 1]?.suggestions ?? [];

  useEffect(() => {
    const box = scrollRef.current;
    if (!box || !followRef.current) return;
    // Smooth scrolling cannot keep up with text that grows many times per second.
    box.scrollTo({ top: box.scrollHeight, behavior: live?.content ? "instant" : "smooth" });
  }, [messages, live]);

  const handleScroll = () => {
    const box = scrollRef.current;
    if (!box) return;
    if (box.scrollHeight - box.clientHeight - box.scrollTop < END_MARGIN) followRef.current = true;
    else if (box.scrollTop < lastTopRef.current) followRef.current = false;
    lastTopRef.current = box.scrollTop;
  };

  // Leaving the chat stops the answer.
  useEffect(() => () => requestRef.current?.abort(), []);

  useEffect(() => {
    // The first question of a new chat creates the session. Do not reload what is on screen.
    if (activeSessionId && activeSessionId === liveSessionRef.current) return;
    liveSessionRef.current = null;
    followRef.current = true;
    requestRef.current?.abort();

    let cancelled = false;

    const loadActiveSession = async () => {
      setQuestion("");
      if (!activeSessionId) {
        setMessages([]);
        return;
      }

      setIsLoadingHistory(true);
      try {
        const history = await getChatMessages(activeSessionId, workspaceId);
        if (cancelled) return;
        setMessages(history);
      } catch (err) {
        if (cancelled) return;
        const message = err instanceof Error ? err.message : "Failed to load chat history";
        setMessages([{ role: "assistant", content: `Unable to load chat history: ${message}` }]);
      } finally {
        if (!cancelled) setIsLoadingHistory(false);
      }
    };

    void loadActiveSession();

    return () => {
      cancelled = true;
    };
  }, [activeSessionId, workspaceId]);

  // After the effect above, which empties the input.
  useEffect(() => {
    if (!draft) return;
    setQuestion(draft);
    inputRef.current?.focus();
    onDraftUsed();
  }, [draft, onDraftUsed]);

  const handleNewChat = () => {
    setQuestion("");
    setMessages([]);
    onSessionChange(null);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void send(question);
  };

  const send = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isTyping || trimmed.length > MAX_QUESTION_CHARS) return;

    const controller = new AbortController();
    requestRef.current = controller;
    const searchMode = isHybridSearch ? "hybrid" : "vector";
    const addAnswer = (content: string, sources: Source[] = []) => {
      // The AI can also read a document, or answer at once.
      const searched = steps.some((step) => step.kind === "searching");
      setLive(null);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content, sources, steps, suggestions: nextQuestions, search_mode: searched ? searchMode : undefined },
      ]);
    };
    const showProgress = () => setLive({ role: "assistant", content: answer, steps });

    followRef.current = true;
    setQuestion("");
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setIsTyping(true);

    let answer = "";
    let steps: Step[] = [];
    let sources: Source[] = [];
    let nextQuestions: string[] = [];
    let finished = false;
    showProgress();
    try {
      const events = streamChat(
        trimmed,
        workspaceId,
        activeSessionId,
        searchMode,
        allSelected ? undefined : selectedIds,
        controller.signal,
      );
      for await (const event of events) {
        // Events that were already on their way when the user left this chat.
        if (controller.signal.aborted) return;
        switch (event.type) {
          case "session":
            liveSessionRef.current = event.session_id;
            onSessionChange(event.session_id);
            break;
          case "steps":
            answer = "";
            steps = event.steps;
            showProgress();
            break;
          case "token":
            answer += event.text;
            showProgress();
            break;
          case "sources":
            sources = event.sources;
            break;
          case "suggestions":
            nextQuestions = event.suggestions;
            break;
          case "done":
            finished = true;
            addAnswer(answer, sources);
            break;
          case "error":
            finished = true;
            addAnswer(t(ERROR_TEXT[event.code]));
            break;
        }
      }
      if (!finished) addAnswer(t("chatErrorInternal")); // The connection was lost
    } catch (err) {
      if (controller.signal.aborted) return;
      const isOverBudget = err instanceof ApiError && err.status === 429;
      if (!isOverBudget) console.error(err);
      addAnswer(t(isOverBudget ? "chatErrorBudget" : "chatErrorInternal"));
    } finally {
      // Another question may already be running if the user switched chats.
      if (requestRef.current === controller) {
        requestRef.current = null;
        setIsTyping(false);
        setLive(null);
      }
      onSessionsChanged();
    }
  };

  return (
    <div className="flex h-full flex-col bg-surface-container-lowest overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-3 px-5 py-4 border-b border-outline-variant bg-surface-container-lowest backdrop-blur-sm shrink-0">
        <Image src="/citemate.png" alt="" width={40} height={40} className="shrink-0" />
        <div className="flex-1 min-w-0">
          <h2 className="font-bold text-on-surface text-sm font-headline">{t("chatTitle")}</h2>
          <p className="hidden lg:block text-xs text-on-surface-variant">{t("chatHint")}</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setIsHybridSearch((value) => !value)}
            aria-pressed={isHybridSearch}
            title={t(isHybridSearch ? "hybridOn" : "hybridOff")}
            className={`h-8 inline-flex items-center gap-1.5 rounded-lg border px-2.5 text-xs font-semibold transition-colors ${
              isHybridSearch
                ? "border-primary/30 bg-primary text-on-primary"
                : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:border-primary/30 hover:text-primary"
            }`}
          >
            <span className="material-symbols-outlined text-[16px]">hub</span>
            <span>Hybrid</span>
          </button>
          {/* {hasMessages && (
            <button
              type="button"
              onClick={handleNewChat}
              className="text-xs font-medium text-on-surface-variant hover:text-error transition-colors px-2 py-1 rounded-lg hover:bg-surface-container-low"
            >
              {t("clearChat")}
            </button>
          )} */}
        </div>
      </div>

      {/* Messages */}
      <div
        ref={scrollRef}
        onScroll={handleScroll}
        data-chat-scroll
        className="flex-1 overflow-y-auto px-5 py-4 space-y-4 bg-well"
      >
        {isLoadingHistory || (isLoading && !hasMessages) ? (
          <SkeletonGroup className="space-y-5">
            <Skeleton className="ml-auto h-11 w-2/5 rounded-2xl" />
            <div className="max-w-[78%] space-y-3 rounded-2xl bg-surface-container-lowest p-4">
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-3 w-11/12" />
              <Skeleton className="h-3 w-3/5" />
            </div>
          </SkeletonGroup>
        ) : !hasMessages ? (
          <div className="flex h-full flex-col items-center justify-center py-12 text-center">
            <Image src="/citemate.png" alt="" width={96} height={96} className="mb-4" />
            <h3 className="mb-2 font-headline text-xl font-extrabold text-on-surface">{t("welcomeTitle")}</h3>
            <p className="mb-6 max-w-md text-sm leading-relaxed text-on-surface-variant">
              {t(selectedIds.length > 0 ? "welcomeText" : "welcomeNoDocuments")}
            </p>
            {selectedIds.length > 0 && (
              <div className="w-full max-w-2xl">
                <Suggestions
                  questions={STARTERS.map((key) => t(key))}
                  label={t("suggestions")}
                  onPick={(text) => void send(text)}
                />
              </div>
            )}
          </div>
        ) : (
          <>
            {/* In one list, so an answer keeps its bubble, and what is open in it, when it is done. */}
            {(live ? [...messages, live] : messages).map((message, index) => (
              <MessageBubble
                key={index}
                message={message}
                workspaceId={workspaceId}
                onOpenStudy={onOpenStudy}
                isLive={message === live}
              />
            ))}
            {suggestions.length > 0 && (
              <div className="pl-[42px]">
                <Suggestions
                  questions={suggestions}
                  label={t("suggestions")}
                  onPick={(text) => void send(text)}
                />
              </div>
            )}
          </>
        )}
      </div>

      {/* Input */}
      <div className="px-5 py-4 border-t border-outline-variant bg-surface-container-lowest backdrop-blur-sm shrink-0">
        <form onSubmit={handleSubmit} className="flex gap-2.5 items-end">
          <div className="flex-1 min-w-0">
            <textarea
              ref={inputRef}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                // While typing Vietnamese, Enter can also finish a word.
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  void send(question);
                }
              }}
              placeholder={t("chatPlaceholder")}
              rows={1}
              aria-describedby={isLongQuestion ? "question-length" : undefined}
              aria-invalid={isTooLong}
              className="block w-full [field-sizing:content] rounded-xl border border-outline bg-well px-4 py-[9px] chat-text leading-6 outline-none transition-colors resize-none placeholder:whitespace-nowrap placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/15 aria-[invalid=true]:border-error"
              style={{ minHeight: "44px", maxHeight: "40vh" }}
            />
            {isLongQuestion && (
              <p
                id="question-length"
                className={`mt-1.5 text-xs ${isTooLong ? "font-medium text-error" : "text-on-surface-variant"}`}
              >
                {questionLength.toLocaleString(language)} / {MAX_QUESTION_CHARS.toLocaleString(language)}{" "}
                {t("characters")}
                {isTooLong && ` · ${t("questionTooLong")}`}
              </p>
            )}
          </div>
          <button
            type="submit"
            disabled={isTyping || !question.trim() || isTooLong}
            className="w-11 h-11 flex items-center justify-center rounded-xl bg-primary text-on-primary transition-all hover:bg-primary-dim active:scale-95 disabled:cursor-not-allowed disabled:opacity-50 shrink-0"
            aria-label={t("send")}
          >
            <span className="material-symbols-outlined text-[20px]">send</span>
          </button>
        </form>
        {/* <p className="text-xs text-on-surface-variant mt-2 text-center">
          {t("chatInputHint")}
        </p> */}
      </div>
    </div>
  );
}
