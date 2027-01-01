"use client";

import { Artifact } from "@/lib/api";
import { useUi } from "@/lib/ui";

const STEPS = ["studyStepDivide", "studyStepRead", "studyStepArrange"] as const;
const READING_SHARE = 90; // Percent of the bar. The rest is for arranging the tree.

/** What the worker is doing. The list is loaded again every two seconds, and this with it. */
export default function StudyProgress({ artifact }: { artifact: Artifact }) {
  const { t } = useUi();
  const { progress } = artifact;
  const current = progress === null ? 0 : progress.step === "reading" ? 1 : 2;
  const percent =
    progress === null ? 0 : progress.step === "reading" ? (READING_SHARE * progress.done) / progress.total : READING_SHARE;
  const title = artifact.status === "pending" ? "studyWaiting" : STEPS[current];

  return (
    <div className="flex flex-1 items-center justify-center overflow-y-auto p-8">
      <div className="flex w-full max-w-md flex-col gap-6">
        <div>
          <div className="mb-2.5 flex justify-between gap-3 font-headline text-xl font-extrabold text-on-surface">
            <h1 aria-live="polite">{t(title)}</h1>
            {progress?.step === "reading" && (
              <span className="text-primary dark:text-indigo-300">
                {progress.done}/{progress.total}
              </span>
            )}
          </div>
          <div
            role="progressbar"
            aria-label={t("studyInProgress")}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(percent)}
            className="h-2 overflow-hidden rounded-full bg-surface-container dark:bg-slate-700"
          >
            <div className="h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${percent}%` }} />
          </div>
        </div>

        <ol className="flex flex-col gap-4">
          {STEPS.map((step, index) => {
            const isDone = index < current;
            const isRunning = index === current && artifact.status === "processing";
            return (
              <li key={step} className="flex gap-3">
                <span
                  className={`material-symbols-outlined text-[20px] ${
                    isDone
                      ? "text-emerald-700 dark:text-emerald-400"
                      : isRunning
                        ? "animate-spin text-primary dark:text-indigo-300"
                        : "text-outline"
                  }`}
                  aria-hidden="true"
                >
                  {isDone ? "check_circle" : isRunning ? "progress_activity" : "radio_button_unchecked"}
                </span>
                <span className={`text-sm ${isDone || isRunning ? "font-semibold text-on-surface" : "text-on-surface-variant"}`}>
                  {t(step)}
                </span>
              </li>
            );
          })}
        </ol>

        <p className="rounded-xl bg-surface-container-low px-4 py-3.5 text-[13px] leading-relaxed text-on-surface-variant dark:bg-slate-800">
          {t("studyKeepsRunning")}
        </p>
      </div>
    </div>
  );
}
