"use client";

import { useEffect, useState } from "react";

import { useUi } from "@/lib/ui";

/** Copies a text, and shows for a moment whether that worked. */
export default function CopyButton({ text }: { text: string }) {
  const { t } = useUi();
  const [result, setResult] = useState<"copied" | "copyFailed" | null>(null);

  useEffect(() => {
    if (!result) return;
    const timerId = window.setTimeout(() => setResult(null), 2000);
    return () => window.clearTimeout(timerId);
  }, [result]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setResult("copied");
    } catch {
      // The browser refused, or the page was not opened over HTTPS or localhost.
      setResult("copyFailed");
    }
  };

  return (
    <button
      type="button"
      aria-label={t("copyAnswer")}
      onClick={() => void copy()}
      className="group relative flex h-8 w-8 items-center justify-center rounded-lg text-on-surface-variant outline-none transition-colors hover:bg-surface-container hover:text-on-surface focus-visible:ring-2 focus-visible:ring-primary"
    >
      <span aria-hidden="true" className="material-symbols-outlined text-[18px]">
        {result === "copied" ? "check" : result === "copyFailed" ? "error" : "content_copy"}
      </span>
      {/* Only the icon is always there. The words appear beside it when they are needed. */}
      <span
        aria-live="polite"
        className={`pointer-events-none absolute left-full ml-1 whitespace-nowrap text-xs font-medium transition-opacity ${
          result ? "opacity-100" : "opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100"
        }`}
      >
        {t(result ?? "copy")}
      </span>
    </button>
  );
}
