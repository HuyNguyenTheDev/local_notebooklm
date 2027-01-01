"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import {
  ApiError,
  WorkspaceSummary,
  createWorkspace as createWorkspaceApi,
  deleteWorkspace as deleteWorkspaceApi,
  getWorkspaces,
} from "@/lib/api";
import Illustration from "@/components/Illustration";
import { Skeleton, SkeletonGroup } from "@/components/Skeleton";
import WorkspaceIcon from "@/components/WorkspaceIcon";
import WorkspaceNameInput from "@/components/WorkspaceNameInput";
import { useUi } from "@/lib/ui";

export default function HomePage() {
  const router = useRouter();
  const { t } = useUi();
  const [workspaceName, setWorkspaceName] = useState("");
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [workspaceAlert, setWorkspaceAlert] = useState<string | null>(null);
  const [menuWorkspace, setMenuWorkspace] = useState<string | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);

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
      router.push(`/workspace/${created.id}`);
    } catch (err) {
      const isDuplicate = err instanceof ApiError && err.status === 409;
      setWorkspaceAlert(isDuplicate ? t("workspaceExistsAlert") : t("serverUnavailable"));
    }
  };

  const deleteWorkspace = async (workspace: WorkspaceSummary) => {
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
      <form onSubmit={createWorkspace} className="flex w-full max-w-xl flex-col gap-3 sm:flex-row">
        <input
          autoFocus={autoFocus}
          value={workspaceName}
          onChange={(e) => {
            setWorkspaceName(e.target.value);
            if (workspaceAlert) setWorkspaceAlert(null);
          }}
          placeholder={t("workspaceName")}
          aria-label={t("workspaceName")}
          className="h-12 w-full min-w-0 rounded-xl border border-outline bg-surface-container-lowest px-4 text-base outline-none transition-colors placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/15 sm:flex-1"
        />
        <button
          type="submit"
          className="flex h-12 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl bg-primary px-5 text-sm font-bold text-on-primary transition-all hover:bg-primary-dim active:scale-95"
        >
          <span className="material-symbols-outlined text-[18px]">add</span>
          {t("createWorkspace")}
        </button>
      </form>
      {workspaceAlert && (
        <p role="alert" className="mt-3 w-full max-w-xl text-left text-sm font-medium text-error">
          {workspaceAlert}
        </p>
      )}
    </>
  );

  return (
    <div className="min-h-full">
      <div className="mx-auto max-w-[92rem] px-6 lg:px-10">
        <div className="grid items-center gap-12 py-12 animate-fadeIn lg:grid-cols-[minmax(0,1fr)_24rem] lg:py-8 xl:grid-cols-[minmax(0,1fr)_34rem]">
          <div>
            <h1 className="mb-8 max-w-3xl text-balance font-headline text-4xl font-extrabold leading-[1.12] tracking-tight sm:text-5xl xl:text-6xl">
              {t("heroTitle1")} <span className="inline-block text-primary">{t("heroTitle2")}</span>
            </h1>
            {createForm(false)}
          </div>
          <Illustration className="hidden lg:block" />
        </div>

        {isLoading && (
          <SkeletonGroup className="grid grid-cols-1 gap-5 pt-12 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {[0, 1, 2, 3].map((index) => (
              <div key={index} className="flex min-h-[160px] gap-3 rounded-3xl bg-surface-container-lowest p-5">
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
            <div className="mb-5 flex items-center justify-between gap-4">
              <div>
                <h2 className="text-xl font-extrabold font-headline text-on-surface tracking-tight">
                  {t("yourWorkspaces")}
                </h2>
                <p className="text-sm text-on-surface-variant">{t("yourWorkspacesHint")}</p>
              </div>
              <span className="shrink-0 text-xs font-semibold text-on-surface bg-surface-container-high px-3 py-1 rounded-full">
                {workspaces.length} {t(workspaces.length === 1 ? "workspaceOne" : "workspaceMany")}
              </span>
            </div>

            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {workspaces.map((workspace, index) => (
                <article
                  key={workspace.id}
                  className="group relative bg-surface-container-lowest rounded-3xl p-5 min-h-[168px] border border-transparent transition-all duration-200 focus-within:border-primary hover:-translate-y-0.5 hover:border-primary hover:shadow-lg animate-rise"
                  style={{ animationDelay: `${index * 60}ms` }}
                >
                  {/* Menu button */}
                  <button
                    type="button"
                    onClick={() => {
                      setMenuWorkspace((cur) => (cur === workspace.id ? null : workspace.id));
                    }}
                    className="absolute right-12 top-4 z-10 h-7 w-7 rounded-lg text-on-surface-variant opacity-0 group-hover:opacity-100 focus-visible:opacity-100 hover:bg-surface-container-high flex items-center justify-center transition-all"
                    aria-label={t("moreActions")}
                  >
                    <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
                      <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
                    </svg>
                  </button>

                  {/* Dropdown */}
                  {menuWorkspace === workspace.id && (
                    <div className="absolute right-5 top-12 z-20 min-w-[160px] overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-xl animate-slideIn">
                      <button
                        type="button"
                        onClick={() => {
                          setMenuWorkspace(null);
                          setRenamingId(workspace.id);
                        }}
                        className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm transition-colors hover:bg-surface-container-low"
                      >
                        <span className="material-symbols-outlined text-[16px]">edit</span>
                        {t("renameWorkspace")}
                      </button>
                      <button
                        type="button"
                        onClick={() => void deleteWorkspace(workspace)}
                        className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-sm text-error transition-colors hover:bg-red-50 dark:hover:bg-red-950/30"
                      >
                        <span className="material-symbols-outlined text-[16px]">delete</span>
                        {t("deleteWorkspace")}
                      </button>
                    </div>
                  )}

                  <div className="mb-4 flex items-start justify-between">
                    <WorkspaceIcon name={workspace.name} />
                    <span
                      aria-hidden="true"
                      className="material-symbols-outlined text-[20px] text-on-surface-variant transition-colors group-hover:text-primary"
                    >
                      arrow_outward
                    </span>
                  </div>
                  {renamingId === workspace.id ? (
                    <WorkspaceNameInput
                      workspaceId={workspace.id}
                      name={workspace.name}
                      onRenamed={({ id, name }) =>
                        setWorkspaces((current) => current.map((item) => (item.id === id ? { ...item, name } : item)))
                      }
                      onClose={() => setRenamingId(null)}
                      className="-ml-[9px] text-lg font-bold"
                    />
                  ) : (
                    <h3 className="truncate font-headline text-lg font-bold transition-colors group-hover:text-primary">
                      {/* The link covers the whole card */}
                      <Link
                        href={`/workspace/${workspace.id}`}
                        title={workspace.name}
                        className="outline-none after:absolute after:inset-0 after:rounded-3xl"
                      >
                        {workspace.name}
                      </Link>
                    </h3>
                  )}
                  <p className="mt-1 flex justify-between gap-3 text-xs text-on-surface-variant">
                    <span>
                      {workspace.document_count} {t(workspace.document_count === 1 ? "documentOne" : "documentMany")}
                    </span>
                    <span>{formatDate(workspace.created_at)}</span>
                  </p>
                </article>
              ))}

              {/* Ghost add card */}
              <button
                type="button"
                onClick={() => {
                  setWorkspaceAlert(null);
                  setShowCreateModal(true);
                }}
                className="group border border-dashed border-outline rounded-3xl p-5 flex flex-col items-center justify-center gap-3 hover:border-primary/50 hover:bg-primary/5 transition-all min-h-[168px]"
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
                className={`border border-dashed rounded-[1.2rem] flex flex-col items-center justify-center p-6 text-center transition-colors ${
                  workspaceAlert
                    ? "border-primary bg-primary/5"
                    : "border-outline"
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
            <span>CiteMate v1.0</span>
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
