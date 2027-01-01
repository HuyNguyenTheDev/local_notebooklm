"use client";

import { useUi } from "@/lib/ui";

const PAGES = [
  { transform: "translate(18 66) rotate(-9)", lines: [78, 86, 60, 82, 70, 44] },
  { transform: "translate(176 20) rotate(6)", lines: [84, 66, 86, 72, 80, 50] },
  { transform: "translate(112 206) rotate(-4)", lines: [80, 86, 58, 76, 84, 40] },
];

const STEPS = [
  ["introAsk", "introAskText"],
  ["introUnderstand", "introUnderstandText"],
  ["introRemember", "introRememberText"],
] as const;

/** What the app is for, next to the login form. It names no features on purpose. */
export default function AuthIntro() {
  const { t } = useUi();

  return (
    <section className="hidden flex-col justify-between gap-8 p-10 lg:flex xl:p-14">
      <div>
        <h2 className="font-headline text-4xl font-extrabold leading-[1.15] tracking-tight xl:text-5xl">
          {t("introTitle")}
          <br />
          <span className="text-primary">{t("introTitleAccent")}</span>
        </h2>
        <p className="mt-4 max-w-[44ch] text-base leading-relaxed text-on-surface-variant">{t("introText")}</p>
      </div>

      <Illustration />

      <dl className="grid grid-cols-3 gap-5">
        {STEPS.map(([name, text]) => (
          <div key={name}>
            <dt className="font-headline text-lg font-bold">{t(name)}</dt>
            <dd className="mt-1 text-balance text-sm leading-relaxed text-on-surface-variant">{t(text)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/** One pen stroke joins loose pages and ends in an open book. */
function Illustration() {
  return (
    <svg viewBox="0 0 580 372" aria-hidden="true" className="h-auto max-h-[46vh] w-full max-w-[36rem] overflow-visible">
      <circle cx="446" cy="168" r="96" className="fill-[#fbe9bd] dark:fill-[#3a3329]" />
      <circle cx="446" cy="168" r="56" className="fill-[#f6c65b] dark:fill-[#d9a94a]" />
      {PAGES.map(({ transform, lines }) => (
        <g key={transform} transform={transform}>
          <rect width="118" height="148" rx="10" className="fill-surface-container-lowest drop-shadow-lg" />
          {lines.map((width, i) => (
            <rect key={i} x="16" y={22 + i * 19} width={width} height="6" rx="3" className="fill-surface-container-highest" />
          ))}
        </g>
      ))}
      <g fill="none" strokeLinecap="round">
        <path
          d="M52 150C110 124 160 104 224 104 322 106 306 176 232 212 150 250 132 292 206 290 282 288 306 262 372 262"
          strokeWidth="13"
          className="pen-stroke stroke-inverse-primary opacity-70"
        />
        <path
          d="M446 226C418 206 372 204 336 214V330C372 320 418 322 446 342 474 322 520 320 556 330V214C520 204 474 206 446 226z"
          className="fill-surface-container-lowest drop-shadow-lg"
        />
        <path d="M446 226V342" strokeWidth="2" className="stroke-surface-container-highest" />
        <path
          d="M358 240c24-4 46-3 66 6M358 284c24-4 46-3 66 6M358 306c20-3 36-3 50 2M468 246c20-9 42-10 66-6M468 268c20-9 42-10 66-6M468 290c20-9 42-10 66-6M468 312c14-6 28-8 42-7"
          strokeWidth="5"
          className="stroke-surface-container-highest"
        />
        <path d="M358 262c24-4 46-3 66 6" strokeWidth="11" className="stroke-inverse-primary opacity-70" />
      </g>
    </svg>
  );
}
