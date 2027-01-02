"use client";

import { useState } from "react";

import { SourcePassage } from "@/lib/api";
import { formatLocation } from "@/lib/documents";
import { useUi } from "@/lib/ui";

const MAX_CHARS = 260; // About three lines. Passages are much longer than the sentence that matters.

/** The passages that prove an answer. Empty if their document was deleted. */
export default function QuizSources({ sources }: { sources: SourcePassage[] }) {
  return sources.map((source, index) => <Passage key={index} source={source} />);
}

function Passage({ source }: { source: SourcePassage }) {
  const { t } = useUi();
  const [isOpen, setIsOpen] = useState(false);
  const isLong = source.content.length > MAX_CHARS;

  return (
    <figure className="mt-3 rounded-lg bg-on-surface/5 px-3.5 py-2.5">
      <figcaption className="break-words text-xs font-semibold text-primary">
        {source.filename} · {formatLocation(source, t)}
      </figcaption>
      <blockquote
        className={`mt-1 break-words text-[13px] leading-relaxed text-on-surface-variant ${
          isLong && !isOpen ? "line-clamp-3" : "whitespace-pre-wrap"
        }`}
      >
        {source.content}
      </blockquote>
      {isLong && (
        <button
          type="button"
          aria-expanded={isOpen}
          onClick={() => setIsOpen(!isOpen)}
          className="mt-1 min-h-8 rounded text-xs font-semibold text-primary hover:underline"
        >
          {t(isOpen ? "showLess" : "showMore")}
        </button>
      )}
    </figure>
  );
}
