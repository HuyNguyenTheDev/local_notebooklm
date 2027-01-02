import styles from "@/components/study/StudyScene.module.css";
import { styleVars } from "@/lib/study";

// Like the tree of the mind map this is a picture, so it always has six cards.
const CARDS = [0, 1, 2, 3, 4, 5].map((i) => ({ x: 254 + 70 * (i % 3), y: 28 + 68 * Math.floor(i / 3) }));
const BOOK = { x: 146, y: 112 }; // Where the cards come from

/** The questions that Tommy writes. They fly out of the book, and get a tick when they are checked. */
export default function QuizCards({ readShare }: { readShare: number }) {
  const count = Math.floor(readShare * CARDS.length + 1e-9);

  return (
    <>
      {CARDS.map(({ x, y }, i) => (
        <rect key={i} className="fill-none stroke-outline" opacity={0.7} strokeDasharray="3 3" x={x} y={y} width={60} height={58} rx={8} />
      ))}
      {CARDS.map(({ x, y }, i) => (
        <g
          key={i}
          className={`${styles.piece} ${i < count ? styles.found : ""}`}
          style={styleVars({ "--i": i, "--x": `${BOOK.x - x - 30}px`, "--y": `${BOOK.y - y - 29}px` })}
        >
          <rect className="fill-white stroke-slate-300 dark:fill-slate-200" x={x} y={y} width={60} height={58} rx={8} />
          <circle className="fill-primary" cx={x + 13} cy={y + 13} r={7} />
          <text className="fill-white font-headline text-[11px] font-bold" textAnchor="middle" x={x + 13} y={y + 17}>
            ?
          </text>
          <path className="stroke-slate-400" strokeWidth={3} strokeLinecap="round" d={`M${x + 26} ${y + 13}h24`} />
          {[28, 20, 25].map((width, row) => (
            <g key={row}>
              <circle className="fill-sky-500" cx={x + 11} cy={y + 28 + 10 * row} r={2.6} />
              <path className="stroke-slate-400" strokeWidth={2.4} strokeLinecap="round" d={`M${x + 19} ${y + 28 + 10 * row}h${width}`} />
            </g>
          ))}
        </g>
      ))}
      {CARDS.map(({ x, y }, i) => (
        <g key={i} className={styles.tick} style={styleVars({ "--wait": `${300 + 160 * i}ms` })}>
          <circle className="fill-emerald-500" cx={x + 56} cy={y + 4} r={9} />
          <path className="fill-none stroke-white" strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" d={`M${x + 52} ${y + 4}l3 3 5-6`} />
        </g>
      ))}
    </>
  );
}
