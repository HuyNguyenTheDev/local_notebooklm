"use client";

import { SkeletonList } from "@/components/Skeleton";
import { Artifact } from "@/lib/api";
import { KIND_ICONS } from "@/lib/study";
import { useUi } from "@/lib/ui";

type StudyListProps = {
  /** Null while loading. */
  artifacts: Artifact[] | null;
  activeId: string | null;
  onNew: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
};

/** A column on the left. On a phone it is a row that scrolls to the side, to leave room for the content. */
export default function StudyList({ artifacts, activeId, onNew, onSelect, onDelete }: StudyListProps) {
  const { language, t } = useUi();

  const describe = (artifact: Artifact) => {
    if (artifact.status === "failed") return t("statusFailed");
    if (artifact.status !== "done") return t("studyInProgress");
    const date = new Date(artifact.created_at).toLocaleDateString(language === "vi" ? "vi-VN" : "en-US", {
      day: "2-digit",
      month: "2-digit",
    });
    // Two quizzes of the same documents have the same title.
    const { question_count: count, difficulty } = artifact.input;
    const details = count && difficulty ? [`${count} ${t("quizUnit")}`, t(difficulty)] : [];
    return [t(artifact.kind), ...details, date].join(" · ");
  };

  return (
    <aside className="flex gap-2 sm:h-full sm:flex-col sm:gap-0">
      <div className="mb-3 hidden shrink-0 items-center gap-2 sm:flex">
        <span className="material-symbols-outlined text-[20px] text-primary">school</span>
        <h2 className="flex-1 font-headline text-sm font-bold text-on-surface">{t("studyCreated")}</h2>
        <span className="rounded-full bg-primary-container px-2 py-0.5 text-xs font-bold text-on-primary-container">
          {artifacts?.length ?? 0}
        </span>
      </div>

      <button
        type="button"
        onClick={onNew}
        className="flex shrink-0 items-center justify-center gap-2 rounded-xl bg-primary px-3 py-2.5 sm:mb-3 sm:w-full text-xs font-bold text-on-primary transition-all hover:bg-primary-dim active:scale-[0.98]"
      >
        <span className="material-symbols-outlined text-[16px]">add</span>
        {t("studyNew")}
      </button>

      <div className="flex min-w-0 flex-1 gap-2 overflow-x-auto sm:block sm:space-y-2 sm:overflow-y-auto sm:pr-0.5">
        {artifacts === null && <SkeletonList />}
        {artifacts?.length === 0 && (
          <p className="self-center text-center sm:py-10 text-xs font-medium text-on-surface-variant">{t("studyEmpty")}</p>
        )}
        {artifacts?.map((artifact) => {
          const isActive = artifact.id === activeId;
          const isRunning = artifact.status === "pending" || artifact.status === "processing";
          return (
            <article
              key={artifact.id}
              className={`group flex w-52 shrink-0 items-start gap-1 rounded-xl border p-3 sm:w-auto transition-all ${
                isActive
                  ? "border-primary/40 bg-primary-container text-on-primary-container"
                  : "border-transparent bg-surface-container-lowest hover:bg-surface-container-low"
              }`}
            >
              <button
                type="button"
                onClick={() => onSelect(artifact.id)}
                aria-current={isActive || undefined}
                className="flex min-w-0 flex-1 items-start gap-2 text-left"
              >
                <span
                  aria-hidden="true"
                  className={`material-symbols-outlined mt-0.5 text-[16px] ${isActive ? "text-primary" : "text-on-surface-variant"} ${
                    isRunning ? "animate-spin" : ""
                  }`}
                >
                  {isRunning ? "progress_activity" : KIND_ICONS[artifact.kind]}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-2 break-words text-xs font-semibold text-on-surface">{artifact.title}</span>
                  <span className={`mt-1 block text-xs ${artifact.status === "failed" ? "text-error" : "text-on-surface-variant"}`}>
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
