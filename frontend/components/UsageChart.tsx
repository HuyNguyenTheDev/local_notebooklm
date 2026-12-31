"use client";

import type { DailyUsage } from "@/lib/api";
import { useUi } from "@/lib/ui";
import { formatCompact, formatDay } from "@/lib/usage";

/** One stacked bar per day: input tokens at the bottom, output tokens on top. */
export default function UsageChart({ daily }: { daily: DailyUsage[] }) {
  const { t, language } = useUi();
  const highest = Math.max(...daily.map((day) => day.input_tokens + day.output_tokens), 1);
  const labelEvery = Math.ceil(daily.length / 10);

  return (
    <div className="mt-6">
      <div className="flex gap-3">
        <div className="flex h-56 lg:h-80 w-10 shrink-0 flex-col justify-between text-right text-[11px] text-on-surface-variant">
          <span className="-translate-y-1/2">{formatCompact(highest, language)}</span>
          <span className="translate-y-1/2">0</span>
        </div>
        <div className="flex h-56 lg:h-80 min-w-0 flex-1 items-end border-y border-outline-variant/20">
          {daily.map((day, index) => {
            const total = day.input_tokens + day.output_tokens;
            const label = `${formatDay(day.day, language)}: ${formatCompact(total, language)} tokens`;
            const details = `${formatCompact(day.input_tokens, language)} ${t("usageInput")} • ${formatCompact(day.output_tokens, language)} ${t("usageOutput")}`;
            // Keep the tooltip inside the chart at both ends.
            const side =
              index < daily.length / 4 ? "left-0" : index > (daily.length * 3) / 4 ? "right-0" : "left-1/2 -translate-x-1/2";
            return (
              <div
                key={day.day}
                tabIndex={0}
                role="img"
                aria-label={`${label}, ${details}`}
                className="group relative flex h-full flex-1 flex-col items-center justify-end px-px outline-none"
              >
                <div
                  className="flex w-full max-w-[28px] flex-col justify-end gap-0.5 overflow-hidden rounded-t group-hover:opacity-80 group-focus-visible:ring-2 group-focus-visible:ring-primary"
                  style={{ height: total > 0 ? `max(${(total / highest) * 100}%, 4px)` : 0 }}
                >
                  {day.output_tokens > 0 && (
                    <div className="bg-inverse-primary" style={{ flex: `${day.output_tokens} 0 0` }} />
                  )}
                  {day.input_tokens > 0 && (
                    <div className="bg-primary" style={{ flex: `${day.input_tokens} 0 0` }} />
                  )}
                </div>
                <div
                  className={`pointer-events-none absolute top-1 z-10 hidden whitespace-nowrap rounded-lg bg-white px-3 py-1.5 shadow-lg group-hover:block group-focus-visible:block dark:bg-slate-800 ${side}`}
                >
                  <p className="text-[11px] font-bold text-on-surface">{label}</p>
                  <p className="text-[10px] text-on-surface-variant">{details}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
      <div className="mt-2 flex pl-[52px]">
        {daily.map((day, index) => (
          <div key={day.day} className="relative h-4 flex-1">
            {/* Counted from today, so the last day always has a label */}
            {(daily.length - 1 - index) % labelEvery === 0 && (
              <span className="absolute left-1/2 -translate-x-1/2 whitespace-nowrap text-[11px] text-on-surface-variant">
                {formatDay(day.day, language)}
              </span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
