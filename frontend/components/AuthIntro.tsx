"use client";

import Illustration from "@/components/Illustration";
import { useUi } from "@/lib/ui";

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

      <Illustration className="max-h-[46vh] max-w-[36rem]" />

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
