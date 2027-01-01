"use client";

import { SourcePassage } from "@/lib/api";
import { formatLocation } from "@/lib/documents";
import { Box, ROOT_ID } from "@/lib/mindmap";
import { useUi } from "@/lib/ui";

type MindmapSourcesProps = {
  box: Box;
  sources: Record<string, SourcePassage>;
  onAsk: () => void;
  onClose: () => void;
};

/** The passages that an idea comes from, or all those of a branch. */
export default function MindmapSources({ box, sources, onAsk, onClose }: MindmapSourcesProps) {
  const { t } = useUi();
  const found = box.passageIds.filter((id) => id in sources);
  const deletedCount = box.passageIds.length - found.length;

  return (
    <aside
      aria-label={t("mindmapSources")}
      className="flex w-80 shrink-0 flex-col gap-3.5 border-l border-outline-variant/20 bg-white p-4 dark:bg-slate-900"
    >
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-xs text-on-surface-variant">
            {box.id === ROOT_ID ? t("mindmapEverything") : box.path.join(" › ")}
          </p>
          <h2 className="mt-0.5 break-words font-headline text-lg font-extrabold leading-6 text-on-surface">{box.title}</h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label={t("close")}
          className="-mr-2 -mt-2 flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-on-surface-variant transition-colors hover:bg-surface-container-low hover:text-on-surface"
        >
          <span className="material-symbols-outlined text-[20px]">close</span>
        </button>
      </div>

      <button
        type="button"
        onClick={onAsk}
        className="flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-primary text-[13px] font-bold text-on-primary transition-colors hover:bg-primary-dim"
      >
        <span className="material-symbols-outlined text-[16px]">chat</span>
        {t("mindmapAsk")}
      </button>

      <p className="text-[13px] font-bold text-on-surface">
        {t("mindmapSources")}: {found.length}
      </p>
      {deletedCount > 0 && (
        <p className="rounded-xl bg-surface-container-low px-3 py-2 text-xs text-on-surface-variant">
          {t("mindmapDeletedSources")}: {deletedCount}
        </p>
      )}
      <ul className="flex min-h-0 flex-1 flex-col gap-2.5 overflow-y-auto">
        {found.map((id) => (
          <li key={id} className="rounded-2xl border border-outline-variant/40 px-3.5 py-3">
            <p className="break-words text-xs font-semibold text-on-surface">{sources[id].filename}</p>
            <p className="text-[11px] font-medium text-primary dark:text-indigo-300">{formatLocation(sources[id], t)}</p>
            <p className="mt-2 whitespace-pre-wrap break-words text-xs leading-relaxed text-on-surface-variant">
              {sources[id].content}
            </p>
          </li>
        ))}
      </ul>
    </aside>
  );
}
