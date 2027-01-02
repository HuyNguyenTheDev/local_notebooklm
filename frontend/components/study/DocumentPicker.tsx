"use client";

import { ReactNode, useId } from "react";

import { DocumentPreview } from "@/lib/api";
import { FILE_BADGE_COLORS, FILE_ICONS } from "@/lib/documents";
import { useUi } from "@/lib/ui";

/** Shows the focus of a hidden input on its label. */
export const FOCUS = "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary/60";

export function SectionTitle({ id, icon, children }: { id: string; icon: string; children: ReactNode }) {
  return (
    <h2 id={id} className="mb-2.5 flex items-center gap-2 text-sm font-bold text-on-surface">
      <span aria-hidden="true" className="material-symbols-outlined text-[18px] text-primary">
        {icon}
      </span>
      {children}
    </h2>
  );
}

type DocumentPickerProps = {
  documents: DocumentPreview[];
  chosen: DocumentPreview[];
  /** Null means every document, also those that are added later. */
  onChange: (ids: ReadonlySet<string> | null) => void;
};

export default function DocumentPicker({ documents, chosen, onChange }: DocumentPickerProps) {
  const { t } = useUi();
  const titleId = useId();
  const allChosen = chosen.length === documents.length;

  const toggle = (id: string) => {
    const ids = new Set(chosen.map((document) => document.id));
    if (!ids.delete(id)) ids.add(id);
    onChange(ids.size === documents.length ? null : ids);
  };

  return (
    <div role="group" aria-labelledby={titleId} className="relative">
      <SectionTitle id={titleId} icon="library_books">
        {t("studyDocuments")}
        <span className="rounded-full bg-primary-container px-2 py-0.5 text-xs font-bold text-on-primary-container">
          {chosen.length}/{documents.length}
        </span>
      </SectionTitle>
      <button
        type="button"
        onClick={() => onChange(allChosen ? new Set() : null)}
        className="absolute -top-1.5 right-0 min-h-8 rounded-lg px-2 text-xs font-bold text-primary transition-colors hover:bg-primary/10"
      >
        {t(allChosen ? "deselectAll" : "selectAll")}
      </button>
      {/* The padding keeps the focus ring of the cards inside the scrolling area. */}
      <div className="-m-0.5 grid max-h-[10.5rem] grid-cols-[repeat(auto-fill,minmax(min(100%,13rem),1fr))] gap-2 overflow-y-auto p-0.5">
        {documents.map((document) => {
          const type = document.file_type.toLowerCase();
          const isChosen = chosen.includes(document);
          return (
            <label
              key={document.id}
              title={document.filename}
              className={`relative flex min-h-[3.75rem] min-w-0 cursor-pointer items-center gap-3 rounded-xl border px-3 transition-colors ${FOCUS} ${
                isChosen ? "border-primary/60 bg-primary/5" : "border-outline-variant hover:bg-surface-container-low"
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
