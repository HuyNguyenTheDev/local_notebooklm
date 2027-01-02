"use client";

import { useEffect, useState } from "react";

const LENGTH = 2 * Math.PI * 42;
const DURATION_MS = 1400;
const MIDDLE_SHARE = 0.25;
const HIGH_SHARE = 0.8;

/** Goes from 0 to 1, fast at first and then slower. */
function useEntrance(): number {
  const [value, setValue] = useState(0);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return setValue(1);
    let frameId = 0;
    let start: number | null = null;
    const step = (now: number) => {
      start ??= now;
      const time = Math.min(1, (now - start) / DURATION_MS);
      setValue(1 - (1 - time) ** 3);
      if (time < 1) frameId = requestAnimationFrame(step);
    };
    frameId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameId);
  }, []);
  return value;
}

/** The score. The ring fills up, its color follows how full it is, and the number rolls along. */
export default function ScoreRing({ right, total }: { right: number; total: number }) {
  const entrance = useEntrance();
  const shown = right * entrance;
  const share = shown / total;
  const color = share < MIDDLE_SHARE ? "stroke-red-500" : share < HIGH_SHARE ? "stroke-amber-500" : "stroke-emerald-500";

  return (
    <div className="relative shrink-0">
      <svg aria-hidden="true" viewBox="0 0 100 100" className="w-32 -rotate-90 fill-none" strokeWidth={10}>
        <circle className="stroke-surface-container" cx={50} cy={50} r={42} />
        {shown > 0 && (
          <circle
            className={`transition-[stroke] duration-300 ${color}`}
            cx={50}
            cy={50}
            r={42}
            strokeLinecap="round"
            strokeDasharray={`${LENGTH * share} ${LENGTH}`}
          />
        )}
      </svg>
      <p className="absolute inset-0 flex items-center justify-center font-headline text-3xl font-extrabold tabular-nums leading-9 text-on-surface">
        <span className="sr-only">
          {right}/{total}
        </span>
        <span aria-hidden="true" className="h-9 overflow-hidden text-right">
          <span className="block" style={{ transform: `translateY(${-2.25 * shown}rem)` }}>
            {Array.from({ length: right + 1 }, (_, number) => (
              <span key={number} className="block h-9">
                {number}
              </span>
            ))}
          </span>
        </span>
        <span aria-hidden="true">/{total}</span>
      </p>
    </div>
  );
}
