"use client";

import { useState } from "react";

import { DocumentPreview } from "@/lib/api";
import { useUi } from "@/lib/ui";

type CreateStudyProps = {
  /** Documents that are ready. */
  documents: DocumentPreview[];
  isCreating: boolean;
  /** Null means every document. */
  onCreate: (documentIds: string[] | null) => void;
  onAddSource: () => void;
};

export default function CreateStudy({ documents, isCreating, onCreate, onAddSource }: CreateStudyProps) {
  const { t } = useUi();
  // Null until the user leaves something out, so that a new document is included as well.
  const [chosenIds, setChosenIds] = useState<ReadonlySet<string> | null>(null);
  const chosen = documents.filter((document) => chosenIds === null || chosenIds.has(document.id));

  return (
    <div className="flex flex-1 flex-col items-center overflow-y-auto p-8">
      <div className="my-auto flex w-full max-w-md flex-col gap-5">
        <Preview />
        <div>
          <h1 className="font-headline text-xl font-extrabold text-on-surface">{t("mindmapCreateTitle")}</h1>
          <p className="mt-1 text-sm leading-relaxed text-on-surface-variant">{t("mindmapCreateHint")}</p>
        </div>
        {documents.length > 0 && <DocumentPicker documents={documents} chosen={chosen} onChange={setChosenIds} />}
        <button
          type="button"
          onClick={() => onCreate(chosenIds && chosen.map((document) => document.id))}
          disabled={chosen.length === 0 || isCreating}
          className="flex min-h-12 items-center justify-center gap-2 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary shadow-md shadow-primary/20 transition-colors hover:bg-primary-dim disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span className="material-symbols-outlined text-[18px]">account_tree</span>
          {t("mindmapCreate")}
        </button>
        {documents.length === 0 && (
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

type DocumentPickerProps = {
  documents: DocumentPreview[];
  chosen: DocumentPreview[];
  onChange: (ids: ReadonlySet<string> | null) => void;
};

function DocumentPicker({ documents, chosen, onChange }: DocumentPickerProps) {
  const { t } = useUi();
  const allChosen = chosen.length === documents.length;
  const row = "flex min-h-10 cursor-pointer items-center gap-3 px-4 text-sm text-on-surface";
  const checkbox = "h-4 w-4 shrink-0 cursor-pointer accent-primary";

  const toggle = (id: string) => {
    const ids = new Set(chosen.map((document) => document.id));
    if (!ids.delete(id)) ids.add(id);
    onChange(ids.size === documents.length ? null : ids);
  };

  return (
    <fieldset className="min-w-0 overflow-hidden rounded-xl border border-outline-variant/30">
      <legend className="sr-only">{t("studyDocuments")}</legend>
      <label className={`${row} border-b border-outline-variant/20 bg-surface-container-low font-semibold dark:bg-slate-800`}>
        <input
          type="checkbox"
          checked={allChosen}
          // Some but not all: the browser shows a dash. This state cannot be set in HTML.
          ref={(input) => {
            if (input) input.indeterminate = chosen.length > 0 && !allChosen;
          }}
          onChange={() => onChange(allChosen ? new Set() : null)}
          className={checkbox}
        />
        <span className="flex-1">{t("studyAllDocuments")}</span>
        <span className="text-xs font-medium text-on-surface-variant">
          {chosen.length}/{documents.length}
        </span>
      </label>
      <div className="max-h-44 overflow-y-auto py-1">
        {documents.map((document) => (
          <label
            key={document.id}
            title={document.filename}
            className={`${row} hover:bg-surface-container-low dark:hover:bg-slate-800`}
          >
            <input
              type="checkbox"
              checked={chosen.includes(document)}
              onChange={() => toggle(document.id)}
              className={checkbox}
            />
            <span className="min-w-0 truncate">{document.filename}</span>
          </label>
        ))}
      </div>
    </fieldset>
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
