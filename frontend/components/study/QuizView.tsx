"use client";

import { useEffect, useRef, useState } from "react";

import { Skeleton, SkeletonGroup } from "@/components/Skeleton";
import QuizResult from "@/components/study/QuizResult";
import QuizSources from "@/components/study/QuizSources";
import { answerQuestion, getLatestAttempt, QuizAttempt, QuizContent, startAttempt } from "@/lib/api";
import { LETTERS } from "@/lib/study";
import { useUi } from "@/lib/ui";

type QuizViewProps = {
  quiz: QuizContent;
  artifactId: string;
  workspaceId: string;
  onAsk: (question: string) => void;
  /** The keys A to D must not answer a question while the user is in another tab. */
  isVisible: boolean;
};

/** Take a quiz: every choice is graded at once. The server keeps them, so a reload goes on here. */
export default function QuizView({ quiz, artifactId, workspaceId, onAsk, isVisible }: QuizViewProps) {
  const { t } = useUi();
  // Undefined until it is loaded, null if the user has never answered anything.
  const [attempt, setAttempt] = useState<QuizAttempt | null>();
  const [current, setCurrent] = useState(0); // The place in `questions`
  const [showsResult, setShowsResult] = useState(false);
  const [sending, setSending] = useState<number | null>(null); // The choice that is being graded
  const [lastGraded, setLastGraded] = useState<number | null>(null);
  const [hasFailed, setHasFailed] = useState(false);
  const nextRef = useRef<HTMLButtonElement>(null);

  const questions = attempt?.questions ?? quiz.questions.map((_, index) => index);
  const answers = attempt?.answers ?? {};
  const number = questions[current];
  const { question, options } = quiz.questions[number];
  const answer = answers[number];
  const answeredCount = questions.filter((item) => answers[item]).length;
  const rightCount = questions.filter((item) => answers[item] && answers[item].choice === answers[item].correct).length;
  const isFinished = answeredCount === questions.length;

  const load = () => {
    setHasFailed(false);
    return getLatestAttempt(artifactId, workspaceId).then(
      (latest) => {
        setAttempt(latest);
        const open = latest?.questions.findIndex((item) => !latest.answers[item]) ?? 0;
        setCurrent(Math.max(open, 0));
        setShowsResult(open === -1);
      },
      (err) => {
        console.error(err);
        setHasFailed(true);
      },
    );
  };

  // The parent gives this component another key for another quiz.
  useEffect(() => {
    void load();
  }, []);

  const choose = async (choice: number) => {
    if (answer || sending !== null || choice >= options.length) return;
    setHasFailed(false);
    setSending(choice);
    try {
      // Only looking at a quiz does not start it.
      const active = attempt ?? (await startAttempt(artifactId, workspaceId, null));
      setAttempt(active);
      const graded = await answerQuestion(artifactId, workspaceId, active.id, number, choice);
      setAttempt({ ...active, answers: { ...active.answers, [number]: graded } });
      setLastGraded(number);
      // The chosen button is now disabled and has lost the focus.
      requestAnimationFrame(() => {
        nextRef.current?.focus({ preventScroll: true });
        nextRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
    } catch (err) {
      console.error(err);
      setHasFailed(true);
    } finally {
      setSending(null);
    }
  };

  const restart = async (wanted: number[] | null) => {
    setHasFailed(false);
    try {
      setAttempt(await startAttempt(artifactId, workspaceId, wanted));
      setCurrent(0);
      setShowsResult(false);
    } catch (err) {
      console.error(err);
      setHasFailed(true);
    }
  };

  const goTo = (index: number) => {
    setLastGraded(null);
    setCurrent(index);
  };

  const goOn = () => {
    if (isFinished) return setShowsResult(true);
    const isOpen = (item: number) => !answers[item];
    const later = questions.findIndex((item, index) => index > current && isOpen(item));
    goTo(later >= 0 ? later : questions.findIndex(isOpen));
  };

  const isPlaying = isVisible && attempt !== undefined && !showsResult;
  const chooseRef = useRef(choose);
  chooseRef.current = choose;
  useEffect(() => {
    if (!isPlaying) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.repeat || event.key.length !== 1) return;
      const target = event.target as HTMLElement;
      if (target.closest("input, textarea, select, [contenteditable], [role=dialog]")) return;
      const choice = Math.max("abcd".indexOf(event.key.toLowerCase()), "1234".indexOf(event.key));
      if (choice >= 0) void chooseRef.current(choice);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isPlaying]);

  const failure = hasFailed && (
    <p role="alert" className="text-sm font-medium text-error">
      {t("serverUnavailable")}
    </p>
  );

  if (attempt === undefined) {
    return (
      <div className="flex-1 overflow-y-auto p-4 sm:p-6">
        {hasFailed ? (
          <div className="flex h-full flex-col items-center justify-center gap-4">
            {failure}
            <button type="button" onClick={() => void load()} className="min-h-11 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary transition-colors hover:bg-primary-dim">
              {t("retry")}
            </button>
          </div>
        ) : (
          <SkeletonGroup className="mx-auto max-w-2xl space-y-3">
            <Skeleton className="h-11 w-3/4" />
            <Skeleton className="h-72 w-full" />
          </SkeletonGroup>
        )}
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-4 sm:p-6">
      <div className="mx-auto max-w-2xl">
        {failure && <div className="mb-3">{failure}</div>}
        {showsResult ? (
          <QuizResult quiz={quiz} questions={questions} answers={answers} onRestart={restart} />
        ) : (
          <>
            <div className="mb-3 flex flex-wrap justify-between gap-x-4 text-sm text-on-surface-variant">
              <h2>
                {t("quizQuestion")} <b className="text-on-surface">{current + 1}</b>/{questions.length}
              </h2>
              <p>
                {t("quizRight")} <b className="text-on-surface">{rightCount}</b> · {t("quizAnswered")}{" "}
                <b className="text-on-surface">{answeredCount}</b>
              </p>
            </div>
            <nav aria-label={t("quizQuestions")} className="flex flex-wrap gap-2">
              {questions.map((item, index) => {
                const given = answers[item];
                const isRight = given?.choice === given?.correct;
                const state = given ? (isRight ? "quizIsRight" : "quizIsWrong") : "quizIsOpen";
                return (
                  <button
                    key={item}
                    type="button"
                    onClick={() => goTo(index)}
                    aria-current={index === current ? "step" : undefined}
                    aria-label={`${t("quizQuestion")} ${index + 1}, ${t(state)}`}
                    className={`flex h-10 w-10 items-center justify-center rounded-xl text-sm font-semibold transition-colors ${
                      given
                        ? isRight
                          ? "bg-emerald-500/20 text-emerald-800 dark:text-emerald-300"
                          : "bg-error/15 text-error"
                        : "bg-surface-container-lowest text-on-surface hover:bg-surface-container-low"
                    } ${index === current ? "ring-2 ring-primary" : ""}`}
                  >
                    {given ? (
                      <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
                        {isRight ? "check" : "close"}
                      </span>
                    ) : (
                      index + 1
                    )}
                  </button>
                );
              })}
            </nav>

            <article key={number} className="mt-4 rounded-2xl bg-surface-container-lowest p-4 sm:p-6">
              <h3 id="quiz-question" className="chat-text mb-4 break-words !text-lg font-semibold !leading-7 text-on-surface">
                {question}
              </h3>
              <div role="group" aria-labelledby="quiz-question" className="grid gap-2.5">
                {options.map((option, index) => (
                  <Option
                    key={index}
                    index={index}
                    text={option}
                    state={
                      answer
                        ? index === answer.correct
                          ? "right"
                          : index === answer.choice
                            ? "wrong"
                            : "other"
                        : "open"
                    }
                    isSending={sending === index}
                    isNew={lastGraded === number}
                    onChoose={() => void choose(index)}
                  />
                ))}
              </div>

              <div role="status">
                {answer && (
                  <div className="mt-4 rounded-xl bg-surface-container-low p-4">
                    <p
                      className={`mb-1 font-bold ${
                        answer.choice === answer.correct ? "text-emerald-700 dark:text-emerald-400" : "text-error"
                      }`}
                    >
                      {answer.choice === answer.correct
                        ? t("quizCorrect")
                        : t("quizIncorrect").replace("{letter}", LETTERS[answer.correct])}
                    </p>
                    <p className="chat-text break-words text-on-surface">{answer.explanation}</p>
                    <QuizSources sources={answer.sources} />
                  </div>
                )}
              </div>
              {answer && (
                <div className="mt-4 flex flex-wrap justify-between gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      onAsk(
                        t("quizAskQuestion")
                          .replace("{question}", () => question)
                          .replace("{answer}", () => options[answer.correct]),
                      )
                    }
                    className="flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm font-semibold text-primary transition-colors hover:bg-primary/10"
                  >
                    <span aria-hidden="true" className="material-symbols-outlined text-[18px]">chat</span>
                    {t("quizAsk")}
                  </button>
                  <button
                    ref={nextRef}
                    type="button"
                    onClick={goOn}
                    className="ml-auto flex min-h-11 scroll-mb-12 items-center gap-2 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary transition-colors hover:bg-primary-dim"
                  >
                    {t(isFinished ? "quizShowResult" : "quizNext")}
                    <span aria-hidden="true" className="material-symbols-outlined text-[18px]">arrow_forward</span>
                  </button>
                </div>
              )}
            </article>
          </>
        )}
      </div>
    </div>
  );
}

