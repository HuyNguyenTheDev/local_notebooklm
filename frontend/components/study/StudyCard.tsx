"use client";

import { useEffect, useState } from "react";

import { Artifact, getArtifacts } from "@/lib/api";
import { getErrorText, getProgress, isInProgress, STUDY_POLL_MS } from "@/lib/study";
import { useUi } from "@/lib/ui";
import ProgressBar from "@/components/study/ProgressBar";

type StudyCardProps = {
  workspaceId: string;
  artifactId: string;
  /** Missing while the answer is still being written, because leaving the chat would stop it. */
  onOpen?: () => void;
};

/** In the chat: what the AI is creating there, and how far it is. */
export default function StudyCard({ workspaceId, artifactId, onOpen }: StudyCardProps) {
  const { t } = useUi();
  // Undefined until it is loaded, null if the user has deleted it.
  const [artifact, setArtifact] = useState<Artifact | null>();
  const [hasFailed, setHasFailed] = useState(false);
  const isWaiting = artifact === undefined || (artifact !== null && isInProgress(artifact));

  useEffect(() => {
    if (!isWaiting) return;
    let cancelled = false;
    // The list, and not the artifact itself, which comes with the text of all its sources.
    const load = () =>
      getArtifacts(workspaceId).then(
        (artifacts) => {
          if (cancelled) return;
          setHasFailed(false);
          setArtifact(artifacts.find((item) => item.id === artifactId) ?? null);
        },
        (err) => {
          console.error(err);
          if (!cancelled) setHasFailed(true);
        },
      );
    void load();
    const timerId = window.setInterval(load, STUDY_POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timerId);
    };
  }, [workspaceId, artifactId, isWaiting]);

  const progress = artifact && isInProgress(artifact) ? getProgress(artifact) : null;
  const status =
    artifact === undefined
      ? hasFailed ? "serverUnavailable" : "studyInProgress"
      : artifact === null
        ? "studyDeleted"
        : progress
          ? progress.label
          : artifact.status === "failed"
            ? getErrorText(artifact)
            : "studyReady";
  const counts = artifact?.progress?.step === "reading" ? ` ${artifact.progress.done}/${artifact.progress.total}` : "";

  return (
    <section
      aria-label={t("mindmap")}
      className="mt-3 rounded-xl border border-outline-variant/40 bg-surface-container-low p-3 dark:border-slate-600 dark:bg-slate-900/60"
    >
      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-container text-primary dark:bg-indigo-900 dark:text-indigo-100"
        >
          <span className="material-symbols-outlined text-[20px]">account_tree</span>
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold text-on-surface dark:text-slate-100">{artifact?.title ?? t("mindmap")}</p>
          <p
            aria-live="polite"
            className={`text-xs ${artifact?.status === "failed" ? "text-error dark:text-red-400" : "text-on-surface-variant dark:text-slate-300"}`}
          >
            {t(status)}
            {counts}
          </p>
        </div>
        {artifact && !progress && onOpen && (
          <button
            type="button"
            onClick={onOpen}
            className="flex min-h-9 shrink-0 items-center gap-1.5 rounded-lg bg-primary px-3.5 text-xs font-bold text-on-primary transition-colors hover:bg-primary-dim"
          >
            {t("studyOpen")}
            <span aria-hidden="true" className="material-symbols-outlined text-[16px]">arrow_forward</span>
          </button>
        )}
      </div>
      {progress && (
        <div className="mt-3">
          <ProgressBar percent={progress.percent} />
        </div>
      )}
    </section>
  );
}
