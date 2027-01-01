"use client";

import { useUi } from "@/lib/ui";

type CreateStudyProps = {
  hasDocuments: boolean;
  isCreating: boolean;
  onCreate: () => void;
  onAddSource: () => void;
};

export default function CreateStudy({ hasDocuments, isCreating, onCreate, onAddSource }: CreateStudyProps) {
  const { t } = useUi();

  return (
    <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto p-8">
      <div className="flex w-full max-w-md flex-col gap-5">
        <Preview />
        <div>
          <h1 className="font-headline text-xl font-extrabold text-on-surface">{t("mindmapCreateTitle")}</h1>
          <p className="mt-1 text-sm leading-relaxed text-on-surface-variant">{t("mindmapCreateHint")}</p>
        </div>
        <button
          type="button"
          onClick={onCreate}
          disabled={!hasDocuments || isCreating}
          className="flex min-h-12 items-center justify-center gap-2 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary shadow-md shadow-primary/20 transition-colors hover:bg-primary-dim disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span className="material-symbols-outlined text-[18px]">account_tree</span>
          {t("mindmapCreate")}
        </button>
        {!hasDocuments && (
          <p className="text-center text-sm text-on-surface-variant">
            {t("studyNoDocuments")}{" "}
            <button type="button" onClick={onAddSource} className="font-semibold text-primary hover:underline dark:text-indigo-300">
              {t("addSource")}
            </button>
          </p>
        )}
      </div>
    </div>
  );
}

/** A small drawing of what the user will get. */
function Preview() {
  const box = (x: number, y: number, width: number, height: number, style: string) => (
    <rect key={`${x} ${y}`} x={x} y={y} width={width} height={height} rx={height / 3} className={style} />
  );
  return (
    <svg aria-hidden="true" viewBox="0 0 400 130" className="w-full rounded-2xl bg-surface-container-low dark:bg-slate-800">
      {[30, 65, 100].map((y) => (
        <g key={y} className="stroke-outline-variant" fill="none" strokeWidth={1.5}>
          <path d={`M110 65C140 65 140 ${y} 170 ${y}`} />
          <path d={`M250 ${y}C275 ${y} 275 ${y - 8} 300 ${y - 8}M250 ${y}C275 ${y} 275 ${y + 8} 300 ${y + 8}`} />
        </g>
      ))}
      {box(40, 57, 70, 16, "fill-[#b9b4ff] dark:fill-indigo-500")}
      {[30, 65, 100].flatMap((y) => [
        box(170, y - 8, 80, 16, "fill-[#b9d2f7] dark:fill-sky-700"),
        box(300, y - 14, 60, 12, "fill-[#b5e3d3] dark:fill-emerald-700"),
        box(300, y + 2, 60, 12, "fill-[#b5e3d3] dark:fill-emerald-700"),
      ])}
    </svg>
  );
}