const OPTION_STYLES = {
  open: {
    motion: "",
    box: "border-outline-variant hover:border-primary hover:bg-primary/5 disabled:hover:border-outline-variant",
    mark: "bg-surface-container text-on-surface",
  },
  right: {
    motion: "motion-safe:animate-[answer-right_450ms]",
    box: "border-emerald-500 bg-emerald-500/10",
    mark: "bg-emerald-500 text-emerald-950",
  },
  wrong: {
    motion: "motion-safe:animate-[answer-wrong_350ms]",
    box: "border-error bg-error/10",
    mark: "bg-error text-surface-container-lowest",
  },
  other: { motion: "", box: "border-outline-variant", mark: "bg-surface-container text-on-surface-variant" },
};

type OptionProps = {
  index: number;
  text: string;
  state: keyof typeof OPTION_STYLES;
  isSending: boolean;
  /** It was graded just now, and not before. */
  isNew: boolean;
  onChoose: () => void;
};

function Option({ index, text, state, isSending, isNew, onChoose }: OptionProps) {
  const { t } = useUi();
  const style = OPTION_STYLES[state];
  return (
    <button
      type="button"
      onClick={onChoose}
      disabled={state !== "open"}
      aria-busy={isSending || undefined}
      className={`flex min-h-[3.25rem] items-center gap-3 rounded-xl border px-3.5 py-2.5 text-left transition-colors ${style.box} ${isNew ? style.motion : ""} ${
        isSending ? "border-primary bg-primary/5" : ""
      }`}
    >
      <span
        aria-hidden="true"
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-sm font-bold ${style.mark}`}
      >
        {isSending ? (
          <span className="material-symbols-outlined animate-spin text-[18px]">progress_activity</span>
        ) : state === "right" || state === "wrong" ? (
          <span className="material-symbols-outlined text-[18px]">{state === "right" ? "check" : "close"}</span>
        ) : (
          LETTERS[index]
        )}
      </span>
      <span className={`chat-text min-w-0 break-words ${state === "other" ? "text-on-surface-variant" : "text-on-surface"}`}>
        {text}
      </span>
      {(state === "right" || state === "wrong") && (
        <span className="sr-only">{t(state === "right" ? "quizRightAnswer" : "quizYourChoice")}</span>
      )}
    </button>
  );
}
