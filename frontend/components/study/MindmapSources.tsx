"use client";

import { KeyboardEvent, PointerEvent, useRef, useState } from "react";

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

const DEFAULT_WIDTH = 320;
const MIN_WIDTH = 260;
const MAP_WIDTH = 320; // Always left for the map
const KEY_STEP = 32;
const WIDTH_KEY = "study-sources-width"; // In the browser, so every idea opens as wide as the last

/** The passages that an idea comes from, or all those of a branch. */
export default function MindmapSources({ box, sources, onAsk, onClose }: MindmapSourcesProps) {
  const { t } = useUi();
  const found = box.passageIds.filter((id) => id in sources);
  const deletedCount = box.passageIds.length - found.length;
  const panelRef = useRef<HTMLElement>(null);
  // Where the mouse was when it took the edge, and how wide the panel was.
  const grabbedRef = useRef<{ x: number; width: number } | null>(null);
  const [width, setWidth] = useState(() => Number(window.localStorage.getItem(WIDTH_KEY)) || DEFAULT_WIDTH);

  // In a small window the panel can be narrower than what was saved.
  const getWidth = () => panelRef.current?.offsetWidth ?? width;
  const getMaxWidth = () => Math.max(MIN_WIDTH, (panelRef.current?.parentElement?.clientWidth ?? 0) - MAP_WIDTH);

  const resize = (wanted: number) => {
    const next = Math.round(Math.max(MIN_WIDTH, Math.min(wanted, getMaxWidth())));
    setWidth(next);
    window.localStorage.setItem(WIDTH_KEY, String(next));
  };

  const handlePointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return;
    event.preventDefault(); // Do not select text
    event.currentTarget.focus();
    event.currentTarget.setPointerCapture(event.pointerId);
    grabbedRef.current = { x: event.clientX, width: getWidth() };
  };

  const handlePointerMove = (event: PointerEvent<HTMLDivElement>) => {
    const grabbed = grabbedRef.current;
    if (grabbed) resize(grabbed.width + grabbed.x - event.clientX);
  };

  const release = () => {
    grabbedRef.current = null;
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // The panel is on the right, so its edge moves left to make it wider.
    const widths: Record<string, number> = {
      ArrowLeft: getWidth() + KEY_STEP,
      ArrowRight: getWidth() - KEY_STEP,
      Home: MIN_WIDTH,
      End: getMaxWidth(),
    };
    if (!(event.key in widths)) return;
    event.preventDefault();
    resize(widths[event.key]);
  };

  return (
    <aside
      ref={panelRef}
      aria-label={t("mindmapSources")}
      className="relative flex shrink-0 flex-col gap-3.5 border-l border-outline-variant/20 bg-white p-4 dark:bg-slate-900"
      style={{ width, minWidth: MIN_WIDTH, maxWidth: `calc(100% - ${MAP_WIDTH}px)` }}
    >
      <div
        role="separator"
        tabIndex={0}
        aria-orientation="vertical"
        aria-label={t("mindmapResize")}
        aria-valuenow={width}
        aria-valuemin={MIN_WIDTH}
        title={t("mindmapResizeTip")}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={release}
        onPointerCancel={release}
        onDoubleClick={() => resize(DEFAULT_WIDTH)}
        onKeyDown={handleKeyDown}
        className="group absolute inset-y-0 -left-2 z-10 flex w-4 cursor-col-resize touch-none items-center justify-center outline-none"
      >
        <span className="absolute inset-y-0 w-0.5 transition-colors group-hover:bg-primary/50 group-focus-visible:bg-primary group-active:bg-primary" />
        <span className="relative h-10 w-1.5 rounded-full bg-outline-variant transition-colors group-hover:bg-primary group-focus-visible:bg-primary group-active:bg-primary dark:bg-slate-500" />
      </div>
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
