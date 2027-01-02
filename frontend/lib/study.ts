import { Artifact } from "@/lib/api";

/** How often to ask for the progress. */
export const STUDY_POLL_MS = 2000;

export const STUDY_STEPS = ["studyStepDivide", "studyStepRead", "studyStepArrange"] as const;
const READING_SHARE = 90; // Percent of the bar. The rest is for arranging the tree.

const ERRORS: Record<string, string> = {
  no_ideas: "studyErrorNoIdeas",
  no_documents: "studyNoDocuments",
};

/** The worker will change this artifact soon, so it must be loaded again. */
export function isInProgress(artifact: Artifact): boolean {
  return artifact.status === "pending" || artifact.status === "processing";
}

/** The place in STUDY_STEPS, how much is read, how full the bar is, and a label. The label is a key of `ui.tsx`. */
export function getProgress({ status, progress }: Artifact) {
  const current = progress === null ? 0 : progress.step === "reading" ? 1 : 2;
  const readShare = [0, (progress?.done ?? 0) / (progress?.total ?? 1), 1][current];
  return { current, readShare, percent: READING_SHARE * readShare, label: status === "pending" ? "studyWaiting" : STUDY_STEPS[current] };
}

export function getErrorText(artifact: Artifact): string {
  return ERRORS[artifact.error_code ?? ""] ?? "studyErrorFailed";
}
