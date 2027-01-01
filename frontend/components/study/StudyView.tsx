"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  ApiError,
  Artifact,
  ArtifactDetail,
  createMindmap,
  deleteArtifact,
  DocumentPreview,
  getArtifact,
  getArtifacts,
  retryArtifact,
} from "@/lib/api";
import { Language, useUi } from "@/lib/ui";
import CreateStudy from "@/components/study/CreateStudy";
import MindmapView from "@/components/study/MindmapView";
import StudyList from "@/components/study/StudyList";
import StudyProgress from "@/components/study/StudyProgress";

type StudyViewProps = {
  workspaceId: string;
  /** Documents that are ready. */
  documents: DocumentPreview[];
  onAddSource: () => void;
  onAsk: (question: string) => void;
};

const POLL_MS = 2000;

const ERROR_TEXT: Record<string, string> = {
  no_ideas: "studyErrorNoIdeas",
  no_documents: "studyNoDocuments",
};

/** The "Study" tab: what was created on the left, and the open one or a form next to it. */
export default function StudyView({ workspaceId, documents, onAddSource, onAsk }: StudyViewProps) {
  const { t } = useUi();
  const [artifacts, setArtifacts] = useState<Artifact[] | null>(null);
  // Nothing active means that the user is about to create something.
  const [activeId, setActiveId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestRef = useRef(0);

  /** An answer that is older than the last change would bring back what was just deleted. */
  const load = useCallback(async () => {
    const request = ++requestRef.current;
    const data = await getArtifacts(workspaceId);
    if (request !== requestRef.current) return null;
    setArtifacts(data);
    return data;
  }, [workspaceId]);

  useEffect(() => {
    load().then(
      (data) => data && setActiveId(data[0]?.id ?? null),
      (err) => {
        console.error(err);
        setArtifacts([]);
        setError("serverUnavailable");
      },
    );
    return () => {
      requestRef.current++;
    };
  }, [load]);

  const isWaiting = artifacts?.some(isInProgress) ?? false;
  useEffect(() => {
    if (!isWaiting) return;
    const timerId = window.setInterval(() => void load().catch(console.error), POLL_MS);
    return () => window.clearInterval(timerId);
  }, [isWaiting, load]);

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

  const handleCreate = async (documentIds: string[] | null, language: Language) => {
    setError(null);
    setIsCreating(true);
    try {
      const created = await createMindmap(workspaceId, language, documentIds);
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
    <div className="flex h-full overflow-hidden">
      <div className="flex w-72 shrink-0 flex-col overflow-hidden border-r border-outline-variant/10 p-4">
        <StudyList
          artifacts={artifacts}
          activeId={activeId}
          onNew={() => open(null)}
          onSelect={open}
          onDelete={(id) => void handleDelete(id)}
        />
      </div>
      <div className="min-w-0 flex-1 overflow-hidden p-2">
        <section className="flex h-full flex-col overflow-hidden rounded-3xl border border-outline-variant/10 bg-white dark:bg-slate-900">
          {error && (
            <p role="alert" className="border-b border-outline-variant/10 px-5 py-3 text-sm font-medium text-error">
              {t(error)}
            </p>
          )}
          {artifacts === null ? null : active === null ? (
            <CreateStudy
              documents={documents}
              isCreating={isCreating}
              onCreate={(documentIds, language) => void handleCreate(documentIds, language)}
              onAddSource={onAddSource}
            />
          ) : isInProgress(active) ? (
            <StudyProgress artifact={active} />
          ) : active.status === "failed" ? (
            <Failed
              text={t(ERROR_TEXT[active.error_code ?? ""] ?? "studyErrorFailed")}
              onRetry={() => handleRetry(active.id)}
            />
          ) : (
            <FinishedArtifact
              key={active.id}
              artifact={active}
              workspaceId={workspaceId}
              documentCount={documents.length}
              onAsk={onAsk}
            />
          )}
        </section>
      </div>
    </div>
  );
}

function isInProgress(artifact: Artifact): boolean {
  return artifact.status === "pending" || artifact.status === "processing";
}

type FinishedArtifactProps = {
  artifact: Artifact;
  workspaceId: string;
  documentCount: number;
  onAsk: (question: string) => void;
};

function FinishedArtifact({ artifact, workspaceId, documentCount, onAsk }: FinishedArtifactProps) {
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
    return hasFailed ? <Failed text={t("serverUnavailable")} onRetry={() => load()} /> : null;
  }
  const { content } = detail;
  const facts = [
    `${t("mindmapPassagesRead")}: ${content.passage_count}`,
    `${t("mindmapIdeas")}: ${content.idea_count}`,
    ...(content.repeated_count > 0 ? [`${t("mindmapRepeated")}: ${content.repeated_count}`] : []),
  ];
  return (
    <>
      <header className="flex items-center gap-3 border-b border-outline-variant/10 px-5 py-3.5">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary text-on-primary">
          <span className="material-symbols-outlined text-[18px]">account_tree</span>
        </span>
        <div className="min-w-0">
          <h1 className="truncate font-headline text-[15px] font-bold leading-5 text-on-surface">{artifact.title}</h1>
          <p className="truncate text-xs text-on-surface-variant">{facts.join(" · ")}</p>
        </div>
      </header>
      <MindmapView mindmap={content} sources={detail.sources} onAsk={onAsk} />
    </>
  );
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
