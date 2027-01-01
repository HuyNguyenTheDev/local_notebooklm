"use client";

import { useRouter } from "next/navigation";
import { use, useCallback, useEffect, useState } from "react";

import { Skeleton, SkeletonGroup, SkeletonList, SkeletonText } from "@/components/Skeleton";
import SlidingPill from "@/components/SlidingPill";
import ChatBox from "@/components/ChatBox";
import ChatSessionsSidebar from "@/components/ChatSessionsSidebar";
import FileDropZone from "@/components/FileDropZone";
import FileUpload from "@/components/FileUpload";
import KnowledgeList from "@/components/KnowledgeList";
import WorkspaceNameInput from "@/components/WorkspaceNameInput";
import NotFound from "@/components/NotFound";
import StudyView from "@/components/study/StudyView";
import {
  ApiError,
  ChatSession,
  deleteChatSession,
  DocumentChunk,
  DocumentPreview,
  getChatSessions,
  getDocuments,
  getWorkspace,
  renameChatSession,
} from "@/lib/api";
import { INGEST_ERRORS, isInProgress, isSearchable, STATUS_STYLES } from "@/lib/documents";
import { useUi } from "@/lib/ui";

const VIEWS = [
  { name: "chat", icon: "chat" },
  { name: "study", icon: "school" },
  { name: "sources", icon: "book" },
] as const;

type WorkspaceEntryPageProps = {
  params: Promise<{ workspaceId: string }>;
};

type ActiveView = "sources" | "chat" | "study";

