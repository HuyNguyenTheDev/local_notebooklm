"use client";

import { useUi } from "@/lib/ui";

const CONTROL_CLASS =
  "rounded-xl border border-transparent bg-surface-container-low py-1.5 text-xs font-semibold text-on-surface outline-none transition-colors hover:bg-surface-container focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-primary/15";

/** The language and the light or dark theme. */
export default function DisplayControls() {
  const { t, language, setLanguage, theme, setTheme } = useUi();
  const otherTheme = theme === "light" ? "dark" : "light";

  return (
    <div className="flex shrink-0 items-center gap-2">
      <div className="relative flex items-center">
        <span className="material-symbols-outlined pointer-events-none absolute left-2.5 text-[16px] text-on-surface-variant">
          language
        </span>
        <select
          value={language}
          onChange={(e) => setLanguage(e.target.value as "en" | "vi")}
          className={`${CONTROL_CLASS} cursor-pointer appearance-none pl-8 pr-6`}
          aria-label={t("lang")}
        >
          <option value="vi">VI</option>
          <option value="en">EN</option>
        </select>
        <span className="material-symbols-outlined pointer-events-none absolute right-1.5 text-[14px] text-on-surface-variant">
          expand_more
        </span>
      </div>

      <button
        type="button"
        onClick={() => setTheme(otherTheme)}
        className={`${CONTROL_CLASS} flex items-center gap-1.5 px-3`}
        aria-label={t(otherTheme)}
      >
        <span className="material-symbols-outlined text-[16px]">{otherTheme}_mode</span>
        <span className="hidden sm:inline">{t(otherTheme)}</span>
      </button>
    </div>
  );
}
