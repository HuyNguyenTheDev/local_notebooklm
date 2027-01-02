"use client";

import Image from "next/image";
import { useEffect, useState } from "react";

import { Artifact, getArtifacts } from "@/lib/api";
import { getErrorText, getProgress, isInProgress, STUDY_POLL_MS } from "@/lib/study";
import { useUi } from "@/lib/ui";
import ProgressBar from "@/components/study/ProgressBar";
import StudyScene from "@/components/study/StudyScene";
import styles from "@/components/study/StudyScene.module.css";

const SCENE_END_MS = 2000; // Tommy's jump, and then the time to fold the picture away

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
  const isRunning = progress !== null;
  const isDone = artifact?.status === "done";

  // Someone who has seen the picture also sees its end. A card that was ready before has no picture.
  const [hasScene, setHasScene] = useState(false);
  useEffect(() => {
    if (isRunning) return setHasScene(true);
    const timerId = window.setTimeout(() => setHasScene(false), SCENE_END_MS);
    return () => window.clearTimeout(timerId);
  }, [isRunning]);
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
  const counts = progress?.current === 1 && artifact?.progress ? ` ${artifact.progress.done}/${artifact.progress.total}` : "";

  return (
    <section
      aria-label={t(artifact?.kind ?? "studyCreated")}
      className="mt-3 rounded-xl bg-surface-container-low p-3"
    >
      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-container"
        >
          <Image src="/citemate.png" alt="" width={32} height={32} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold text-on-surface">{artifact?.title ?? "…"}</p>
          <p
            aria-live="polite"
            className={`text-xs ${artifact?.status === "failed" ? "text-error" : "text-on-surface-variant"}`}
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
      {artifact?.kind === "mindmap" && (isRunning || (isDone && hasScene)) && (
        <div className={`${styles.fold} ${isDone ? styles.folded : ""}`}>
          <div>
            <div className="mx-auto max-w-sm pb-2.5 pt-4">
              <StudyScene step={progress?.current ?? 3} readShare={progress?.readShare ?? 1} />
            </div>
            <ProgressBar percent={progress?.percent ?? 100} />
          </div>
        </div>
      )}
    </section>
  );
}
