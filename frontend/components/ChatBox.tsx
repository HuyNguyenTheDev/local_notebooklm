"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { ChatErrorCode, ChatMessage, getChatMessages, Source, streamChat } from "@/lib/api";
import { useUi } from "@/lib/ui";
import MessageBubble from "@/components/MessageBubble";

type ChatBoxProps = {
  workspaceId: string;
  activeSessionId: string | null;
  onSessionChange: (sessionId: string | null) => void;
  onSessionsChanged: () => void;
  /** The documents to search in, out of all that can be searched. */
  selectedIds: string[];
  searchableCount: number;
};

const ERROR_TEXT = {
  search_unavailable: "chatErrorSearch",
  model_unavailable: "chatErrorModel",
  internal: "chatErrorInternal",
} as const satisfies Record<ChatErrorCode, string>;

const END_MARGIN = 24; // Pixels from the end that still count as the end

export default function ChatBox({
  workspaceId,
  activeSessionId,
  onSessionChange,
  onSessionsChanged,
  selectedIds,
  searchableCount,
}: ChatBoxProps) {
  const { t } = useUi();
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  // The answer while it is being written. It joins `messages` when it is complete.
  const [draft, setDraft] = useState("");
  // What the AI is doing before it writes, such as searching
  const [activity, setActivity] = useState("");
  const [isHybridSearch, setIsHybridSearch] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);
  // Follow the answer as it grows, until the user scrolls up to read something else.
  const followRef = useRef(true);
  const lastTopRef = useRef(0);
  const requestRef = useRef<AbortController | null>(null);
  // The session this box is chatting in, whose messages are already on screen.
  const liveSessionRef = useRef<string | null>(null);

  // With nothing selected, the AI answers from general knowledge and says so itself.
  const allSelected = selectedIds.length > 0 && selectedIds.length === searchableCount;

  const hasMessages = useMemo(() => messages.length > 0, [messages]);

  useEffect(() => {
    const box = scrollRef.current;
    if (!box || !followRef.current) return;
    // Smooth scrolling cannot keep up with text that grows many times per second.
    box.scrollTo({ top: box.scrollHeight, behavior: draft ? "instant" : "smooth" });
  }, [messages, isTyping, draft]);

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

  const handleNewChat = () => {
    setQuestion("");
    setMessages([]);
    onSessionChange(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || isTyping) return;

    const controller = new AbortController();
    requestRef.current = controller;
    const searchMode = isHybridSearch ? "hybrid" : "vector";
    const addAnswer = (content: string, sources: Source[] = []) =>
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content, sources, search_mode: searched ? searchMode : undefined },
      ]);

    followRef.current = true;
    setQuestion("");
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setIsTyping(true);

    let answer = "";
    let sources: Source[] = [];
    let searched = false; // It can also read a document, or answer at once
    let finished = false;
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
          case "status":
            answer = "";
            setDraft("");
            searched ||= event.status === "searching";
            setActivity(
              event.status === "reading"
                ? `${t("readingDocument")} ${event.filename}`
                : `${t("searchingDocuments")} ${event.query}`,
            );
            break;
          case "token":
            answer += event.text;
            setDraft(answer);
            break;
          case "sources":
            sources = event.sources;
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
      console.error(err);
      addAnswer(t("chatErrorInternal"));
    } finally {
      // Another question may already be running if the user switched chats.
      if (requestRef.current === controller) {
        requestRef.current = null;
        setIsTyping(false);
        setDraft("");
        setActivity("");
      }
      onSessionsChanged();
    }
  };

  return (
    <div className="flex h-full flex-col rounded-xxl bg-surface-container-lowest dark:bg-slate-900 overflow-hidden border border-outline-variant/10">
      {/* Header */}
      <div className="flex items-center gap-3 px-5 py-4 border-b border-outline-variant/10 bg-white/60 dark:bg-slate-900/60 backdrop-blur-sm shrink-0">
        <div className="w-9 h-9 rounded-xl bg-primary flex items-center justify-center shadow-sm">
          <span
            className="material-symbols-outlined text-on-primary text-[18px]"
            style={{ fontVariationSettings: "'FILL' 1" }}
          >
            smart_toy
          </span>
        </div>
        <div className="flex-1">
          <h2 className="font-bold text-on-surface text-sm font-headline">{t("chatTitle")}</h2>
          <p className="text-[11px] text-on-surface-variant">{t("chatHint")}</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setIsHybridSearch((value) => !value)}
            aria-pressed={isHybridSearch}
            title={isHybridSearch ? "Hybrid search is active" : "Use vector + BM25 search"}
            className={`h-8 inline-flex items-center gap-1.5 rounded-lg border px-2.5 text-[11px] font-semibold transition-colors ${
              isHybridSearch
                ? "border-primary/30 bg-primary text-on-primary shadow-sm"
                : "border-outline-variant/20 bg-surface-container-low text-on-surface-variant hover:border-primary/30 hover:text-primary"
            }`}
          >
            <span className="material-symbols-outlined text-[16px]">hub</span>
            <span>Hybrid</span>
          </button>
          {/* {hasMessages && (
            <button
              type="button"
              onClick={handleNewChat}
              className="text-[11px] font-medium text-on-surface-variant hover:text-error transition-colors px-2 py-1 rounded-lg hover:bg-surface-container-low"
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
        className="flex-1 overflow-y-auto px-5 py-4 space-y-4 bg-gradient-to-b from-surface-container-lowest to-surface-container-low dark:from-slate-900 dark:to-slate-950"
      >
        {isLoadingHistory ? (
          <div className="flex h-full items-center justify-center">
            <div className="text-xs font-medium text-on-surface-variant">Loading chat history...</div>
          </div>
        ) : !hasMessages ? (
          <div className="flex h-full flex-col items-center justify-center py-12 text-center">
            <div className="w-16 h-16 rounded-2xl bg-primary-container flex items-center justify-center mb-4">
              <span
                className="material-symbols-outlined text-primary text-[28px]"
                style={{ fontVariationSettings: "'FILL' 1" }}
              >
                chat_bubble
              </span>
            </div>
            <p className="font-bold text-on-surface text-sm mb-1">{t("startQuestion")}</p>
            <p className="text-xs text-on-surface-variant max-w-xs leading-relaxed">
              {t("startQuestionHint")}
            </p>

            {/* Suggested questions */}
            {/* <div className="mt-6 flex flex-col gap-2 w-full max-w-sm">
              {[t("suggestedQ1"), t("suggestedQ2"), t("suggestedQ3")].map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => setQuestion(suggestion)}
                  className="text-left px-4 py-2.5 rounded-xl bg-surface-container dark:bg-slate-800 hover:bg-surface-container-high hover:text-primary text-xs font-medium text-on-surface-variant transition-all border border-outline-variant/20 hover:border-primary/30"
                >
                  {suggestion}
                </button>
              ))}
            </div> */}
          </div>
        ) : (
          <>
            {messages.map((message, index) => (
              <MessageBubble key={index} message={message} />
            ))}
            {draft && <MessageBubble message={{ role: "assistant", content: draft }} />}
            {isTyping && !draft && (
              <div className="flex items-end gap-2.5">
                <div className="w-8 h-8 rounded-xl bg-primary flex items-center justify-center shrink-0">
                  <span
                    className="material-symbols-outlined text-on-primary text-[15px]"
                    style={{ fontVariationSettings: "'FILL' 1" }}
                  >
                    smart_toy
                  </span>
                </div>
                <div className="flex items-center gap-1.5 bg-white dark:bg-slate-800 px-4 py-3 rounded-2xl rounded-bl-sm shadow-sm">
                  <span className="w-1.5 h-1.5 rounded-full bg-primary animate-bounce" style={{ animationDelay: "0ms" }} />
                  <span className="w-1.5 h-1.5 rounded-full bg-primary animate-bounce" style={{ animationDelay: "150ms" }} />
                  <span className="w-1.5 h-1.5 rounded-full bg-primary animate-bounce" style={{ animationDelay: "300ms" }} />
                  <span className="text-xs text-on-surface-variant ml-1">
                    {activity || t("typing")}
                  </span>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Input */}
      <div className="px-5 py-4 border-t border-outline-variant/10 bg-white/60 dark:bg-slate-900/60 backdrop-blur-sm shrink-0">
        <form onSubmit={handleSubmit} className="flex gap-2.5 items-end">
          <div className="flex-1 relative">
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void handleSubmit(e as unknown as FormEvent<HTMLFormElement>);
                }
              }}
              placeholder={t("chatPlaceholder")}
              rows={1}
              className="w-full rounded-xl border border-outline-variant/40 bg-surface-container-low dark:bg-slate-800 px-4 py-3 text-sm outline-none transition-all resize-none placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/15 dark:text-slate-100 leading-relaxed"
              style={{ minHeight: "44px", maxHeight: "120px" }}
            />
          </div>
          <button
            type="submit"
            disabled={isTyping || !question.trim()}
            className="w-11 h-11 flex items-center justify-center rounded-xl bg-primary text-on-primary shadow-md shadow-primary/20 transition-all hover:bg-primary-dim active:scale-95 disabled:cursor-not-allowed disabled:opacity-50 shrink-0"
            aria-label={t("send")}
          >
            <span className="material-symbols-outlined text-[20px]">send</span>
          </button>
        </form>
        {/* <p className="text-[10px] text-on-surface-variant mt-2 text-center">
          {t("chatInputHint")}
        </p> */}
      </div>
    </div>
  );
}
