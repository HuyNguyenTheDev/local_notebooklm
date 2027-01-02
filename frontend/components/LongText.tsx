"use client";

import { useState } from "react";

import { useUi } from "@/lib/ui";

const MAX_CHARS = 1200;
const MAX_LINES = 14;

/** A message of the user. A long one is folded, so the answer stays within reach. */
export default function LongText({ text }: { text: string }) {
  const { t } = useUi();
  const [isOpen, setIsOpen] = useState(false);
  const isLong = text.length > MAX_CHARS || text.split("\n").length > MAX_LINES;
  const isFolded = isLong && !isOpen;

  return (
    <>
      <p
        className={`whitespace-pre-wrap break-words ${
          isFolded ? "max-h-56 overflow-hidden [mask-image:linear-gradient(black_70%,transparent)]" : ""
        }`}
      >
        {text}
      </p>
      {isLong && (
        <button
          type="button"
          aria-expanded={isOpen}
          onClick={() => setIsOpen(!isOpen)}
          className="mt-2 rounded text-xs font-semibold underline underline-offset-2 outline-none focus-visible:ring-2 focus-visible:ring-on-primary"
        >
          {t(isOpen ? "showLess" : "showMore")}
        </button>
      )}
    </>
  );
}
