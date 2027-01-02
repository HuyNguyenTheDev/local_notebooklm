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
      onClick={() => void copy()}
      title={t("copyAnswer")}
      className="flex h-8 items-center gap-1.5 rounded-lg px-2 text-xs font-medium text-on-surface-variant outline-none transition-colors hover:bg-surface-container hover:text-on-surface focus-visible:ring-2 focus-visible:ring-primary"
    >
      <span aria-hidden="true" className="material-symbols-outlined text-[16px]">
        {result === "copied" ? "check" : result === "copyFailed" ? "error" : "content_copy"}
      </span>
      <span aria-live="polite">{t(result ?? "copy")}</span>
    </button>
  );
}
