import { useEffect, useState } from "react";

import { useUi } from "@/lib/ui";

const MAX_GUESS = 98; // Only the real end is 100
const GUESS_SHARE = 0.5; // At most half of the way that is left
const SLOWNESS_MS = 20_000; // Most things are ready after 10 to 50 seconds

/** When this page first saw each artifact running, so the bar goes on after a visit to another tab. */
const startedAt = new Map<string, number>();

/**
 * The AI answers after many seconds, and until then nothing new is known. So the bar also moves a
 * little with the time, slower and slower. It never goes back, and a real step moves it further.
 */
function useGuess(id: string, percent: number, isRunning: boolean): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!isRunning) {
      startedAt.delete(id);
      return;
    }
    if (!startedAt.has(id)) startedAt.set(id, Date.now());
    const timerId = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timerId);
  }, [id, isRunning]);

  if (!isRunning) return percent;
  const time = Math.max(0, now - (startedAt.get(id) ?? now));
  return percent + Math.max(0, MAX_GUESS - percent) * GUESS_SHARE * (1 - Math.exp(-time / SLOWNESS_MS));
}

type ProgressBarProps = {
  /** What the bar is about. */
  id: string;
  /** What is really done. */
  percent: number;
  /** False while it waits for its turn, and at the end. */
  isRunning: boolean;
};

export default function ProgressBar({ id, percent, isRunning }: ProgressBarProps) {
  const { t } = useUi();
  const shown = useGuess(id, percent, isRunning);
  return (
    <div
      role="progressbar"
      aria-label={t("studyInProgress")}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(percent)}
      className="h-2 overflow-hidden rounded-full bg-surface-container"
    >
      {/* Moved and not resized, which is smoother. Each movement lasts until the next one. */}
      <div
        className="h-full overflow-hidden rounded-full bg-primary transition-transform duration-1000 ease-linear motion-reduce:transition-none"
        style={{ transform: `translateX(${shown - 100}%)` }}
      >
        {percent < 100 && (
          <div className="h-full animate-sheen bg-gradient-to-r from-transparent via-white/50 to-transparent motion-reduce:hidden" />
        )}
      </div>
    </div>
  );
}
