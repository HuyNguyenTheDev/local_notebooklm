import type { UsageRun } from "@/lib/api";
import type { Language } from "@/lib/ui";

const LOCALES: Record<Language, string> = { en: "en-US", vi: "vi-VN" };

export function formatNumber(value: number, language: Language): string {
  return value.toLocaleString(LOCALES[language]);
}

export function formatCompact(value: number, language: Language): string {
  return value.toLocaleString(LOCALES[language], { notation: "compact", maximumFractionDigits: 1 });
}

/** One question costs far less than a cent, so small amounts keep two digits after the zeros. */
export function formatCost(value: number): string {
  if (value === 0) return "$0";
  if (value < 0.0001) return "<$0.0001";
  const digits = value >= 1 ? { maximumFractionDigits: 2 } : { maximumSignificantDigits: 2 };
  return `$${value.toLocaleString("en-US", digits)}`;
}

export function formatSeconds(milliseconds: number, language: Language): string {
  const seconds = milliseconds / 1000;
  return `${seconds.toLocaleString(LOCALES[language], { maximumFractionDigits: 2 })}s`;
}

/** `day` is a calendar date such as 2026-12-31, without a time zone. */
export function formatDay(day: string, language: Language): string {
  const [year, month, date] = day.split("-").map(Number);
  return new Date(year, month - 1, date).toLocaleDateString(LOCALES[language], {
    day: "2-digit",
    month: "2-digit",
  });
}

export function formatTime(iso: string, language: Language): string {
  return new Date(iso).toLocaleString(LOCALES[language], { dateStyle: "short", timeStyle: "short" });
}

export function downloadCsv(runs: UsageRun[], filename: string): void {
  const columns = [
    "created_at", "feature", "title", "model", "status",
    "input_tokens", "output_tokens", "cost_usd", "latency_ms",
  ] as const;
  const lines = runs.map((run) => columns.map((column) => csvCell(run[column])).join(","));
  // The first character tells Excel that the file is UTF-8.
  const content = `\uFEFF${[columns.join(","), ...lines].join("\r\n")}`;
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function csvCell(value: string | number | null): string {
  let text = String(value ?? "");
  // Excel would run a title such as "=1+1" as a formula.
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replaceAll('"', '""')}"`;
}
