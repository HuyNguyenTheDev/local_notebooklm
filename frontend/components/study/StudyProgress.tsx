"use client";

import { Artifact } from "@/lib/api";
import { getProgress } from "@/lib/study";
import { useUi } from "@/lib/ui";
import ProgressBar from "@/components/study/ProgressBar";
import StudyScene from "@/components/study/StudyScene";

/** What the worker is doing. The list is loaded again every two seconds, and this with it. */
export default function StudyProgress({ artifact }: { artifact: Artifact }) {
  const { t } = useUi();
  const { progress } = artifact;
  const { steps, current, percent, readShare, label } = getProgress(artifact);

  return (
    <div className="flex flex-1 items-center justify-center overflow-y-auto p-8">
      <div className="flex w-full max-w-md flex-col gap-6">
        <StudyScene kind={artifact.kind} step={current} readShare={readShare} />
        <div>
          <div className="mb-2.5 flex justify-between gap-3 font-headline text-xl font-extrabold text-on-surface">
            <h1 aria-live="polite">{t(label)}</h1>
            {progress && current === 1 && (
              <span className="text-primary">
                {progress.done}/{progress.total}
              </span>
            )}
          </div>
          <ProgressBar id={artifact.id} percent={percent} isRunning={artifact.status === "processing"} />
        </div>

        <ol className="flex flex-col gap-4">
          {steps.map((step, index) => {
            const isDone = index < current;
            const isRunning = index === current && artifact.status === "processing";
            return (
              <li key={step} className="flex gap-3">
                <span
                  className={`material-symbols-outlined text-[20px] ${
                    isDone
                      ? "text-emerald-700 dark:text-emerald-400"
                      : isRunning
                        ? "animate-spin text-primary"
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

        <p className="rounded-xl bg-surface-container-low px-4 py-3.5 text-[13px] leading-relaxed text-on-surface-variant">
          {t("studyKeepsRunning")}
        </p>
      </div>
    </div>
  );
}
