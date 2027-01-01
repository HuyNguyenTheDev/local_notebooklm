"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { getWorkspaces } from "@/lib/api";
import type { WorkspacePreview } from "@/lib/api";
import { useUi } from "@/lib/ui";

const MAX_WORKSPACES = 3;

const BUTTON_CLASS =
  "flex h-12 items-center gap-2 rounded-xl px-6 text-sm font-bold outline-none transition-colors focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface";

/** For an unknown address, and for a workspace that was deleted or belongs to someone else. */
export default function NotFound() {
  const { t, language } = useUi();
  const router = useRouter();
  const [workspaces, setWorkspaces] = useState<WorkspacePreview[]>([]);

  useEffect(() => {
    // Without the list, the page still has its two buttons.
    getWorkspaces().then((all) => setWorkspaces(all.slice(0, MAX_WORKSPACES)), () => {});
  }, []);

  const dateFormat = new Intl.DateTimeFormat(language === "vi" ? "vi-VN" : "en-US", { dateStyle: "medium" });

  return (
    <div className="flex min-h-full flex-col items-center justify-center px-5 py-12 text-center">
      <div
        role="img"
        aria-label="404"
        className="flex select-none items-center font-headline text-[7rem] font-extrabold leading-none tracking-tighter text-primary sm:text-[10rem]"
      >
        4
        <MissingPage />
        4
      </div>
      <h1 className="mt-6 text-balance font-headline text-2xl font-extrabold tracking-tight sm:text-3xl">
        {t("notFoundTitle")}
      </h1>
      <p className="mt-3 text-balance text-on-surface-variant">{t("notFoundText")}</p>

      <div className="mt-7 flex flex-wrap justify-center gap-3">
        <Link href="/" className={`${BUTTON_CLASS} bg-primary text-on-primary hover:bg-primary-dim`}>
          <span className="material-symbols-outlined text-[20px]">home</span>
          {t("goHome")}
        </Link>
        <button
          type="button"
          onClick={() => router.back()}
          className={`${BUTTON_CLASS} bg-primary-container text-on-primary-container hover:bg-primary-container/80`}
        >
          {t("goBack")}
        </button>
      </div>

      {workspaces.length > 0 && (
        <section className="mt-12 w-full max-w-3xl text-left animate-appear">
          <h2 className="text-sm font-semibold text-on-surface-variant">{t("pickWorkspace")}</h2>
          <ul className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
            {workspaces.map((workspace) => (
              <li key={workspace.id}>
                <Link
                  href={`/workspace/${workspace.id}`}
                  className="flex items-center gap-3 rounded-2xl bg-surface-container-lowest p-4 outline-none transition-colors hover:bg-surface-container focus-visible:ring-2 focus-visible:ring-primary"
                >
                  <span className="material-symbols-outlined flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary-container text-[20px] text-on-primary-container">
                    description
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold" title={workspace.name}>
                      {workspace.name}
                    </span>
                    <span className="block text-xs text-on-surface-variant">
                      {dateFormat.format(new Date(workspace.created_at))}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

/** The zero of 404: a page with a piece missing. */
function MissingPage() {
  return (
    <svg viewBox="0 0 130 160" aria-hidden="true" className="h-[1.04em] w-[0.84em] overflow-visible">
      <g transform="rotate(7 65 80)" className="fill-surface-container-highest">
        <rect x="14" y="10" width="102" height="136" rx="14" className="fill-surface-container-lowest drop-shadow-lg" />
        <rect x="32" y="32" width="66" height="7" rx="3.5" />
        <rect x="32" y="50" width="50" height="7" rx="3.5" />
        <rect
          x="30"
          y="70"
          width="70"
          height="34"
          rx="7"
          strokeWidth="1.5"
          strokeDasharray="6 6"
          className="fill-surface stroke-outline"
        />
        <rect x="32" y="118" width="58" height="7" rx="3.5" />
      </g>
    </svg>
  );
}
