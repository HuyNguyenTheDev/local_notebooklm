"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  ApiError,
  Artifact,
  ArtifactDetail,
  createArtifact,
  deleteArtifact,
  DocumentPreview,
  getArtifact,
  getArtifacts,
  QuizContent,
  retryArtifact,
  StudyRequest,
} from "@/lib/api";
import { getErrorText, isInProgress, KIND_ICONS, STUDY_POLL_MS, useScene } from "@/lib/study";
import { useUi } from "@/lib/ui";
import { Skeleton, SkeletonGroup } from "@/components/Skeleton";
import CreateStudy from "@/components/study/CreateStudy";
import MindmapView from "@/components/study/MindmapView";
import QuizView from "@/components/study/QuizView";
import StudyList from "@/components/study/StudyList";
import StudyProgress from "@/components/study/StudyProgress";

type StudyViewProps = {
  workspaceId: string;
  /** Documents that are ready. */
  documents: DocumentPreview[];
  onAddSource: () => void;
  onAsk: (question: string) => void;
  /** The tab stays in the page while the user is in another one. */
  isVisible: boolean;
  /** What to open, chosen in the chat. */
  openId: string | null;
  onOpened: () => void;
};

/** The "Study" tab: what was created on the left, and the open one or a form next to it. */
export default function StudyView({ workspaceId, documents, onAddSource, onAsk, isVisible, openId, onOpened }: StudyViewProps) {
  const { t } = useUi();
  const [artifacts, setArtifacts] = useState<Artifact[] | null>(null);
  // Null means that the user is about to create something. Undefined until the list is loaded.
  const [activeId, setActiveId] = useState<string | null>();
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestRef = useRef(0);

  /** An answer that is older than the last change would bring back what was just deleted. */
  const load = useCallback(async () => {
    const request = ++requestRef.current;
    const data = await getArtifacts(workspaceId);
    if (request !== requestRef.current) return;
    setArtifacts(data);
    setActiveId((current) => (current === undefined ? data[0]?.id ?? null : current));
  }, [workspaceId]);

  // Every time the user comes back, because the chat can create something too.
  useEffect(() => {
    if (!isVisible) return;
    load().catch((err) => {
      console.error(err);
      setArtifacts((prev) => prev ?? []);
      setError("serverUnavailable");
    });
    return () => {
      requestRef.current++;
    };
  }, [load, isVisible]);

  useEffect(() => {
    if (!openId) return;
    setError(null);
    setActiveId(openId);
    onOpened();
  }, [openId, onOpened]);

  const isWaiting = artifacts?.some(isInProgress) ?? false;
  useEffect(() => {
    if (!isWaiting || !isVisible) return;
    const timerId = window.setInterval(() => void load().catch(console.error), STUDY_POLL_MS);
    return () => window.clearInterval(timerId);
  }, [isWaiting, isVisible, load]);

  const explain = (err: unknown) => {
    const status = err instanceof ApiError ? err.status : 0;
    if (status === 429) setError("chatErrorBudget");
    else if (status === 409) setError("studyNoDocuments");
    else {
      console.error(err);
      setError("serverUnavailable");
    }
  };

  const open = (id: string | null) => {
    setError(null);
    setActiveId(id);
  };

  const handleCreate = async (study: StudyRequest) => {
    setError(null);
    setIsCreating(true);
    try {
      const created = await createArtifact(workspaceId, study);
      requestRef.current++;
      setArtifacts((prev) => [created, ...(prev ?? [])]);
      setActiveId(created.id);
    } catch (err) {
      explain(err);
    } finally {
      setIsCreating(false);
    }
  };

  const handleRetry = async (id: string) => {
    setError(null);
    try {
      await retryArtifact(id, workspaceId);
      await load();
    } catch (err) {
      explain(err);
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm(t("studyDeleteConfirm"))) return;
    setError(null);
    try {
      await deleteArtifact(id, workspaceId);
      requestRef.current++;
      setArtifacts((prev) => (prev ?? []).filter((item) => item.id !== id));
      setActiveId((current) => (current === id ? null : current));
    } catch (err) {
      explain(err);
    }
  };

  const active = artifacts?.find((item) => item.id === activeId) ?? null;

  return (
    <div className="flex h-full flex-col overflow-hidden sm:flex-row">
      <div className="flex shrink-0 flex-col overflow-hidden border-b border-outline-variant p-3 sm:w-56 sm:border-b-0 sm:border-r lg:w-72 lg:p-4">
        <StudyList
          artifacts={artifacts}
          activeId={activeId ?? null}
          onNew={() => open(null)}
          onSelect={open}
          onDelete={(id) => void handleDelete(id)}
        />
      </div>
      <div className="min-h-0 min-w-0 flex-1 overflow-hidden">
        <section className="flex h-full flex-col overflow-hidden bg-well">
          {error && (
            <p role="alert" className="border-b border-outline-variant px-5 py-3 text-sm font-medium text-error">
              {t(error)}
            </p>
          )}
          {artifacts === null ? null : active === null ? (
            <CreateStudy
              documents={documents}
              isCreating={isCreating}
              onCreate={(study) => void handleCreate(study)}
              onAddSource={onAddSource}
            />
          ) : active.status === "failed" ? (
            <Failed
              text={t(getErrorText(active))}
              onRetry={() => handleRetry(active.id)}
            />
          ) : (
            <OpenArtifact
              key={active.id}
              artifact={active}
              workspaceId={workspaceId}
              documentCount={documents.length}
              onAsk={onAsk}
              isVisible={isVisible}
            />
          )}
        </section>
      </div>
    </div>
  );
}

