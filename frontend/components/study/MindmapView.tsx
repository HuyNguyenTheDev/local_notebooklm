"use client";

import { Fragment, PointerEvent, useEffect, useMemo, useRef, useState } from "react";

import { MindmapContent, SourcePassage } from "@/lib/api";
import {
  Box,
  BoxKind,
  connect,
  downloadImage,
  layOut,
  LINE_HEIGHT,
  listParents,
  loadFonts,
  middle,
  MindmapLayout,
  PADDING,
  ROOT_ID,
  TOGGLE_GAP,
} from "@/lib/mindmap";
import { useUi } from "@/lib/ui";
import MindmapSources from "@/components/study/MindmapSources";

type MindmapViewProps = {
  mindmap: MindmapContent;
  sources: Record<string, SourcePassage>;
  onAsk: (question: string) => void;
};

/** How far the map is moved and enlarged. */
type View = { x: number; y: number; zoom: number };

const LEFT_MARGIN = 84; // The buttons are there
const MARGIN = 24;
const BOTTOM_MARGIN = 64; // The tip is there
const MIN_ZOOM = 0.4;
const MAX_ZOOM = 1.6;
const ZOOM_STEP = 1.2;
const ALWAYS_VISIBLE = 80; // Pixels of the map that cannot be moved out of sight
const WHEEL_LINE = 16; // Some browsers report the mouse wheel in lines

const STYLES: Record<BoxKind, string> = {
  root: "bg-[#d2d0ff] text-[#2a13c5] font-bold dark:bg-indigo-800 dark:text-indigo-50",
  branch: "bg-[#d3e4fe] text-[#314055] font-semibold dark:bg-sky-900 dark:text-sky-50",
  group: "bg-[#cdeee2] text-[#0b4a3a] font-semibold dark:bg-emerald-900 dark:text-emerald-50",
  idea: "bg-[#eef4f1] text-[#0b4a3a] font-medium dark:bg-slate-700 dark:text-emerald-50",
};

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(value, max));

