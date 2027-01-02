"use client";

import { useEffect, useState } from "react";

import { Skeleton, SkeletonGroup } from "@/components/Skeleton";
import UsageChart from "@/components/UsageChart";
import { getUsage, getUsageRuns } from "@/lib/api";
import type { UsageReport, UsageRun } from "@/lib/api";
import { useUi } from "@/lib/ui";
import {
  downloadCsv,
  formatCompact,
  formatCost,
  formatNumber,
  formatSeconds,
  formatTime,
} from "@/lib/usage";

const PERIODS = [7, 30, 90];
const FEW_RUNS = 10;
const ALL_RUNS = 1000; // The most the server returns at once

const FEATURES: Record<string, { label: string; color: string }> = {
  chat: { label: "usageChat", color: "bg-primary" },
  search: { label: "usageSearch", color: "bg-tertiary-fixed-dim" },
  ingest: { label: "usageIngest", color: "bg-secondary" },
  study: { label: "usageStudy", color: "bg-tertiary" },
};

const CARD = "rounded-xl bg-surface-container-lowest p-6";

export default function UsagePage() {
  const { t, language } = useUi();
  const [days, setDays] = useState(30);
  const [showAll, setShowAll] = useState(false);
  const [report, setReport] = useState<UsageReport | null>(null);
  const [runs, setRuns] = useState<UsageRun[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getUsage(days), getUsageRuns(days, showAll ? ALL_RUNS : FEW_RUNS)]).then(
      ([newReport, newRuns]) => {
        if (cancelled) return;
        setReport(newReport);
        setRuns(newRuns);
        setFailed(false);
      },
      () => {
        if (!cancelled) setFailed(true);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [days, showAll]);

  const exportReport = async () => {
    try {
      downloadCsv(await getUsageRuns(days, ALL_RUNS), `token-usage-${days}-days.csv`);
    } catch {
      setFailed(true);
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-6 py-8 md:px-10">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div className="max-w-2xl">
          <h1 className="font-headline text-3xl font-extrabold tracking-tight text-on-surface">{t("usageTitle")}</h1>
          <p className="mt-1.5 text-sm leading-relaxed text-on-surface-variant">{t("usageSubtitle")}</p>
        </div>
        <div className="flex shrink-0 items-center gap-3">
          <select
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            aria-label={t("usagePeriod")}
            className="cursor-pointer rounded-xl border border-outline bg-surface-container-lowest px-4 py-2.5 text-sm font-medium text-on-surface outline-none focus:ring-2 focus:ring-primary/20"
          >
            {PERIODS.map((period) => (
              <option key={period} value={period}>
                {period} {t("usageLastDays")}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => void exportReport()}
            className="flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-on-primary transition-colors hover:bg-primary-dim"
          >
            <span className="material-symbols-outlined text-[18px]">download</span>
            {t("usageExport")}
          </button>
        </div>
      </div>

      {failed && <p role="alert" className="rounded-xl bg-error/10 px-4 py-3 text-sm text-error">{t("serverUnavailable")}</p>}

      {!report && !failed && (
        <SkeletonGroup className="grid grid-cols-1 gap-6 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((index) => (
            <div key={index} className={`${CARD} space-y-4`}>
              <Skeleton className="h-3 w-2/5" />
              <Skeleton className="h-7 w-3/5" />
              <Skeleton className="h-3 w-4/5" />
            </div>
          ))}
        </SkeletonGroup>
      )}

      {report && (
        <>
          {report.budget && <Budget budget={report.budget} />}
          <Summary report={report} />
          <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className={`${CARD} lg:col-span-2`}>
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <h2 className="font-headline text-lg font-bold text-on-surface">{t("usageOverTime")}</h2>
                  <p className="mt-0.5 text-xs text-on-surface-variant">{t("usageOverTimeHint")}</p>
                </div>
                <div className="flex items-center gap-4 text-xs font-medium text-on-surface-variant">
                  <Legend color="bg-primary" label={t("usageInput")} />
                  <Legend color="bg-inverse-primary" label={t("usageOutput")} />
                </div>
              </div>
              <UsageChart daily={report.daily} />
            </div>
            <ByModel report={report} />
          </section>
          <section className={CARD}>
            <div className="mb-5 flex items-center justify-between gap-3">
              <div>
                <h2 className="font-headline text-lg font-bold text-on-surface">{t("usageRecent")}</h2>
                <p className="mt-0.5 text-xs text-on-surface-variant">{t("usageRecentHint")}</p>
              </div>
              {report.totals.runs > FEW_RUNS && (
                <button
                  type="button"
                  onClick={() => setShowAll(!showAll)}
                  className="shrink-0 text-xs font-semibold text-primary hover:underline"
                >
                  {t(showAll ? "usageShowLess" : "usageShowAll")}
                </button>
              )}
            </div>
            {runs.length > 0 ? (
              <RunTable runs={runs} />
            ) : (
              <p className="py-8 text-center text-sm text-on-surface-variant">{t("usageEmpty")}</p>
            )}
          </section>
        </>
      )}
    </div>
  );
}

