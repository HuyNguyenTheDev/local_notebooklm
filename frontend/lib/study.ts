import { CSSProperties, useEffect, useState } from "react";

import { Artifact } from "@/lib/api";

/** How often to ask for the progress. */
export const STUDY_POLL_MS = 2000;
const SCENE_END_MS = 2000; // Tommy's jump, and then the time to fold the picture away

export const KIND_ICONS: Record<Artifact["kind"], string> = { mindmap: "account_tree", quiz: "quiz" };
export const QUESTION_COUNTS = [5, 10, 20] as const;
export const DIFFICULTIES = ["easy", "medium", "hard"] as const; // Keys of `ui.tsx`
export const LETTERS = "ABCD";

const STEPS = {
  mindmap: ["studyStepDivide", "studyStepRead", "studyStepArrange"],
  quiz: ["studyStepDivide", "quizStepWrite", "quizStepCheck"],
} as const;
const READING_SHARE = 90; // Percent of the bar. The rest is for the last step.

const ERRORS: Record<string, string> = {
  no_ideas: "studyErrorNoIdeas",
  no_questions: "studyErrorNoQuestions",
  no_documents: "studyNoDocuments",
};

/** The worker will change this artifact soon, so it must be loaded again. */
export function isInProgress(artifact: Artifact): boolean {
  return artifact.status === "pending" || artifact.status === "processing";
}

/**
 * The steps, which of them is running, how much is read, how full the bar is, and a label. The
 * steps and the label are keys of `ui.tsx`. When all steps are done, `current` is 3.
 */
export function getProgress({ kind, status, progress }: Artifact) {
  const steps = STEPS[kind];
  if (status === "done") return { steps, current: 3, readShare: 1, percent: 100, label: "studyReady" };
  const current = progress === null ? 0 : progress.step === "reading" || progress.step === "writing" ? 1 : 2;
  const readShare = [0, (progress?.done ?? 0) / (progress?.total ?? 1), 1][current];
  return { steps, current, readShare, percent: READING_SHARE * readShare, label: status === "pending" ? "studyWaiting" : steps[current] };
}

/** Someone who has seen the picture of the progress also sees its end, for a moment. */
export function useScene(isRunning: boolean): boolean {
  const [hasScene, setHasScene] = useState(false);
  useEffect(() => {
    if (isRunning) return setHasScene(true);
    const timerId = window.setTimeout(() => setHasScene(false), SCENE_END_MS);
    return () => window.clearTimeout(timerId);
  }, [isRunning]);
  return hasScene;
}

export function getErrorText(artifact: Artifact): string {
  return ERRORS[artifact.error_code ?? ""] ?? "studyErrorFailed";
}

/** CSS variables, which React does not know as styles. */
export const styleVars = (values: Record<string, string | number>) => values as CSSProperties;
