"use client";

import { ReactNode, useState } from "react";

import { DocumentPreview } from "@/lib/api";
import { FILE_BADGE_COLORS, FILE_ICONS } from "@/lib/documents";
import { Language, useUi } from "@/lib/ui";

type CreateStudyProps = {
  /** Documents that are ready. */
  documents: DocumentPreview[];
  isCreating: boolean;
  /** No document IDs means every document. */
  onCreate: (documentIds: string[] | null, language: Language) => void;
  onAddSource: () => void;
};

// Each language is written in itself, so that its readers recognise it.
const LANGUAGES: { value: Language; label: string }[] = [
  { value: "vi", label: "Tiếng Việt" },
  { value: "en", label: "English" },
];

const FOCUS = "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary/60";

export default function CreateStudy({ documents, isCreating, onCreate, onAddSource }: CreateStudyProps) {
  const { language: uiLanguage, t } = useUi();
  // Null until the user leaves something out, so that a new document is included as well.
  const [chosenIds, setChosenIds] = useState<ReadonlySet<string> | null>(null);
  const [chosenLanguage, setChosenLanguage] = useState<Language | null>(null);
  const language = chosenLanguage ?? uiLanguage;
  const chosen = documents.filter((document) => chosenIds === null || chosenIds.has(document.id));

  return (
    <div className="flex flex-1 flex-col items-center overflow-y-auto p-6">
      <div className="my-auto w-full max-w-2xl shrink-0 overflow-hidden rounded-2xl border border-outline-variant/30 shadow-sm dark:border-slate-700">
        <header className="flex items-center gap-6 bg-primary-container/50 px-6 py-5 dark:bg-indigo-950/50">
          <div className="min-w-0 flex-1">
            <h1 className="font-headline text-xl font-extrabold text-on-surface">{t("mindmapCreateTitle")}</h1>
            <p className="mt-1.5 text-sm leading-relaxed text-on-surface-variant">{t("mindmapCreateHint")}</p>
          </div>
          <Preview />
        </header>

        <div className="flex flex-col gap-5 p-6">
          {documents.length > 0 ? (
            <DocumentPicker documents={documents} chosen={chosen} onChange={setChosenIds} />
          ) : (
            <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-outline-variant/60 px-4 py-6 text-center dark:border-slate-600">
              <p className="text-sm text-on-surface-variant">{t("studyNoDocuments")}</p>
              <button
                type="button"
                onClick={onAddSource}
                className="flex min-h-10 items-center gap-2 rounded-xl px-4 text-sm font-bold text-primary transition-colors hover:bg-primary/10 dark:text-indigo-300"
              >
                <span className="material-symbols-outlined text-[18px]">note_add</span>
                {t("addSource")}
              </button>
            </div>
          )}

          <div role="radiogroup" aria-labelledby="study-language">
            <SectionTitle id="study-language" icon="translate">
              {t("mindmapLanguage")}
            </SectionTitle>
            <div className="grid grid-cols-2 gap-1 rounded-xl bg-surface-container-low p-1 dark:bg-slate-800">
              {LANGUAGES.map(({ value, label }) => (
                <label
                  key={value}
                  className={`relative flex min-h-10 cursor-pointer items-center justify-center rounded-lg text-sm transition-colors ${FOCUS} ${
                    language === value
                      ? "bg-white font-bold text-primary shadow-sm dark:bg-slate-600 dark:text-white"
                      : "font-medium text-on-surface-variant hover:text-on-surface"
                  }`}
                >
                  <input
                    type="radio"
                    name="study-language"
                    checked={language === value}
                    onChange={() => setChosenLanguage(value)}
                    className="sr-only"
                  />
                  {label}
                </label>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onCreate(chosenIds && chosen.map((document) => document.id), language)}
            disabled={chosen.length === 0 || isCreating}
            className="flex min-h-12 items-center justify-center gap-2 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary shadow-md shadow-primary/20 transition-colors hover:bg-primary-dim disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span className="material-symbols-outlined text-[18px]">account_tree</span>
            {t("mindmapCreate")}
          </button>
        </div>
      </div>
    </div>
  );
}

function SectionTitle({ id, icon, children }: { id: string; icon: string; children: ReactNode }) {
  return (
    <h2 id={id} className="mb-2.5 flex items-center gap-2 text-sm font-bold text-on-surface">
      <span aria-hidden="true" className="material-symbols-outlined text-[18px] text-primary dark:text-indigo-300">
        {icon}
      </span>
      {children}
    </h2>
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

  const toggle = (id: string) => {
    const ids = new Set(chosen.map((document) => document.id));
    if (!ids.delete(id)) ids.add(id);
    onChange(ids.size === documents.length ? null : ids);
  };

  return (
    <div role="group" aria-labelledby="study-documents" className="relative">
      <SectionTitle id="study-documents" icon="library_books">
        {t("studyDocuments")}
        <span className="rounded-full bg-primary-container px-2 py-0.5 text-xs font-bold text-on-primary-container dark:bg-indigo-900 dark:text-indigo-100">
          {chosen.length}/{documents.length}
        </span>
      </SectionTitle>
      <button
        type="button"
        onClick={() => onChange(allChosen ? new Set() : null)}
        className="absolute -top-1.5 right-0 min-h-8 rounded-lg px-2 text-xs font-bold text-primary transition-colors hover:bg-primary/10 dark:text-indigo-300"
      >
        {t(allChosen ? "deselectAll" : "selectAll")}
      </button>
      {/* The padding keeps the focus ring of the cards inside the scrolling area. */}
      <div className="-m-0.5 grid max-h-[10.5rem] gap-2 overflow-y-auto p-0.5 sm:grid-cols-2">
        {documents.map((document) => {
          const type = document.file_type.toLowerCase();
          const isChosen = chosen.includes(document);
          return (
            <label
              key={document.id}
              title={document.filename}
              className={`relative flex min-h-[3.75rem] min-w-0 cursor-pointer items-center gap-3 rounded-xl border px-3 transition-colors ${FOCUS} ${
                isChosen
                  ? "border-primary/60 bg-primary/5 dark:border-indigo-400/60 dark:bg-indigo-500/10"
                  : "border-outline-variant/40 hover:bg-surface-container-low dark:border-slate-700 dark:hover:bg-slate-800"
              }`}
            >
              <input
                type="checkbox"
                checked={isChosen}
                onChange={() => toggle(document.id)}
                aria-label={document.filename}
                className="sr-only"
              />
              <span
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${FILE_BADGE_COLORS[type] ?? "bg-surface-container text-on-surface-variant"}`}
              >
                <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
                  {FILE_ICONS[type] ?? "description"}
                </span>
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-on-surface">{document.filename}</span>
                <span className="block text-xs uppercase text-on-surface-variant">{type}</span>
              </span>
              <span
                aria-hidden="true"
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border ${
                  isChosen ? "border-primary bg-primary text-on-primary" : "border-outline"
                }`}
              >
                {isChosen && <span className="material-symbols-outlined text-[14px]">check</span>}
              </span>
            </label>
          );
        })}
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
    <svg aria-hidden="true" viewBox="30 10 340 110" className="hidden w-52 shrink-0 sm:block">
      {[30, 65, 100].map((y) => (
        <g key={y} className="stroke-outline" fill="none" strokeWidth={1.5}>
          <path d={`M110 65C140 65 140 ${y} 170 ${y}`} />
          <path d={`M250 ${y}C275 ${y} 275 ${y - 8} 300 ${y - 8}M250 ${y}C275 ${y} 275 ${y + 8} 300 ${y + 8}`} />
        </g>
      ))}
      {box(40, 57, 70, 16, "fill-primary dark:fill-indigo-400")}
      {[30, 65, 100].flatMap((y) => [
        box(170, y - 8, 80, 16, "fill-sky-400 dark:fill-sky-600"),
        box(300, y - 14, 60, 12, "fill-emerald-400 dark:fill-emerald-600"),
        box(300, y + 2, 60, 12, "fill-emerald-400 dark:fill-emerald-600"),
      ])}
    </svg>
  );
}
