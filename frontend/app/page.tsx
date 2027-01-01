"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import {
  ApiError,
  WorkspacePreview,
  createWorkspace as createWorkspaceApi,
  deleteWorkspace as deleteWorkspaceApi,
  getWorkspaces,
} from "@/lib/api";
import { Skeleton, SkeletonGroup } from "@/components/Skeleton";
import { useUi } from "@/lib/ui";

const WORKSPACE_ICONS = ["📘", "📗", "📙", "📕", "📓", "🧠", "🗂️", "📝"];

function pickIcon(seed: string) {
  let hash = 0;
  for (let i = 0; i < seed.length; i++) hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
  return WORKSPACE_ICONS[hash % WORKSPACE_ICONS.length];
}

const DOC_TYPE_ICONS: Record<string, string> = {
  pdf: "picture_as_pdf",
  txt: "text_snippet",
  md: "article",
};

function docIcon(type: string) {
  return DOC_TYPE_ICONS[type.toLowerCase()] ?? "description";
}

export default function HomePage() {
  const router = useRouter();
  const { t } = useUi();
  const [workspaceName, setWorkspaceName] = useState("");
  const [workspaces, setWorkspaces] = useState<WorkspacePreview[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [workspaceAlert, setWorkspaceAlert] = useState<string | null>(null);
  const [menuWorkspace, setMenuWorkspace] = useState<string | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    getWorkspaces()
      .then(setWorkspaces, () => setWorkspaceAlert(t("serverUnavailable")))
      .finally(() => setIsLoading(false));
  }, [t]);

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" }).format(d);
  };

  const createWorkspace = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const name = workspaceName.trim();
    if (!name) {
      setWorkspaceAlert(t("workspaceNameRequired"));
      return;
    }

    setWorkspaceAlert(null);
    try {
      const created = await createWorkspaceApi(name);
      openWorkspace(created);
    } catch (err) {
      const isDuplicate = err instanceof ApiError && err.status === 409;
      setWorkspaceAlert(isDuplicate ? t("workspaceExistsAlert") : t("serverUnavailable"));
    }
  };

  const openWorkspace = (workspace: WorkspacePreview) => {
    router.push(`/workspace/${workspace.id}`);
  };

  const deleteWorkspace = async (workspace: WorkspacePreview) => {
    setMenuWorkspace(null);
    try {
      await deleteWorkspaceApi(workspace.id);
      setWorkspaces((current) => current.filter((item) => item.id !== workspace.id));
    } catch {
      setWorkspaceAlert(t("serverUnavailable"));
    }
  };

  const hasWorkspaces = workspaces.length > 0;

  // On the page and in the dialog
  const createForm = (autoFocus: boolean) => (
    <>
      <form onSubmit={createWorkspace} className="flex w-full max-w-md flex-col gap-3 sm:flex-row">
        <input
          autoFocus={autoFocus}
          value={workspaceName}
          onChange={(e) => {
            setWorkspaceName(e.target.value);
            if (workspaceAlert) setWorkspaceAlert(null);
          }}
          placeholder={t("workspaceName")}
          aria-label={t("workspaceName")}
          className="h-11 w-full min-w-0 rounded-xl border border-outline bg-well px-4 text-sm outline-none transition-colors placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/15 sm:flex-1"
        />
        <button
          type="submit"
          className="flex h-11 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl bg-primary px-5 text-sm font-bold text-on-primary shadow-md shadow-primary/20 transition-all hover:bg-primary-dim active:scale-95"
        >
          <span className="material-symbols-outlined text-[18px]">add</span>
          {t("createWorkspace")}
        </button>
      </form>
      {workspaceAlert && (
        <p role="alert" className="mt-3 w-full max-w-md text-left text-sm font-medium text-error">
          {workspaceAlert}
        </p>
      )}
    </>
  );

  return (
    <div className="min-h-full relative overflow-hidden">
      {/* Background decorative blobs */}
      <div className="absolute -top-32 -right-32 w-96 h-96 bg-primary/5 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute -bottom-32 -left-32 w-96 h-96 bg-secondary/5 rounded-full blur-[120px] pointer-events-none" />

      <div className="relative z-10 max-w-5xl mx-auto px-6 py-5">
        {/* Hero */}
        <div className="text-center mb-12 max-w-2xl mx-auto animate-fadeIn">
          <h1 className="text-4xl sm:text-5xl font-extrabold text-on-surface mb-5 tracking-tight leading-tight font-headline">
            {t("heroTitle1")}{" "}
            <br />
            <span className="text-primary">
              {t("heroTitle2")}
            </span>
          </h1>
        </div>

        {/* Create Workspace + Upload Grid */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 mb-6 animate-rise">
          {/* Main Upload / Create area */}
          <div className="md:col-span-8 border border-outline-variant bg-surface-container-lowest rounded-xxl p-1.5 group transition-all duration-300 hover:shadow-[0_12px_40px_rgba(42,52,57,0.06)]">
            <div
              className="h-full border-2 border-dashed border-outline group-hover:border-primary rounded-[1.2rem] flex flex-col items-center justify-center p-6 text-center transition-colors"
            >
              <div className="w-20 h-20 rounded-full bg-surface-container-low flex items-center justify-center mb-5 group-hover:scale-110 transition-transform duration-500">
                <span className="material-symbols-outlined text-4xl text-primary">create_new_folder</span>
              </div>
              <h3 className="text-xl font-bold font-headline mb-2">
                {hasWorkspaces || isLoading ? t("newWorkspace") : t("createFirstWorkspace")}
              </h3>
              <p className="text-on-surface-variant text-sm mb-7">
                {hasWorkspaces || isLoading ? t("enterNameHint") : t("enterNameFirst")}
              </p>

              {createForm(false)}
            </div>
          </div>

          {/* Quick action cards */}
          <div className="md:col-span-4 flex flex-col gap-3">
            {/* Tip card */}
            <div className="bg-primary-container rounded-xxl p-5 flex items-start gap-3">
              <span
                className="material-symbols-outlined text-primary mt-0.5 shrink-0"
                style={{ fontVariationSettings: "'FILL' 1" }}
              >
                lightbulb
              </span>
              <p className="text-[11px] font-medium text-on-primary-container leading-relaxed">
                {t("tipSeparateWorkspaces")}
              </p>
            </div>

            {/* Format info */}
            <div className="bg-surface-container-low border border-outline-variant rounded-xxl p-5 flex flex-1 flex-col gap-3">
              <p className="text-xs font-bold text-on-surface-variant uppercase tracking-wider">{t("supportedFormats")}</p>
              {[
                { icon: "picture_as_pdf", label: t("formatPdf"), color: "text-red-500" },
                { icon: "text_snippet", label: t("formatText"), color: "text-blue-500" },
                { icon: "article", label: "Markdown (.md)", color: "text-purple-500" },
              ].map(({ icon, label, color }) => (
                <div key={label} className="flex items-center gap-2.5">
                  <span className={`material-symbols-outlined text-[18px] ${color}`}>{icon}</span>
                  <span className="text-xs text-on-surface-variant">{label}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {isLoading && (
          <SkeletonGroup className="grid grid-cols-1 gap-5 pt-12 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((index) => (
              <div key={index} className="flex min-h-[160px] gap-3 rounded-3xl border border-outline-variant bg-surface-container-lowest p-5">
                <Skeleton className="h-12 w-12 shrink-0 rounded-2xl" />
                <div className="flex-1 space-y-3 pt-1">
                  <Skeleton className="h-2.5 w-1/3" />
                  <Skeleton className="h-3.5 w-4/5" />
                </div>
              </div>
            ))}
          </SkeletonGroup>
        )}

        {/* Workspace Grid */}
        {hasWorkspaces && (
          <section className="animate-rise" style={{ animationDelay: "100ms" }}>
            <div className="flex items-center justify-between mb-5">
              <h2 className="text-xl font-extrabold font-headline text-on-surface tracking-tight">
                {t("yourWorkspaces")}
              </h2>
              <span className="text-xs font-semibold text-on-surface bg-surface-container-high px-3 py-1 rounded-full">
                {workspaces.length} {t(workspaces.length === 1 ? "workspaceOne" : "workspaceMany")}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {workspaces.map((workspace, index) => (
                <article
                  key={workspace.id}
                  className="group relative bg-surface-container-lowest rounded-3xl p-5 hover:shadow-lg transition-all duration-200 flex flex-col justify-between min-h-[160px] cursor-pointer border border-outline-variant hover:border-primary animate-rise"
                  style={{ animationDelay: `${index * 60}ms` }}
                  onClick={() => openWorkspace(workspace)}
                >
                  {/* Menu button */}
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setMenuWorkspace((cur) => (cur === workspace.id ? null : workspace.id));
                    }}
                    className="absolute top-4 right-4 z-10 w-7 h-7 rounded-lg text-on-surface-variant opacity-0 group-hover:opacity-100 focus-visible:opacity-100 hover:bg-surface-container-high flex items-center justify-center transition-all"
                    aria-label={t("moreActions")}
                  >
                    <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
                      <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
                    </svg>
                  </button>

                  {/* Dropdown */}
                  {menuWorkspace === workspace.id && (
                    <div className="absolute right-4 top-12 z-20 min-w-[160px] overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-xl animate-slideIn">
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); void deleteWorkspace(workspace); }}
                        className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-error transition-colors hover:bg-red-50 dark:hover:bg-red-950/30"
                      >
                        <span className="material-symbols-outlined text-[16px]">delete</span>
                        {t("deleteWorkspace")}
                      </button>
                    </div>
                  )}

                  {/* Content */}
                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-12 h-12 rounded-2xl bg-surface-container flex items-center justify-center text-2xl group-hover:scale-110 transition-transform">
                      {pickIcon(workspace.name)}
                    </div>
                    <div className="flex-1 min-w-0 pr-7">
                      <p className="text-[10px] font-bold uppercase tracking-widest text-on-surface-variant mb-0.5">
                        {t("workspace")}
                      </p>
                      <h3 className="font-bold text-on-surface group-hover:text-primary transition-colors truncate text-sm">
                        {workspace.name}
                      </h3>
                    </div>
                  </div>

                  <div className="flex items-center justify-between mt-auto pt-3 border-t border-outline-variant">
                    <p className="text-[11px] text-on-surface-variant">
                      {t("workspaceCreatedAt")}: {formatDate(workspace.created_at)}
                    </p>
                    <span className="material-symbols-outlined text-[16px] text-on-surface-variant group-hover:text-primary transition-colors">
                      arrow_forward
                    </span>
                  </div>
                </article>
              ))}

              {/* Ghost add card */}
              <button
                type="button"
                onClick={() => {
                  setWorkspaceAlert(null);
                  setShowCreateModal(true);
                }}
                className="group border-2 border-dashed border-outline rounded-3xl p-5 flex flex-col items-center justify-center gap-3 hover:border-primary/50 hover:bg-primary/5 transition-all min-h-[160px]"
              >
                <div className="w-10 h-10 rounded-full bg-surface-container flex items-center justify-center group-hover:bg-primary-container transition-colors">
                  <span className="material-symbols-outlined text-on-surface-variant group-hover:text-primary transition-colors text-[20px]">
                    add
                  </span>
                </div>
                <p className="text-sm font-bold text-on-surface-variant group-hover:text-primary transition-colors">
                  {t("newWorkspace")}
                </p>
              </button>
            </div>
          </section>
        )}

        {showCreateModal && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm animate-fadeIn"
            onClick={() => setShowCreateModal(false)}
          >
            <div
              className="bg-surface-container-lowest rounded-xxl shadow-2xl p-6 w-full max-w-lg mx-4 animate-rise"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-bold text-lg font-headline">{t("createWorkspace")}</h3>
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="flex text-on-surface-variant hover:text-on-surface p-1 rounded-lg hover:bg-surface-container-low transition-colors"
                  aria-label={t("close")}
                >
                  <span className="material-symbols-outlined text-[20px]">close</span>
                </button>
              </div>

              <div
                className={`border-2 border-dashed rounded-[1.2rem] flex flex-col items-center justify-center p-6 text-center transition-colors ${
                  workspaceAlert
                    ? "border-primary bg-primary/5"
                    : "border-outline-variant"
                }`}
              >
                <div className="w-16 h-16 rounded-full bg-surface-container-low flex items-center justify-center mb-4">
                  <span className="material-symbols-outlined text-3xl text-primary">add</span>
                </div>
                <h4 className="text-lg font-bold font-headline mb-2">{t("newWorkspace")}</h4>
                <p className="text-on-surface-variant text-sm mb-6">{t("enterNameHint")}</p>

                {createForm(true)}
              </div>
            </div>
          </div>
        )}

        {/* Footer meta */}
        <div className="mt-16 flex flex-col sm:flex-row items-center justify-between border-t border-outline-variant pt-6 text-on-surface-variant text-xs gap-3">
          <div className="flex items-center gap-5">
            <span className="flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" /> {t("aiSystemsActive")}
            </span>
            <span>Local NotebookLM v1.0</span>
          </div>
          <div className="flex items-center gap-5">
            <span className="hover:text-primary cursor-pointer transition-colors">{t("privacy")}</span>
            <span className="hover:text-primary cursor-pointer transition-colors">{t("documentation")}</span>
          </div>
        </div>
      </div>

      {/* Help floating tooltip */}
      {/* <div className="fixed bottom-8 right-8 glass dark:bg-slate-900/80 p-3.5 rounded-xl shadow-[0_12px_40px_rgba(42,52,57,0.1)] flex items-center gap-3 border border-white/20 z-50">
        <span className="w-2 h-2 rounded-full bg-primary animate-pulse" />
        <p className="text-xs font-medium text-on-surface">{t("helpTooltip")}</p>
        <button
          type="button"
          className="bg-primary text-on-primary p-1.5 rounded-lg hover:scale-105 transition-transform"
        >
          <span className="material-symbols-outlined text-[16px] leading-none">chat_bubble</span>
        </button>
      </div> */}
    </div>
  );
}
