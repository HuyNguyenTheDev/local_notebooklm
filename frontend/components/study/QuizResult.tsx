"use client";

import { useState } from "react";

import Choice from "@/components/study/Choice";
import QuizSources from "@/components/study/QuizSources";
import { QuizAttempt, QuizContent } from "@/lib/api";
import { useUi } from "@/lib/ui";

const GOOD_SHARE = 0.6;
const RING = 2 * Math.PI * 42;

type QuizResultProps = {
  quiz: QuizContent;
  /** The numbers of the questions of this attempt. All of them are answered. */
  questions: number[];
  answers: QuizAttempt["answers"];
  /** Null means the whole quiz. */
  onRestart: (questions: number[] | null) => Promise<void>;
};

export default function QuizResult({ quiz, questions, answers, onRestart }: QuizResultProps) {
  const { t } = useUi();
  const [filter, setFilter] = useState<"wrong" | "all">("wrong");
  const [isStarting, setIsStarting] = useState(false);

  const wrong = questions.filter((number) => answers[number].choice !== answers[number].correct);
  const rightCount = questions.length - wrong.length;
  const share = rightCount / questions.length;
  const heading = share === 1 ? "quizResultPerfect" : share >= GOOD_SHARE ? "quizResultGood" : "quizResultLow";

  const restart = async (wanted: number[] | null) => {
    setIsStarting(true);
    await onRestart(wanted);
    setIsStarting(false);
  };

  return (
    <>
      <section className="flex flex-col items-center gap-5 rounded-2xl bg-surface-container-lowest p-5 text-center sm:flex-row sm:gap-7 sm:p-6 sm:text-left">
        <div className="relative shrink-0">
          <svg aria-hidden="true" viewBox="0 0 100 100" className="w-32 -rotate-90 fill-none" strokeWidth={10}>
            <circle className="stroke-surface-container" cx={50} cy={50} r={42} />
            {rightCount > 0 && (
              <circle className="stroke-emerald-500" cx={50} cy={50} r={42} strokeLinecap="round" strokeDasharray={`${RING * share} ${RING}`} />
            )}
          </svg>
          <p className="absolute inset-0 flex items-center justify-center font-headline text-3xl font-extrabold text-on-surface">
            {rightCount}/{questions.length}
          </p>
        </div>
        <div className="min-w-0">
          <h2 className="font-headline text-xl font-extrabold text-on-surface">{t(heading)}</h2>
          <p className="mt-1.5 text-sm leading-relaxed text-on-surface-variant">
            {wrong.length > 0 ? t("quizResultWrong").replace("{count}", String(wrong.length)) : t("quizResultHarder")}
          </p>
          <div className="mt-4 flex flex-wrap justify-center gap-2 sm:justify-start">
            {wrong.length > 0 && (
              <button
                type="button"
                onClick={() => void restart(wrong)}
                disabled={isStarting}
                className="flex min-h-11 items-center gap-2 rounded-xl bg-primary px-4 text-sm font-bold text-on-primary transition-colors hover:bg-primary-dim disabled:opacity-50"
              >
                <span aria-hidden="true" className="material-symbols-outlined text-[18px]">refresh</span>
                {t("quizRepeatWrong").replace("{count}", String(wrong.length))}
              </button>
            )}
            <button
              type="button"
              onClick={() => void restart(null)}
              disabled={isStarting}
              className="min-h-11 rounded-xl bg-surface-container px-4 text-sm font-semibold text-on-surface transition-colors hover:bg-surface-container-high disabled:opacity-50"
            >
              {t("quizRepeatAll")}
            </button>
          </div>
        </div>
      </section>

      {wrong.length > 0 && wrong.length < questions.length && (
        <div className="mt-5 max-w-xs">
          <Choice
            title={t("quizFilter")}
            options={[
              { value: "wrong", label: t("quizFilterWrong") },
              { value: "all", label: t("quizFilterAll") },
            ]}
            value={filter}
            onChange={setFilter}
          />
        </div>
      )}

      <ol className="mt-4 space-y-2.5">
        {questions.map((number, index) => {
          const { question, options } = quiz.questions[number];
          const { choice, correct, explanation, sources } = answers[number];
          if (wrong.length > 0 && filter === "wrong" && choice === correct) return null;
          return (
            <li key={number} className="rounded-2xl bg-surface-container-lowest px-4 py-4 sm:px-5">
              <h3 className="chat-text mb-2 break-words font-semibold text-on-surface">
                {t("quizQuestion")} {index + 1}. {question}
              </h3>
              {choice !== correct && <Line icon="close" label={t("quizYourChoice")} text={options[choice]} style="text-error" />}
              <Line
                icon="check"
                label={t("quizRightAnswer")}
                text={options[correct]}
                style="text-emerald-700 dark:text-emerald-400"
              />
              <details className="mt-2">
                <summary className="fold-title inline-block cursor-pointer rounded py-1.5 text-xs font-semibold text-primary">
                  {t("quizWhy")}
                </summary>
                <p className="chat-text mt-1 break-words text-on-surface">{explanation}</p>
                <QuizSources sources={sources} />
              </details>
            </li>
          );
        })}
      </ol>
    </>
  );
}

function Line({ icon, label, text, style }: { icon: string; label: string; text: string; style: string }) {
  return (
    <p className={`flex gap-2 py-0.5 text-sm ${style}`}>
      <span aria-hidden="true" className="material-symbols-outlined mt-0.5 shrink-0 text-[16px]">{icon}</span>
      <span className="min-w-0 break-words">
        {label}: {text}
      </span>
    </p>
  );
}