function Budget({ budget }: { budget: NonNullable<UsageReport["budget"]> }) {
  const { t } = useUi();
  const share = Math.min(budget.spent_usd / budget.limit_usd, 1) * 100;
  const isUsedUp = share === 100;
  return (
    <section className={CARD}>
      <div className="flex items-center justify-between gap-3 text-sm">
        <h2 className="font-semibold text-on-surface">{t("usageBudget")}</h2>
        <span className="font-bold text-on-surface">
          {formatCost(budget.spent_usd)} / {formatCost(budget.limit_usd)}
        </span>
      </div>
      <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-surface-container-low">
        <div className={`h-full rounded-full ${isUsedUp ? "bg-error" : "bg-primary"}`} style={{ width: `${share}%` }} />
      </div>
      {isUsedUp && <p className="mt-2 text-xs text-error">{t("usageBudgetUsedUp")}</p>}
    </section>
  );
}

function Summary({ report: { totals, previous } }: { report: UsageReport }) {
  const { t, language } = useUi();
  const tokens = totals.input_tokens + totals.output_tokens;
  const tokensBefore = previous.input_tokens + previous.output_tokens;
  const change = tokensBefore > 0 ? ((tokens - tokensBefore) / tokensBefore) * 100 : null;
  const successRate = totals.runs > 0 ? (1 - totals.failed_runs / totals.runs) * 100 : null;
  const latencyChange =
    totals.chat_latency_ms !== null && previous.chat_latency_ms !== null
      ? totals.chat_latency_ms - previous.chat_latency_ms
      : null;
  return (
    <section className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
      <Kpi
        label={t("usageTotalTokens")}
        value={formatNumber(tokens, language)}
        badge={change !== null ? `${change >= 0 ? "+" : ""}${formatCompact(change, language)}%` : undefined}
        note={`${formatCompact(totals.input_tokens, language)} ${t("usageInput")} • ${formatCompact(totals.output_tokens, language)} ${t("usageOutput")}`}
      />
      <Kpi
        label={t("usageCost")}
        value={formatCost(totals.cost_usd)}
        note={totals.runs > 0 ? `${formatCost(totals.cost_usd / totals.runs)} ${t("usagePerRun")}` : t("usageCostHint")}
      />
      <Kpi
        label={t("usageRuns")}
        value={formatNumber(totals.runs, language)}
        badge={successRate !== null ? `${formatCompact(successRate, language)}% ${t("usageSuccess")}` : undefined}
        note={`${t("usageAcross")} ${totals.workspaces} workspace`}
      />
      <Kpi
        label={t("usageLatency")}
        value={totals.chat_latency_ms !== null ? formatSeconds(totals.chat_latency_ms, language) : "–"}
        note={
          latencyChange !== null
            ? `${formatSeconds(Math.abs(latencyChange), language)} ${t(latencyChange <= 0 ? "usageFaster" : "usageSlower")}`
            : t("usageLatencyHint")
        }
      />
    </section>
  );
}