export default function WorkspaceEntryPage({ params }: WorkspaceEntryPageProps) {
  const { t } = useUi();
  const router = useRouter();
  const { workspaceId } = use(params);

  const [workspaceName, setWorkspaceName] = useState("");
  const [isRenaming, setIsRenaming] = useState(false);
  const [isMissing, setIsMissing] = useState(false);
  const [documents, setDocuments] = useState<DocumentPreview[]>([]);
  const [loading, setLoading] = useState(true);
  const [chatSessions, setChatSessions] = useState<ChatSession[]>([]);
  const [activeChatSessionId, setActiveChatSessionId] = useState<string | null>(null);
  const [loadingChatSessions, setLoadingChatSessions] = useState(true);
  const [activeView, setActiveView] = useState<ActiveView>("chat");
  // Once opened, this tab stays in the page, so its branches are still open when the user is back.
  const [wasStudyOpened, setWasStudyOpened] = useState(false);
  const [draft, setDraft] = useState<string | null>(null);
  const [studyToOpen, setStudyToOpen] = useState<string | null>(null);
  const [showUploadModal, setShowUploadModal] = useState(false);
  // Remembering what is not selected means that new documents are selected automatically.
  const [deselectedIds, setDeselectedIds] = useState<ReadonlySet<string>>(new Set());

  const searchable = documents.filter(isSearchable);
  const selected = searchable.filter((document) => !deselectedIds.has(document.id));

  useEffect(() => {
    // Also covers workspaces that were deleted or belong to someone else.
    getWorkspace(workspaceId).then(
      (workspace) => setWorkspaceName(workspace.name),
      (err) => {
        if (err instanceof ApiError && [404, 422].includes(err.status)) setIsMissing(true);
        else router.replace("/");
      },
    );
  }, [workspaceId, router]);

  const loadDocuments = useCallback(async (showLoading = true) => {
    if (showLoading) setLoading(true);
    try {
      const data = await getDocuments(workspaceId);
      setDocuments(data);
    } catch (err) {
      console.error(err);
    } finally {
      if (showLoading) setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  const refreshChatSessions = useCallback(async () => {
    const data = await getChatSessions(workspaceId);
    setChatSessions(data);
    return data;
  }, [workspaceId]);

  useEffect(() => {
    let cancelled = false;

    const loadInitialChatSessions = async () => {
      setLoadingChatSessions(true);
      setActiveChatSessionId(null);
      try {
        const data = await getChatSessions(workspaceId);
        if (cancelled) return;
        setChatSessions(data);
        setActiveChatSessionId(data[0]?.id ?? null);
      } catch (err) {
        if (cancelled) return;
        console.error(err);
        setChatSessions([]);
      } finally {
        if (!cancelled) setLoadingChatSessions(false);
      }
    };

    void loadInitialChatSessions();

    return () => {
      cancelled = true;
    };
  }, [workspaceId]);

  useEffect(() => {
    if (!documents.some(isInProgress)) return;

    const timerId = window.setInterval(() => {
      void loadDocuments(false);
    }, 2000);

    return () => window.clearInterval(timerId);
  }, [documents, loadDocuments]);

  const handleUploaded = (allSucceeded: boolean) => {
    if (allSucceeded) setShowUploadModal(false);
    void loadDocuments();
  };

  const clearDraft = useCallback(() => setDraft(null), []);
  const clearStudyToOpen = useCallback(() => setStudyToOpen(null), []);

  const handleAsk = (question: string) => {
    setDraft(question);
    setActiveView("chat");
  };

  const showStudy = () => {
    setWasStudyOpened(true);
    setActiveView("study");
  };

  const handleOpenStudy = (artifactId: string) => {
    setStudyToOpen(artifactId);
    showStudy();
  };

  const handleCreateChatSession = () => {
    setActiveChatSessionId(null);
    setActiveView("chat");
  };

  const handleRenameChatSession = async (sessionId: string, title: string) => {
    const session = await renameChatSession(sessionId, workspaceId, title);
    setChatSessions((prev) =>
      prev.map((item) => (item.id === session.id ? session : item)),
    );
  };

  const handleDeleteChatSession = async (sessionId: string) => {
    await deleteChatSession(sessionId, workspaceId);
    setChatSessions((prev) => {
      const next = prev.filter((item) => item.id !== sessionId);
      if (activeChatSessionId === sessionId) {
        setActiveChatSessionId(next[0]?.id ?? null);
      }
      return next;
    });
  };

  if (isMissing) return <NotFound />;

  return (
    <div className="flex flex-col h-full">
      {/* Page header */}
      <div className="px-8 pt-4 pb-2 border-b border-outline-variant">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-5">
          <div className="min-w-0 flex-1">
            {isRenaming ? (
              <div className="mb-1 max-w-xl">
                <WorkspaceNameInput
                  workspaceId={workspaceId}
                  name={workspaceName}
                  onRenamed={(workspace) => setWorkspaceName(workspace.name)}
                  onClose={() => setIsRenaming(false)}
                  className="-ml-[9px] text-3xl font-extrabold tracking-tight"
                />
              </div>
            ) : (
              <h1 className="text-3xl font-extrabold text-on-surface tracking-tight font-headline mb-1">
                {workspaceName ? (
                  <button
                    type="button"
                    onClick={() => setIsRenaming(true)}
                    title={t("renameWorkspace")}
                    className="group flex max-w-full items-center gap-2 rounded-lg text-left outline-none transition-colors hover:text-primary focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    <span className="truncate">{workspaceName}</span>
                    <span
                      aria-hidden="true"
                      className="material-symbols-outlined shrink-0 text-[20px] text-on-surface-variant opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
                    >
                      edit
                    </span>
                  </button>
                ) : (
                  <Skeleton className="my-1 h-7 w-48" />
                )}
              </h1>
            )}
            <p className="text-on-surface-variant text-sm">
              {!loading && `${searchable.length}/${documents.length} ${t("sourcesReady")} • `}
              {t("workspaceHint")}
            </p>
          </div>

          <div>
            {/* View toggle */}
            <div className="relative grid w-full grid-cols-3 rounded-xl bg-surface-container p-1 dark:bg-well sm:w-auto">
              <SlidingPill index={VIEWS.findIndex((view) => view.name === activeView)} count={VIEWS.length} />
              {VIEWS.map((view) => (
                <button
                  key={view.name}
                  type="button"
                  onClick={view.name === "study" ? showStudy : () => setActiveView(view.name)}
                  aria-current={activeView === view.name || undefined}
                  className={`relative flex items-center justify-center gap-2 whitespace-nowrap rounded-lg px-2 py-2 text-sm font-semibold transition-colors sm:px-4 ${
                    activeView === view.name ? "text-primary" : "text-on-surface-variant hover:text-on-surface"
                  }`}
                >
                  <span aria-hidden="true" className="material-symbols-outlined hidden text-[16px] lg:inline">{view.icon}</span>
                  {t(view.name)}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Filter chips */}
      </div>

      {/* Content area */}
      <div className="flex-1 overflow-hidden">
        {wasStudyOpened && (
          <div className={activeView === "study" ? "h-full" : "hidden"}>
            <StudyView
              key={workspaceId}
              workspaceId={workspaceId}
              documents={searchable}
              onAddSource={() => setShowUploadModal(true)}
              onAsk={handleAsk}
              isVisible={activeView === "study"}
              openId={studyToOpen}
              onOpened={clearStudyToOpen}
            />
          </div>
        )}
        {activeView === "study" ? null : activeView === "sources" ? (
          /* Sources view: bento document grid */
          <div className="h-full overflow-y-auto px-8 py-6">
            {loading ? (
              <SkeletonGroup className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
                {[0, 1, 2, 3].map((index) => (
                  <div key={index} className="flex min-h-[200px] gap-4 rounded-3xl bg-surface-container-lowest p-5">
                    <Skeleton className="h-12 w-12 shrink-0 rounded-2xl" />
                    <div className="flex-1 space-y-3 pt-1">
                      <Skeleton className="h-3.5 w-4/5" />
                      <Skeleton className="h-3 w-1/2" />
                    </div>
                  </div>
                ))}
              </SkeletonGroup>
            ) : (
              <DocumentGrid
                workspaceId={workspaceId}
                documents={documents}
                onDeleted={loadDocuments}
                onAddSource={() => setShowUploadModal(true)}
              />
            )}
          </div>
        ) : (
          /* Chat view: sessions + chat + knowledge sidebar */
          <div className="h-full flex overflow-hidden">
            <div className="w-56 shrink-0 border-r border-outline-variant overflow-hidden p-3 flex flex-col lg:w-72 lg:p-4">
              <ChatSessionsSidebar
                sessions={chatSessions}
                activeSessionId={activeChatSessionId}
                loading={loadingChatSessions}
                onNewSession={() => void handleCreateChatSession()}
                onSelectSession={setActiveChatSessionId}
                onRenameSession={handleRenameChatSession}
                onDeleteSession={handleDeleteChatSession}
              />
            </div>
            <div className="flex-1 min-w-0 overflow-hidden">
              <ChatBox
                workspaceId={workspaceId}
                activeSessionId={activeChatSessionId}
                isLoading={loading || loadingChatSessions}
                onSessionChange={setActiveChatSessionId}
                onSessionsChanged={() => void refreshChatSessions()}
                selectedIds={selected.map((document) => document.id)}
                searchableCount={searchable.length}
                draft={draft}
                onDraftUsed={clearDraft}
                onOpenStudy={handleOpenStudy}
              />
            </div>
            <FileDropZone
              workspaceId={workspaceId}
              onUploaded={() => void loadDocuments(false)}
              className="w-56 shrink-0 border-l border-outline-variant overflow-hidden p-3 flex flex-col lg:w-72 lg:p-4"
            >
              {loading ? (
                <SkeletonList rows={4} />
              ) : (
                <KnowledgeList
                  workspaceId={workspaceId}
                  documents={documents}
                  onDeleted={loadDocuments}
                  onAddSource={() => setShowUploadModal(true)}
                  deselectedIds={deselectedIds}
                  onDeselectedChange={setDeselectedIds}
                />
              )}
            </FileDropZone>
          </div>
        )}
      </div>

      {/* Upload modal */}
      {showUploadModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm animate-fadeIn"
          onClick={() => setShowUploadModal(false)}
        >
          <div
            className="bg-surface-container-lowest rounded-xxl shadow-2xl p-6 w-full max-w-md mx-4 animate-rise"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-bold text-lg font-headline">{t("addSourceModalTitle")}</h3>
              <button
                type="button"
                onClick={() => setShowUploadModal(false)}
                className="text-on-surface-variant hover:text-on-surface p-1 rounded-lg hover:bg-surface-container-low transition-colors"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>
            <FileUpload workspaceId={workspaceId} onUploaded={handleUploaded} />
          </div>
        </div>
      )}

      {/* Chat FAB (visible in sources view) */}
      {activeView === "sources" && (
        <button
          type="button"
          onClick={() => setActiveView("chat")}
          className="fixed bottom-8 right-8 w-14 h-14 rounded-2xl bg-primary text-on-primary shadow-2xl flex items-center justify-center hover:scale-105 active:scale-95 transition-transform z-40"
          aria-label={t("openChat")}
        >
          <span
            className="material-symbols-outlined text-[28px]"
            style={{ fontVariationSettings: "'FILL' 1" }}
          >
            smart_toy
          </span>
        </button>
      )}
    </div>
  );
}

/* Document bento grid */
type DocumentGridProps = {
  workspaceId: string;
  documents: DocumentPreview[];
  onDeleted: () => void;
  onAddSource: () => void;
};

function DocumentGrid({ workspaceId, documents, onDeleted, onAddSource }: DocumentGridProps) {
  const { t, language } = useUi();
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingName, setEditingName] = useState("");
  const [retryingIds, setRetryingIds] = useState<Set<string>>(new Set());
  const [viewing, setViewing] = useState<{
    id: string;
    filename: string;
    mode: "content" | "chunks";
    content: string;
    chunks: DocumentChunk[];
    loading: boolean;
  } | null>(null);

  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const { deleteDocument, renameDocument, getDocumentContent, getDocumentChunks, retryDocument } = require("@/lib/api") as typeof import("@/lib/api");

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleDateString(language === "vi" ? "vi-VN" : "en-US", { dateStyle: "medium" });
  };

  const getDocIcon = (type: string) => {
    const map: Record<string, string> = { pdf: "picture_as_pdf", txt: "text_snippet", md: "article" };
    return map[type.toLowerCase()] ?? "description";
  };

  const getBadgeColors = (type: string) => {
    const map: Record<string, string> = {
      pdf: "bg-red-100 text-red-700 dark:bg-red-950/40 dark:text-red-400",
      txt: "bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400",
      md: "bg-purple-100 text-purple-700 dark:bg-purple-950/40 dark:text-purple-400",
    };
    return map[type.toLowerCase()] ?? "bg-surface-container text-on-surface-variant";
  };

  const canViewContent = (doc: DocumentPreview) => doc.parse_status === "done";
  const canViewChunks = (doc: DocumentPreview) => doc.parse_status === "done";
  const canRetry = (doc: DocumentPreview) => doc.parse_status === "failed";

  const handleDelete = async (id: string) => {
    await deleteDocument(id, workspaceId);
    setOpenMenuId(null);
    onDeleted();
  };

  const handleRenameSubmit = async (id: string) => {
    if (!editingName.trim()) { setEditingId(null); return; }
    await renameDocument(id, editingName, workspaceId);
    setEditingId(null);
    onDeleted();
  };

  const handleViewContent = async (doc: DocumentPreview) => {
    setOpenMenuId(null);
    setViewing({ id: doc.id, filename: doc.filename, mode: "content", content: "", chunks: [], loading: true });
    try {
      const data = await getDocumentContent(doc.id, workspaceId);
      setViewing({
        id: doc.id,
        filename: data.filename || doc.filename,
        mode: "content",
        content: data.raw_text || "",
        chunks: [],
        loading: false,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load content";
      setViewing({ id: doc.id, filename: doc.filename, mode: "content", content: message, chunks: [], loading: false });
    }
  };

  const handleViewChunks = async (doc: DocumentPreview) => {
    setOpenMenuId(null);
    setViewing({ id: doc.id, filename: doc.filename, mode: "chunks", content: "", chunks: [], loading: true });
    try {
      const chunks = await getDocumentChunks(doc.id, workspaceId);
      setViewing({
        id: doc.id,
        filename: doc.filename,
        mode: "chunks",
        content: "",
        chunks,
        loading: false,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load chunks";
      setViewing({ id: doc.id, filename: doc.filename, mode: "content", content: message, chunks: [], loading: false });
    }
  };

  const handleRetry = async (doc: DocumentPreview) => {
    setOpenMenuId(null);
    setRetryingIds((prev) => new Set(prev).add(doc.id));
    try {
      await retryDocument(doc.id, workspaceId);
      onDeleted();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to process the document again";
      window.alert(message);
    } finally {
      setRetryingIds((prev) => {
        const next = new Set(prev);
        next.delete(doc.id);
        return next;
      });
    }
  };

  if (documents.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center">
        <div className="w-20 h-20 rounded-full bg-surface-container flex items-center justify-center mb-5">
          <span className="material-symbols-outlined text-4xl text-on-surface-variant">folder_open</span>
        </div>
        <h3 className="text-lg font-bold font-headline mb-2">{t("noDocs")}</h3>
        <p className="text-on-surface-variant text-sm mb-6 max-w-sm">
          {t("noDocsHint")}
        </p>
        <button
          type="button"
          onClick={onAddSource}
          className="flex items-center gap-2 px-6 py-3 bg-primary text-on-primary rounded-xl font-bold hover:bg-primary-dim transition-all"
        >
          <span className="material-symbols-outlined text-[18px]">upload_file</span>
          {t("uploadFirstSource")}
        </button>
      </div>
    );
  }

  return (
    <>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
      {documents.map((doc, index) => (
        <article
          key={doc.id}
          className="group relative bg-surface-container-lowest rounded-3xl p-5 hover:shadow-lg transition-all duration-200 flex flex-col justify-between min-h-[200px] border border-transparent hover:border-primary animate-rise"
          style={{ animationDelay: `${index * 50}ms` }}
        >
          {/* Menu */}
          <div className="absolute top-4 right-4">
            <button
              type="button"
              onClick={() => setOpenMenuId(openMenuId === doc.id ? null : doc.id)}
              className="w-7 h-7 rounded-lg text-on-surface-variant opacity-0 group-hover:opacity-100 hover:bg-surface-container-high flex items-center justify-center transition-all"
            >
              <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
                <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
              </svg>
            </button>
            {openMenuId === doc.id && (
              <div className="absolute right-0 z-20 mt-1 w-44 overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-xl animate-slideIn">
                <button
                  type="button"
                  onClick={() => void handleViewContent(doc)}
                  disabled={!canViewContent(doc)}
                  className={`flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition-colors ${
                    canViewContent(doc)
                      ? "text-on-surface hover:bg-surface-container-low"
                      : "text-on-surface-variant/60 cursor-not-allowed"
                  }`}
                >
                  <span className="material-symbols-outlined text-[16px]">visibility</span>
                  View content
                </button>
                <button
                  type="button"
                  onClick={() => void handleViewChunks(doc)}
                  disabled={!canViewChunks(doc)}
                  className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition-colors text-on-surface hover:bg-surface-container-low disabled:text-on-surface-variant/60 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                >
                  <span className="material-symbols-outlined text-[16px]">view_list</span>
                  View chunks
                </button>
                <button
                  type="button"
                  onClick={() => void handleRetry(doc)}
                  disabled={!canRetry(doc) || retryingIds.has(doc.id)}
                  className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition-colors text-on-surface hover:bg-surface-container-low disabled:text-on-surface-variant/60 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                >
                  <span className="material-symbols-outlined text-[16px]">refresh</span>
                  {retryingIds.has(doc.id) ? t("statusPending") : t("retry")}
                </button>
                <button
                  type="button"
                  onClick={() => { setEditingId(doc.id); setEditingName(doc.filename); setOpenMenuId(null); }}
                  className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-on-surface hover:bg-surface-container-low transition-colors"
                >
                  <span className="material-symbols-outlined text-[16px]">edit</span>
                  {t("rename")}
                </button>
                <button
                  type="button"
                  onClick={() => void handleDelete(doc.id)}
                  className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-error hover:bg-red-50 dark:hover:bg-red-950/30 transition-colors"
                >
                  <span className="material-symbols-outlined text-[16px]">delete</span>
                  {t("delete")}
                </button>
              </div>
            )}
          </div>

          {/* Top content */}
          <div>
            <div className="flex items-start gap-3 mb-3">
              <div className="p-3 bg-surface-container-low rounded-2xl group-hover:bg-primary-container transition-colors shrink-0">
                <span className="material-symbols-outlined text-primary text-[24px]">{getDocIcon(doc.file_type)}</span>
              </div>
              <div className="flex-1 min-w-0 pr-7">
                {editingId === doc.id ? (
                  <input
                    autoFocus
                    value={editingName}
                    onChange={(e) => setEditingName(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") void handleRenameSubmit(doc.id);
                      if (e.key === "Escape") setEditingId(null);
                    }}
                    className="w-full rounded-lg border border-primary/50 bg-surface-container-lowest px-2 py-1 text-sm font-semibold outline-none focus:ring-2 focus:ring-primary/20"
                  />
                ) : (
                  <h3 className="font-bold text-on-surface group-hover:text-primary transition-colors text-sm leading-snug truncate">
                    {doc.filename}
                  </h3>
                )}
                <div className="flex gap-1.5 mt-2 flex-wrap">
                  <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${getBadgeColors(doc.file_type)}`}>
                    {doc.file_type.toUpperCase()}
                  </span>
                  <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${STATUS_STYLES[doc.parse_status].color}`}>
                    {t(STATUS_STYLES[doc.parse_status].label)}
                  </span>
                </div>
                {doc.error_code && (
                  <p className="mt-2 text-xs text-error">{t(INGEST_ERRORS[doc.error_code])}</p>
                )}
              </div>
            </div>
          </div>

          {/* Footer */}
          <div className="flex items-center justify-between mt-auto pt-3 border-t border-outline-variant">
            <div className="text-xs text-on-surface-variant">
              <p className="font-semibold">{formatDate(doc.created_at)}</p>
            </div>
            {canRetry(doc) && editingId !== doc.id && (
              <button
                type="button"
                onClick={() => void handleRetry(doc)}
                disabled={retryingIds.has(doc.id)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-primary text-on-primary rounded-lg text-xs font-bold hover:bg-primary-dim disabled:opacity-60 disabled:cursor-wait transition-colors"
              >
                <span className="material-symbols-outlined text-[14px]">refresh</span>
                {retryingIds.has(doc.id) ? t("statusPending") : t("retry")}
              </button>
            )}
            {editingId === doc.id && (
              <div className="flex gap-1">
                <button
                  type="button"
                  onClick={() => void handleRenameSubmit(doc.id)}
                  className="px-2.5 py-1 bg-primary text-on-primary rounded-lg text-xs font-bold hover:bg-primary-dim transition-colors"
                >
                  OK
                </button>
                <button
                  type="button"
                  onClick={() => setEditingId(null)}
                  className="px-2.5 py-1 bg-surface-container text-on-surface-variant rounded-lg text-xs font-medium hover:bg-surface-container-high transition-colors"
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        </article>
      ))}

      {/* Ghost add card */}
      <button
        type="button"
        onClick={onAddSource}
        className="group border border-dashed border-outline rounded-3xl p-5 flex flex-col items-center justify-center gap-3 hover:border-primary/50 hover:bg-primary/5 transition-all min-h-[200px]"
      >
        <div className="w-12 h-12 rounded-full bg-surface-container flex items-center justify-center group-hover:bg-primary-container transition-colors">
          <span className="material-symbols-outlined text-on-surface-variant group-hover:text-primary transition-colors">
            upload_file
          </span>
        </div>
        <p className="font-bold text-on-surface-variant group-hover:text-primary transition-colors text-sm">
          {t("uploadNewSource")}
        </p>
        <p className="text-xs text-on-surface-variant text-center px-2">
          {t("fileTypesHint")}
        </p>
      </button>
      </div>

      {viewing && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm animate-fadeIn"
          onClick={() => setViewing(null)}
        >
          <div
            className="bg-surface-container-lowest rounded-xxl shadow-2xl p-6 w-full max-w-3xl mx-4 animate-rise"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <div className="min-w-0">
                <h3 className="font-bold text-lg font-headline truncate">{viewing.filename}</h3>
                {viewing.mode === "chunks" && !viewing.loading && (
                  <p className="text-xs text-on-surface-variant mt-0.5">
                    {viewing.chunks.length} {t("chunks")}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setViewing(null)}
                className="text-on-surface-variant hover:text-on-surface p-1 rounded-lg hover:bg-surface-container-low transition-colors"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>

            <div className="border-2 border-dashed rounded-[1.2rem] p-5 bg-surface-container-lowest">
              {viewing.loading ? (
                <SkeletonText />
              ) : viewing.mode === "chunks" ? (
                <div className="max-h-[60vh] overflow-y-auto space-y-3 pr-1">
                  {viewing.chunks.length > 0 ? (
                    viewing.chunks.map((chunk) => (
                      <section
                        key={chunk.id}
                        className="rounded-xl bg-surface-container-low p-4"
                      >
                        <div className="flex items-center justify-between gap-3 mb-2">
                          <span className="text-xs font-bold text-primary">
                            {t("chunk")} {chunk.chunk_index + 1}
                          </span>
                          <span className="text-xs text-on-surface-variant shrink-0">
                            {chunk.token_count ?? 0} tokens
                          </span>
                        </div>
                        <pre className="text-xs text-on-surface whitespace-pre-wrap leading-relaxed">
{chunk.content}
                        </pre>
                      </section>
                    ))
                  ) : (
                    <div className="text-sm text-on-surface-variant">{t("noContent")}</div>
                  )}
                </div>
              ) : (
                <pre className="text-xs text-on-surface whitespace-pre-wrap max-h-[60vh] overflow-y-auto">
{viewing.content || t("noContent")}
                </pre>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
