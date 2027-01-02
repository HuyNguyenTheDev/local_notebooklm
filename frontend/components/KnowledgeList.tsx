"use client";

import { useState } from "react";

import {
  DocumentChunk,
  DocumentPreview,
  deleteDocument,
  getDocumentChunks,
  getDocumentContent,
  renameDocument,
} from "@/lib/api";
import { SkeletonText } from "@/components/Skeleton";
import { FILE_BADGE_COLORS, FILE_ICONS, INGEST_ERRORS, isSearchable, STATUS_STYLES } from "@/lib/documents";
import { useUi } from "@/lib/ui";

type KnowledgeListProps = {
  workspaceId: string;
  documents: DocumentPreview[];
  onDeleted: () => void;
  onAddSource: () => void;
  /** The documents that the chat must not search. */
  deselectedIds: ReadonlySet<string>;
  onDeselectedChange: (ids: ReadonlySet<string>) => void;
};

const CHECKBOX = "h-4 w-4 shrink-0 cursor-pointer accent-primary";

export default function KnowledgeList({
  workspaceId,
  documents,
  onDeleted,
  onAddSource,
  deselectedIds,
  onDeselectedChange,
}: KnowledgeListProps) {
  const { language, t } = useUi();
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingName, setEditingName] = useState("");
  const [isRenaming, setIsRenaming] = useState(false);
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);
  const [viewing, setViewing] = useState<{
    id: string;
    filename: string;
    mode: "content" | "chunks";
    content: string;
    chunks: DocumentChunk[];
    loading: boolean;
  } | null>(null);

  const searchable = documents.filter(isSearchable);
  const selectedCount = searchable.filter((doc) => !deselectedIds.has(doc.id)).length;
  const allSelected = selectedCount === searchable.length;

  const toggleAll = () =>
    onDeselectedChange(new Set(allSelected ? searchable.map((doc) => doc.id) : []));

  const toggle = (id: string) => {
    const next = new Set(deselectedIds);
    if (!next.delete(id)) next.add(id);
    onDeselectedChange(next);
  };

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleDateString(language === "vi" ? "vi-VN" : "en-US", { dateStyle: "short" });
  };

  const handleDelete = async (id: string) => {
    await deleteDocument(id, workspaceId);
    setOpenMenuId(null);
    onDeleted();
  };

  const canViewContent = (doc: DocumentPreview) => doc.parse_status === "done";
  const canViewChunks = (doc: DocumentPreview) => doc.parse_status === "done";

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

  const handleRenameStart = (id: string, currentName: string) => {
    setEditingId(id);
    setEditingName(currentName);
    setOpenMenuId(null);
  };

  const handleRenameSubmit = async (id: string) => {
    if (!editingName.trim()) { setEditingId(null); return; }
    try {
      setIsRenaming(true);
      await renameDocument(id, editingName, workspaceId);
      onDeleted();
    } finally {
      setEditingId(null);
      setIsRenaming(false);
    }
  };

  return (
    <>
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="flex items-center gap-2 mb-3 shrink-0">
        <span className="material-symbols-outlined text-primary text-[20px]">layers</span>
        <div className="flex-1 min-w-0">
          <h2 className="font-bold text-on-surface text-sm font-headline">{t("knowledgeTitle")}</h2>
        </div>
        <span className="text-xs font-bold bg-primary-container text-on-primary-container px-2 py-0.5 rounded-full">
          {documents.length}
        </span>
      </div>

      <button
        type="button"
        onClick={onAddSource}
        className="flex w-full shrink-0 items-center justify-center gap-2 rounded-xl bg-primary px-3 py-2.5 text-xs font-bold text-on-primary transition-colors hover:bg-primary-dim"
      >
        <span aria-hidden="true" className="material-symbols-outlined text-[16px]">upload_file</span>
        {t("addSource")}
      </button>
      <p className="mb-3 mt-1.5 shrink-0 text-center text-xs leading-relaxed text-on-surface-variant">
        {t("dropHint")}
        <br />
        {t("fileTypesHint")}
      </p>

      {searchable.length > 0 && (
        <label className="mb-2 flex shrink-0 cursor-pointer items-center justify-end gap-3 pr-3.5 text-xs font-medium text-on-surface">
          {t("selectAll")}
          <input
            type="checkbox"
            checked={allSelected}
            // Some but not all: the browser shows a dash. This state cannot be set in HTML.
            ref={(input) => {
              if (input) input.indeterminate = selectedCount > 0 && !allSelected;
            }}
            onChange={toggleAll}
            className={CHECKBOX}
          />
        </label>
      )}

      {/* List */}
      <div className="flex-1 overflow-y-auto space-y-2 pr-0.5">
        {documents.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-10 text-center">
            <span className="material-symbols-outlined text-3xl text-on-surface-variant mb-2">folder_open</span>
            <p className="text-xs font-medium text-on-surface-variant">{t("noDocs")}</p>
          </div>
        ) : (
          documents.map((doc, index) => (
            <article
              key={doc.id}
              className="group rounded-xl bg-surface-container-lowest hover:bg-surface-container-low p-3 transition-all animate-fadeIn"
              style={{ animationDelay: `${index * 40}ms` }}
            >
              <div className="flex items-start gap-2.5">
                {/* Icon */}
                <div className="w-8 h-8 rounded-lg bg-surface-container flex items-center justify-center shrink-0">
                  <span className="material-symbols-outlined text-primary text-[16px]">
                    {FILE_ICONS[doc.file_type.toLowerCase()] ?? "description"}
                  </span>
                </div>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  {editingId === doc.id ? (
                    <input
                      autoFocus
                      type="text"
                      value={editingName}
                      onChange={(e) => setEditingName(e.target.value)}
                      placeholder={t("renamePlaceholder")}
                      className="w-full rounded-lg border border-primary/50 bg-surface-container-lowest px-2 py-1 text-xs font-semibold outline-none focus:ring-2 focus:ring-primary/20"
                      onKeyDown={(e) => {
                        if (e.key === "Enter") void handleRenameSubmit(doc.id);
                        if (e.key === "Escape") setEditingId(null);
                      }}
                    />
                  ) : (
                    <p className="text-xs font-semibold text-on-surface truncate group-hover:text-primary transition-colors">
                      {doc.filename}
                    </p>
                  )}
                  <div className="flex flex-wrap items-center gap-1.5 mt-1">
                    <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${FILE_BADGE_COLORS[doc.file_type.toLowerCase()] ?? "bg-surface-container text-on-surface-variant"}`}>
                      {doc.file_type.toUpperCase()}
                    </span>
                    <span className={`whitespace-nowrap text-xs font-semibold px-1.5 py-0.5 rounded ${STATUS_STYLES[doc.parse_status].color}`}>
                      {t(STATUS_STYLES[doc.parse_status].label)}
                    </span>
                    <span className="text-xs text-on-surface-variant">{formatDate(doc.created_at)}</span>
                  </div>
                  {doc.error_code && (
                    <p className="mt-1 text-xs text-error">{t(INGEST_ERRORS[doc.error_code])}</p>
                  )}
                </div>

                {/* Actions */}
                <div className="relative shrink-0">
                  {editingId === doc.id ? (
                    <div className="flex gap-1">
                      <button
                        type="button"
                        onClick={() => void handleRenameSubmit(doc.id)}
                        disabled={isRenaming}
                        className="px-2 py-1 bg-primary text-on-primary rounded-lg text-xs font-bold hover:bg-primary-dim transition-colors disabled:opacity-50"
                      >
                        OK
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        disabled={isRenaming}
                        className="px-2 py-1 bg-surface-container text-on-surface-variant rounded-lg text-xs font-medium hover:bg-surface-container-high transition-colors"
                      >
                        ✕
                      </button>
                    </div>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => setOpenMenuId(openMenuId === doc.id ? null : doc.id)}
                        className="w-6 h-6 flex items-center justify-center rounded-lg text-on-surface-variant opacity-0 group-hover:opacity-100 hover:bg-surface-container-high transition-all"
                      >
                        <svg className="h-3 w-3" fill="currentColor" viewBox="0 0 20 20">
                          <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
                        </svg>
                      </button>
                      {openMenuId === doc.id && (
                        <div className="absolute right-0 z-50 mt-1 w-44 overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-xl animate-slideIn">
                          <button
                            type="button"
                            onClick={() => void handleViewContent(doc)}
                            disabled={!canViewContent(doc)}
                            className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-on-surface hover:bg-surface-container-low transition-colors disabled:text-on-surface-variant/60 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                          >
                            <span className="material-symbols-outlined text-[14px]">visibility</span>
                            View content
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleViewChunks(doc)}
                            disabled={!canViewChunks(doc)}
                            className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-on-surface hover:bg-surface-container-low transition-colors disabled:text-on-surface-variant/60 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                          >
                            <span className="material-symbols-outlined text-[14px]">view_list</span>
                            View chunks
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRenameStart(doc.id, doc.filename)}
                            className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-on-surface hover:bg-surface-container-low transition-colors"
                          >
                            <span className="material-symbols-outlined text-[14px]">edit</span>
                            {t("rename")}
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleDelete(doc.id)}
                            className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-error hover:bg-red-50 dark:hover:bg-red-950/30 transition-colors"
                          >
                            <span className="material-symbols-outlined text-[14px]">delete</span>
                            {t("delete")}
                          </button>
                        </div>
                      )}
                    </>
                  )}
                </div>

                {isSearchable(doc) && (
                  <input
                    type="checkbox"
                    checked={!deselectedIds.has(doc.id)}
                    onChange={() => toggle(doc.id)}
                    aria-label={`${t("searchThisDocument")} ${doc.filename}`}
                    className={`${CHECKBOX} mt-1`}
                  />
                )}
              </div>
            </article>
          ))
        )}
      </div>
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
                          {chunk.page_start !== null && ` · ${t("page")} ${chunk.page_start}`}
                          {chunk.page_end !== chunk.page_start && `–${chunk.page_end}`}
                        </span>
                        <span className="text-xs text-on-surface-variant shrink-0">
                          {chunk.token_count ?? 0} tokens
                        </span>
                      </div>
                      {chunk.heading && (
                        <p className="text-xs font-semibold text-on-surface-variant mb-2 break-words">
                          {chunk.heading}
                        </p>
                      )}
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
