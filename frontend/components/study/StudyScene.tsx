import { getImageProps } from "next/image";

import QuizCards from "@/components/study/QuizCards";
import styles from "@/components/study/StudyScene.module.css";
import { Artifact } from "@/lib/api";
import { styleVars as vars } from "@/lib/study";

type StudySceneProps = {
  kind: Artifact["kind"];
  /** The step that is running, or 3 when everything is ready. */
  step: number;
  /** How much of the longest step is done, from 0 to 1. */
  readShare: number;
};

// The tree is a picture, so it always has the same size: one root, three branches, six ideas.
const ROOT = { x: 240, y: 90, width: 44, height: 24, line: 26 };
const BRANCHES = [22, 28, 18].map((line, i) => ({ x: 312, y: 30 + 60 * i, width: 48, height: 20, line }));
const IDEAS = [36, 28, 40, 30, 38, 26].map((line, i) => ({ x: 390, y: 15 + 30 * i, width: 64, height: 18, line }));

type Box = typeof ROOT;

const toBranch = BRANCHES.map(({ y }) => `M284 90C300 90 296 ${y} 312 ${y}`);
const toIdea = IDEAS.map(({ y }, i) => `C376 ${BRANCHES[i >> 1].y} 374 ${y} 390 ${y}`);
const ideaStart = (i: number) => `360 ${BRANCHES[i >> 1].y}`;

// The same small file that the avatars use. An <image> cannot use the Image component.
const owl = getImageProps({ src: "/citemate.png", alt: "", width: 128, height: 128 }).props.src;

function Node({ box: { x, y, width, height, line }, color }: { box: Box; color: string }) {
  return (
    <>
      <rect className={color} x={x - 1} y={y - height / 2 - 1} width={width + 2} height={height + 2} rx={height / 2.6} />
      <rect fill="#fff" opacity={0.85} x={x + 9} y={y - 2} width={line} height={4} rx={2} />
    </>
  );
}

function Sheet({ x, y }: { x: number; y: number }) {
  return (
    <>
      <rect className="fill-white stroke-slate-300 dark:fill-slate-200" x={x} y={y} width={38} height={50} rx={5} />
      <path className="stroke-slate-400" strokeWidth={3} strokeLinecap="round" d={`M${x + 9} ${y + 11}h20m-20 8h16m-16 8h20m-20 8h10`} />
    </>
  );
}

/** Tommy reads the documents, and what comes out of them fills a picture. Only CSS moves it, see the module next to this file. */
export default function StudyScene({ kind, step, readShare }: StudySceneProps) {
  return (
    <svg viewBox="0 0 460 184" aria-hidden="true" data-step={step} className={`block w-full overflow-visible ${styles.scene}`}>
      {[-9, 6, -1].map((angle, i) => (
        <g key={i} className={styles.pile} style={vars({ "--angle": `${angle}deg`, "--i": i })}>
          <Sheet x={10 + 2 * i} y={62 - 2 * i} />
        </g>
      ))}
      <ellipse className="fill-on-surface opacity-10" cx={146} cy={164} rx={44} ry={6} />
      <image className={styles.owl} href={owl} x={80} y={26} width={132} height={132} />
      {step === 1 &&
        [0, 1, 2].map((i) => (
          <g key={i} className={styles.page} style={vars({ "--i": i })}>
            <Sheet x={12} y={60} />
          </g>
        ))}
      {kind === "quiz" ? <QuizCards readShare={readShare} /> : <Tree step={step} readShare={readShare} />}
    </svg>
  );
}

/** The ideas of a mind map, which fly out of the book */
function Tree({ step, readShare }: Omit<StudySceneProps, "kind">) {
  const ideaCount = Math.floor(readShare * IDEAS.length + 1e-9);

  return (
    <>
      {/* The empty tree */}
      <g className="fill-none stroke-outline" strokeWidth={1.2}>
        <path opacity={0.5} d={toBranch.join("") + toIdea.map((curve, i) => `M${ideaStart(i)}${curve}`).join("")} />
        {[...BRANCHES, ...IDEAS].map(({ x, y, width, height }) => (
          <rect key={`${x}-${y}`} opacity={0.8} strokeDasharray="3 3" x={x} y={y - height / 2} width={width} height={height} rx={height / 2.8} />
        ))}
      </g>

      {/* The tree that fills up */}
      {toBranch.map((d, i) => (
        <path key={i} className={`${styles.edge} stroke-sky-500`} pathLength={1} style={vars({ "--wait": `${100 + 120 * i}ms` })} d={d} />
      ))}
      {toIdea.map((curve, i) => (
        <path key={i} className={`${styles.edge} stroke-emerald-500`} pathLength={1} style={vars({ "--wait": `${700 + 80 * i}ms` })} d={`M${ideaStart(i)}${curve}`} />
      ))}
      {step === 2 &&
        toIdea.map((curve, i) => (
          <path key={i} className={`${styles.spark} stroke-amber-500`} pathLength={1} style={vars({ "--wait": `${1400 + ((i * 500) % 800)}ms` })} d={`${toBranch[i >> 1]}L${ideaStart(i)}${curve}`} />
        ))}
      <Node box={ROOT} color="fill-primary" />
      {BRANCHES.map((box, i) => (
        <g key={i} className={styles.branch} style={vars({ "--wait": `${350 + 120 * i}ms` })}>
          <Node box={box} color="fill-sky-500" />
        </g>
      ))}
      {IDEAS.map((box, i) => (
        <g key={i} className={`${styles.piece} ${i < ideaCount ? styles.found : ""}`} style={vars({ "--i": i, "--x": "-148px", "--y": `${120 - box.y}px` })}>
          <Node box={box} color="fill-emerald-500" />
        </g>
      ))}
    </>
  );
}
