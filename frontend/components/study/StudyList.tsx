"use client";

import { SkeletonList } from "@/components/Skeleton";
import { Artifact } from "@/lib/api";
import { useUi } from "@/lib/ui";

type StudyListProps = {
  /** Null while loading. */
  artifacts: Artifact[] | null;
  activeId: string | null;
  onNew: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
};

export default function StudyList({ artifacts, activeId, onNew, onSelect, onDelete }: StudyListProps) {
  const { language, t } = useUi();

  const describe = (artifact: Artifact) => {
    if (artifact.status === "failed") return t("statusFailed");
    if (artifact.status !== "done") return t("studyInProgress");
    const date = new Date(artifact.created_at).toLocaleDateString(language === "vi" ? "vi-VN" : "en-US", {
      day: "2-digit",
      month: "2-digit",
    });
    return `${t("mindmap")} · ${date}`;
  };

  return (
    <aside className="flex h-full flex-col">
      <div className="mb-3 flex shrink-0 items-center gap-2">
        <span className="material-symbols-outlined text-[20px] text-primary">school</span>
        <h2 className="flex-1 font-headline text-sm font-bold text-on-surface">{t("studyCreated")}</h2>
        <span className="rounded-full bg-primary-container px-2 py-0.5 text-[10px] font-bold text-on-primary-container">
          {artifacts?.length ?? 0}
        </span>
      </div>

      <button
        type="button"
        onClick={onNew}
        className="mb-3 flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-3 py-2.5 text-xs font-bold text-on-primary shadow-md shadow-primary/20 transition-all hover:bg-primary-dim active:scale-[0.98]"
      >
        <span className="material-symbols-outlined text-[16px]">add</span>
        {t("studyNew")}
      </button>

      <div className="flex-1 space-y-2 overflow-y-auto pr-0.5">
        {artifacts === null && <SkeletonList />}
        {artifacts?.length === 0 && (
          <p className="py-10 text-center text-xs font-medium text-on-surface-variant">{t("studyEmpty")}</p>
        )}
        {artifacts?.map((artifact) => {
          const isActive = artifact.id === activeId;
          const isRunning = artifact.status === "pending" || artifact.status === "processing";
          return (
            <article
              key={artifact.id}
              className={`group flex items-start gap-1 rounded-xl border p-3 transition-all ${
                isActive
                  ? "border-primary/40 bg-primary-container text-on-primary-container"
                  : "border-outline-variant bg-surface-container-low hover:bg-surface-container"
              }`}
            >
              <button
                type="button"
                onClick={() => onSelect(artifact.id)}
                aria-current={isActive || undefined}
                className="flex min-w-0 flex-1 items-start gap-2 text-left"
              >
                <span
                  className={`material-symbols-outlined mt-0.5 text-[16px] ${isActive ? "text-primary" : "text-on-surface-variant"} ${
                    isRunning ? "animate-spin" : ""
                  }`}
                >
                  {isRunning ? "progress_activity" : "account_tree"}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-2 break-words text-xs font-semibold text-on-surface">{artifact.title}</span>
                  <span className={`mt-1 block text-[10px] ${artifact.status === "failed" ? "text-error" : "text-on-surface-variant"}`}>
                    {describe(artifact)}
                  </span>
                </span>
              </button>
              <button
                type="button"
                onClick={() => onDelete(artifact.id)}
                aria-label={`${t("delete")}: ${artifact.title}`}
                className="rounded-lg p-1 text-on-surface-variant opacity-0 transition hover:text-error focus-visible:opacity-100 group-hover:opacity-100"
              >
                <span className="material-symbols-outlined block text-[16px]">delete</span>
              </button>
            </article>
          );
        })}
      </div>
    </aside>
  );
}