function ByModel({ report: { by_model, chat_model } }: { report: UsageReport }) {
  const { t, language } = useUi();
  const total = by_model.reduce((sum, item) => sum + item.tokens, 0);
  return (
    <div className={`${CARD} flex flex-col justify-between`}>
      <div>
        <h2 className="font-headline text-lg font-bold text-on-surface">{t("usageByModel")}</h2>
        <p className="mt-0.5 text-xs text-on-surface-variant">{t("usageByModelHint")}</p>
        <div className="mt-6 space-y-6">
          {by_model.length === 0 && <p className="text-sm text-on-surface-variant">{t("usageEmpty")}</p>}
          {by_model.map((item) => {
            const share = (item.tokens / total) * 100;
            return (
              <div key={`${item.feature} ${item.model}`}>
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="font-medium text-on-surface">{t(FEATURES[item.feature].label)}</span>
                  <span className="font-bold text-on-surface">{share < 1 ? "<1" : Math.min(Math.round(share), item.tokens === total ? 100 : 99)}%</span>
                </div>
                <p className="mb-2 truncate text-xs text-on-surface-variant" title={item.model}>{item.model}</p>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-surface-container-low">
                  <div className={`h-full rounded-full ${FEATURES[item.feature].color}`} style={{ width: `${share}%` }} />
                </div>
                <p className="mt-1.5 text-xs text-on-surface-variant">
                  {formatNumber(item.tokens, language)} tokens • {formatCost(item.cost_usd)}
                </p>
              </div>
            );
          })}
        </div>
      </div>
      <div className="mt-6 rounded-xl bg-surface-container-low p-4">
        <p className="text-xs font-semibold text-on-surface">{t("usageCurrentModel")}</p>
        <p className="mt-0.5 break-all text-xs text-on-surface-variant">{chat_model}</p>
      </div>
    </div>
  );
}

function RunTable({ runs: items }: { runs: UsageRun[] }) {
  const { t, language } = useUi();
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className="bg-surface-container-low text-xs font-semibold text-on-surface-variant">
            <th className="rounded-l-lg px-4 py-3">{t("usageTask")}</th>
            <th className="px-4 py-3">Model</th>
            <th className="px-4 py-3">{t("usageInputOutput")}</th>
            <th className="px-4 py-3">{t("usageCost")}</th>
            <th className="px-4 py-3">{t("usageDuration")}</th>
            <th className="px-4 py-3">{t("usageStatus")}</th>
            <th className="rounded-r-lg px-4 py-3 text-right">{t("usageTime")}</th>
          </tr>
        </thead>
        <tbody className="text-sm text-on-surface-variant">
          {items.map((run) => (
            <tr key={run.id} className="transition-colors hover:bg-surface-container-low/60">
              <td className="max-w-xs px-4 py-4">
                <p className="truncate font-medium text-on-surface" title={run.title ?? undefined}>
                  {run.title ?? <i className="text-on-surface-variant">{t("usageDeleted")}</i>}
                </p>
                <p className="text-xs">{t(FEATURES[run.feature].label)}</p>
              </td>
              <td className="px-4 py-4">{run.model.split("/").pop()}</td>
              <td className="whitespace-nowrap px-4 py-4">
                {formatNumber(run.input_tokens, language)} / {formatNumber(run.output_tokens, language)}
              </td>
              <td className="px-4 py-4 font-medium text-on-surface">{formatCost(run.cost_usd)}</td>
              <td className="px-4 py-4">{formatSeconds(run.latency_ms, language)}</td>
              <td className="px-4 py-4">
                <span
                  className={`whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${
                    run.status === "completed"
                      ? "bg-secondary-container text-on-secondary-container"
                      : "bg-error/10 text-error"
                  }`}
                >
                  {t(run.status === "completed" ? "usageCompleted" : "usageFailed")}
                </span>
              </td>
              <td className="whitespace-nowrap px-4 py-4 text-right text-xs">{formatTime(run.created_at, language)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Kpi({ label, value, note, badge }: { label: string; value: string; note: string; badge?: string }) {
  return (
    <div className={`${CARD} flex flex-col justify-between`}>
      <div className="flex h-5 items-center justify-between gap-2">
        <span className="text-xs font-semibold tracking-wide text-on-surface-variant">{label}</span>
        {badge && (
          <span className="whitespace-nowrap rounded-full bg-primary-container px-2.5 py-0.5 text-xs font-semibold text-on-primary-container">
            {badge}
          </span>
        )}
      </div>
      <p className="mt-4 font-headline text-3xl font-extrabold tracking-tight text-on-surface">{value}</p>
      <p className="mt-1.5 text-xs text-on-surface-variant">{note}</p>
    </div>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={`inline-block h-2.5 w-2.5 rounded-sm ${color}`} />
      {label}
    </span>
  );
}