/** The tree. Users open branches, move the map, and click on a box to read its sources. */
export default function MindmapView({ mindmap, sources, onAsk }: MindmapViewProps) {
  const { t } = useUi();
  const [hasFonts, setHasFonts] = useState(false);
  // At first only the branches are visible, so the user sees the whole before the details.
  const [openIds, setOpenIds] = useState<ReadonlySet<string>>(new Set([ROOT_ID]));
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<View>({ x: LEFT_MARGIN, y: MARGIN, zoom: 1 });
  const [imageFailed, setImageFailed] = useState(false);
  const frameRef = useRef<HTMLDivElement>(null);
  const grabbedRef = useRef<{ x: number; y: number } | null>(null);
  const hasSizeRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    void loadFonts(JSON.stringify(mindmap)).then(() => {
      if (!cancelled) setHasFonts(true);
    });
    return () => {
      cancelled = true;
    };
  }, [mindmap]);

  // eslint-disable-next-line react-hooks/exhaustive-deps -- measure again with the right font
  const map = useMemo(() => layOut(mindmap, openIds), [mindmap, openIds, hasFonts]);
  const mapRef = useRef(map);
  mapRef.current = map;
  const parents = useMemo(() => listParents(mindmap), [mindmap]);
  const allOpen = parents.every((id) => openIds.has(id));
  const selected = map.boxes.find((box) => box.id === selectedId) ?? null;
  const selectedRef = useRef(selected);
  selectedRef.current = selected;

  const keepVisible = (next: View): View => {
    const frame = frameRef.current;
    if (!frame) return next;
    const { width, height } = mapRef.current;
    return {
      zoom: next.zoom,
      x: clamp(next.x, ALWAYS_VISIBLE - width * next.zoom, frame.clientWidth - ALWAYS_VISIBLE),
      y: clamp(next.y, ALWAYS_VISIBLE - height * next.zoom, frame.clientHeight - ALWAYS_VISIBLE),
    };
  };

  const fit = ({ boxes, width, height }: MindmapLayout) => {
    const frame = frameRef.current;
    if (!frame) return;
    const space = { x: frame.clientWidth - LEFT_MARGIN - 2 * MARGIN, y: frame.clientHeight - MARGIN - BOTTOM_MARGIN };
    const zoom = clamp(Math.min(space.x / width, space.y / height), MIN_ZOOM, 1);
    // A map that is too tall starts at the height of its root.
    const center = height * zoom <= space.y ? height / 2 : middle(boxes[0]);
    setView({ x: LEFT_MARGIN, y: MARGIN + space.y / 2 - center * zoom, zoom });
  };

  /** Move the map just enough to show a box. */
  const reveal = (box: Box) => {
    const frame = frameRef.current;
    if (!frame) return;
    const shift = (start: number, size: number, from: number, to: number) =>
      size > to - from || start < from ? from - start : Math.min(0, to - start - size);
    setView((current) => ({
      ...current,
      x: current.x + shift(current.x + box.x * current.zoom, box.width * current.zoom, LEFT_MARGIN, frame.clientWidth - MARGIN),
      y: current.y + shift(current.y + box.y * current.zoom, box.height * current.zoom, MARGIN, frame.clientHeight - MARGIN),
    }));
  };

  /** Zoom while the given point of the frame stays where it is. */
  const zoomBy = (factor: number, point?: { x: number; y: number }) => {
    const frame = frameRef.current;
    if (!frame) return;
    const { x, y } = point ?? { x: frame.clientWidth / 2, y: frame.clientHeight / 2 };
    setView((current) => {
      const zoom = clamp(current.zoom * factor, MIN_ZOOM, MAX_ZOOM);
      const ratio = zoom / current.zoom;
      return keepVisible({ zoom, x: x - (x - current.x) * ratio, y: y - (y - current.y) * ratio });
    });
  };

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return;
    const observer = new ResizeObserver(() => {
      if (frame.clientWidth === 0) return; // The user is in another tab
      // The panel with the sources makes the frame smaller.
      if (hasSizeRef.current) {
        if (selectedRef.current) reveal(selectedRef.current);
      } else {
        hasSizeRef.current = true;
        fit(mapRef.current);
      }
    });
    observer.observe(frame);

    // React would listen in a way that cannot stop the browser from zooming the whole page.
    const handleWheel = (event: WheelEvent) => {
      event.preventDefault();
      const unit = event.deltaMode === 1 ? WHEEL_LINE : 1;
      if (event.ctrlKey || event.metaKey) {
        const corner = frame.getBoundingClientRect();
        const point = { x: event.clientX - corner.left, y: event.clientY - corner.top };
        zoomBy(Math.exp(-event.deltaY * unit * 0.002), point);
      } else {
        const move = event.shiftKey ? { x: event.deltaY, y: 0 } : { x: event.deltaX, y: event.deltaY };
        setView((current) => keepVisible({ ...current, x: current.x - move.x * unit, y: current.y - move.y * unit }));
      }
    };
    frame.addEventListener("wheel", handleWheel, { passive: false });
    return () => {
      observer.disconnect();
      frame.removeEventListener("wheel", handleWheel);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- these functions only use refs and setters
  }, []);

  const toggle = (box: Box) => {
    const next = new Set(openIds);
    if (!next.delete(box.id)) next.add(box.id);
    // The other boxes make room, but the one under the mouse stays where it is.
    const { boxes } = layOut(mindmap, next);
    const moved = boxes.find((item) => item.id === box.id) ?? box;
    const child = boxes.find((item) => item.parent?.id === box.id);
    const right = (frameRef.current?.clientWidth ?? 0) - MARGIN;
    setOpenIds(next);
    setView((current) => {
      // Unless what was just opened would be out of sight on the right.
      const hidden = child ? current.x + (child.x + child.width) * current.zoom - right : 0;
      return { ...current, x: current.x - Math.max(0, hidden), y: current.y + (box.y - moved.y) * current.zoom };
    });
  };

  const toggleAll = () => {
    const next = new Set([ROOT_ID, ...(allOpen ? [] : parents)]);
    setOpenIds(next);
    fit(layOut(mindmap, next));
  };

  const saveImage = () => {
    setImageFailed(false);
    downloadImage(map, mindmap.title).catch((err) => {
      console.error(err);
      setImageFailed(true);
    });
  };

  const handlePointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 || (event.target as HTMLElement).closest("button")) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    grabbedRef.current = { x: event.clientX - view.x, y: event.clientY - view.y };
  };

  const handlePointerMove = (event: PointerEvent<HTMLDivElement>) => {
    const grabbed = grabbedRef.current;
    if (!grabbed) return;
    const moved = { x: event.clientX - grabbed.x, y: event.clientY - grabbed.y };
    setView((current) => keepVisible({ ...current, ...moved }));
  };

  const release = () => {
    grabbedRef.current = null;
  };

  return (
    <div className="flex min-h-0 flex-1">
      <div
        ref={frameRef}
        data-testid="mindmap"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={release}
        onPointerCancel={release}
        // The browser scrolls to a box that gets the focus. `reveal` moves the map instead.
        onScroll={(event) => event.currentTarget.scrollTo(0, 0)}
        className="relative min-w-0 flex-1 cursor-grab touch-none select-none overflow-hidden bg-surface-container-low/40 active:cursor-grabbing dark:bg-slate-950/40"
      >
        <div
          className="absolute left-0 top-0 origin-top-left"
          style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.zoom})` }}
        >
          <svg aria-hidden="true" width={map.width} height={map.height} className="absolute left-0 top-0 overflow-visible">
            {map.boxes.map(
              (box) =>
                box.parent && (
                  <path key={box.id} d={connect(box, box.parent)} fill="none" strokeWidth={1.5} className="stroke-[#a9b9d6] dark:stroke-slate-600" />
                ),
            )}
          </svg>
          {map.boxes.map((box) => (
            <Fragment key={box.id}>
              <button
                type="button"
                onClick={() => setSelectedId(box.id)}
                onFocus={() => reveal(box)}
                aria-pressed={box.id === selectedId}
                aria-label={box.title}
                className={`absolute whitespace-nowrap rounded-[10px] text-left text-[13px] outline-none transition-shadow hover:ring-2 hover:ring-primary/40 focus-visible:ring-2 focus-visible:ring-primary ${STYLES[box.kind]} ${
                  box.id === selectedId ? "ring-2 ring-primary dark:ring-indigo-300" : ""
                }`}
                style={{
                  left: box.x,
                  top: box.y,
                  width: box.width,
                  height: box.height,
                  padding: `${PADDING.y}px ${PADDING.x}px`,
                  lineHeight: `${LINE_HEIGHT}px`,
                }}
              >
                {box.lines.map((line, index) => (
                  <span key={index} className="block">
                    {line}
                  </span>
                ))}
              </button>
              {box.childCount > 0 && box.id !== ROOT_ID && (
                <button
                  type="button"
                  onClick={() => toggle(box)}
                  aria-expanded={box.isOpen}
                  aria-label={`${t(box.isOpen ? "mindmapClose" : "mindmapOpen")}: ${box.title}`}
                  className="absolute flex h-[26px] min-w-[26px] items-center justify-center rounded-full border border-outline-variant/60 bg-white px-1.5 text-xs font-bold text-on-surface-variant outline-none transition-colors hover:border-primary hover:text-primary focus-visible:ring-2 focus-visible:ring-primary dark:border-slate-500 dark:bg-slate-800 dark:text-slate-200"
                  style={{ left: box.x + box.width + TOGGLE_GAP, top: middle(box) - 13 }}
                >
                  {box.isOpen ? "−" : `+${box.childCount}`}
                </button>
              )}
            </Fragment>
          ))}
        </div>

        <div className="absolute left-4 top-4 flex flex-col gap-2.5">
          <Tools>
            <Tool
              icon={allOpen ? "unfold_less" : "unfold_more"}
              label={t(allOpen ? "mindmapCloseAll" : "mindmapOpenAll")}
              onClick={toggleAll}
            />
          </Tools>
          <Tools>
            <Tool icon="add" label={t("mindmapZoomIn")} onClick={() => zoomBy(ZOOM_STEP)} />
            <Tool icon="remove" label={t("mindmapZoomOut")} onClick={() => zoomBy(1 / ZOOM_STEP)} />
            <Tool icon="fit_screen" label={t("mindmapFit")} onClick={() => fit(map)} />
          </Tools>
          <Tools>
            <Tool icon="download" label={t("mindmapDownload")} onClick={saveImage} />
          </Tools>
        </div>
        <p
          role={imageFailed ? "alert" : undefined}
          className={`pointer-events-none absolute bottom-4 left-[76px] rounded-[10px] border border-outline-variant/30 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900 ${
            imageFailed ? "text-error" : "text-on-surface-variant"
          }`}
        >
          {t(imageFailed ? "mindmapDownloadFailed" : "mindmapTip")}
        </p>
      </div>

      {selected && (
        <MindmapSources
          key={selected.id}
          box={selected}
          sources={sources}
          onAsk={() => onAsk(t("mindmapQuestion").replace("{idea}", () => selected.title))}
          onClose={() => setSelectedId(null)}
        />
      )}
    </div>
  );
}

function Tools({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-col overflow-hidden rounded-full border border-outline-variant/40 bg-white shadow-sm dark:border-slate-700 dark:bg-slate-800">
      {children}
    </div>
  );
}

function Tool({ icon, label, onClick }: { icon: string; label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="flex h-11 w-11 items-center justify-center text-on-surface outline-none transition-colors hover:bg-surface-container-low hover:text-primary focus-visible:bg-surface-container-high dark:hover:bg-slate-700"
    >
      <span className="material-symbols-outlined text-[20px]">{icon}</span>
    </button>
  );
}