type OpenArtifactProps = {
  artifact: Artifact;
  workspaceId: string;
  documentCount: number;
  onAsk: (question: string) => void;
  isVisible: boolean;
};

function OpenArtifact(props: OpenArtifactProps) {
  const isRunning = isInProgress(props.artifact);
  const hasScene = useScene(isRunning);
  // Checking a quiz takes no time, so its ticks would never be seen without this moment.
  if (isRunning || (hasScene && props.artifact.kind === "quiz")) return <StudyProgress artifact={props.artifact} />;
  return <FinishedArtifact {...props} />;
}

function FinishedArtifact({ artifact, workspaceId, documentCount, onAsk, isVisible }: OpenArtifactProps) {
  const { t } = useUi();
  const [detail, setDetail] = useState<ArtifactDetail | null>(null);
  const [hasFailed, setHasFailed] = useState(false);

  const load = useCallback(
    (isCurrent: () => boolean = () => true) => {
      setHasFailed(false);
      return getArtifact(artifact.id, workspaceId).then(
        (data) => {
          if (isCurrent()) setDetail(data);
        },
        (err) => {
          console.error(err);
          if (isCurrent()) setHasFailed(true);
        },
      );
    },
    [artifact.id, workspaceId],
  );

  // Also after a document was deleted, because its passages are then no longer a source.
  useEffect(() => {
    let cancelled = false;
    void load(() => !cancelled);
    return () => {
      cancelled = true;
    };
  }, [load, documentCount]);

  if (!detail?.content) {
    if (hasFailed) return <Failed text={t("serverUnavailable")} onRetry={() => load()} />;
    return (
      <SkeletonGroup className="flex flex-1 items-center justify-center gap-12 p-8">
        <Skeleton className="h-11 w-36" />
        <div className="space-y-4">
          {[0, 1, 2, 3].map((index) => (
            <Skeleton key={index} className="h-9 w-52" />
          ))}
        </div>
      </SkeletonGroup>
    );
  }
  const facts =
    detail.kind === "quiz"
      ? [
          `${t("quizCount")}: ${describeCount(detail.content)}`,
          ...(detail.input.difficulty ? [`${t("quizDifficulty")}: ${t(detail.input.difficulty)}`] : []),
          `${t("mindmapPassagesRead")}: ${detail.content.read_count}/${detail.content.passage_count}`,
        ]
      : [
          `${t("mindmapPassagesRead")}: ${detail.content.passage_count}`,
          `${t("mindmapIdeas")}: ${detail.content.idea_count}`,
          ...(detail.content.repeated_count > 0 ? [`${t("mindmapRepeated")}: ${detail.content.repeated_count}`] : []),
        ];
  return (
    <>
      <header className="flex items-center gap-3 border-b border-outline-variant bg-surface-container-lowest px-5 py-3.5">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary text-on-primary">
          <span className="material-symbols-outlined text-[18px]">{KIND_ICONS[detail.kind]}</span>
        </span>
        <div className="min-w-0">
          <h1 className="truncate font-headline text-[15px] font-bold leading-5 text-on-surface">{artifact.title}</h1>
          <p className="truncate text-xs text-on-surface-variant">{facts.join(" · ")}</p>
        </div>
      </header>
      {detail.kind === "quiz" ? (
        <QuizView quiz={detail.content} artifactId={artifact.id} workspaceId={workspaceId} onAsk={onAsk} isVisible={isVisible} />
      ) : (
        <MindmapView mindmap={detail.content} sources={detail.sources} onAsk={onAsk} />
      )}
    </>
  );
}

/** Such as "8/10" if the AI found fewer questions than the user wanted. */
function describeCount({ questions, wanted_count }: QuizContent): string {
  return questions.length < wanted_count ? `${questions.length}/${wanted_count}` : String(wanted_count);
}

function Failed({ text, onRetry }: { text: string; onRetry: () => Promise<void> }) {
  const { t } = useUi();
  const [isRetrying, setIsRetrying] = useState(false);

  const retry = async () => {
    setIsRetrying(true);
    await onRetry();
    setIsRetrying(false);
  };

  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
      <span className="material-symbols-outlined text-4xl text-error">error</span>
      <p className="max-w-md text-sm text-on-surface">{text}</p>
      <button
        type="button"
        onClick={() => void retry()}
        disabled={isRetrying}
        className="flex min-h-11 items-center gap-2 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary transition-colors hover:bg-primary-dim disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span className="material-symbols-outlined text-[18px]">refresh</span>
        {t("retry")}
      </button>
    </div>
  );
}
