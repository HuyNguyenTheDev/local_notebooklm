"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { getWorkspace, getWorkspaces } from "@/lib/api";
import type { WorkspacePreview } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useUi } from "@/lib/ui";

export default function TopBar() {
  const pathname = usePathname();
  const router = useRouter();
  const { t, language, setLanguage, theme, setTheme } = useUi();
  const { user, logout } = useAuth();

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<WorkspacePreview[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  useEffect(() => {
    const timer = setTimeout(async () => {
      if (searchQuery.trim() === "") {
        setSearchResults([]);
        setSearchOpen(false);
        return;
      }
      try {
        const results = await getWorkspaces(searchQuery);
        setSearchResults(results);
        setSearchOpen(true);
      } catch {
        setSearchResults([]);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const workspaceId = pathname.match(/^\/workspace\/([^/]+)/)?.[1];
  const [workspaceName, setWorkspaceName] = useState<string | null>(null);

  useEffect(() => {
    setWorkspaceName(null);
    if (!user || !workspaceId) return;
    let cancelled = false;
    getWorkspace(workspaceId).then(
      (workspace) => {
        if (!cancelled) setWorkspaceName(workspace.name);
      },
      () => {}, // The workspace page handles errors
    );
    return () => {
      cancelled = true;
    };
  }, [user, workspaceId]);

  return (
    <header className="flex justify-between items-center gap-4 px-4 sm:px-6 py-3 w-full border-b border-slate-200/50 dark:border-slate-800/50 bg-white/80 dark:bg-slate-950/80 backdrop-blur-md sticky top-0 z-40 font-manrope">
      {/* Left: Title + workspace breadcrumb + search */}
      <div className="flex items-center gap-6 flex-1 min-w-0">
        <Link
          href="/"
          className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-slate-50 tracking-tight hover:text-primary transition-colors shrink-0"
        >
          <Image src="/notebooklm.png" alt="NotebookLM" width={28} height={28} className="rounded" priority />
          <span className="hidden sm:inline">{t("appTitle")}</span>
        </Link>

        {workspaceName && (
          <>
            <div className="h-4 w-px shrink-0 bg-slate-200 dark:bg-slate-700" />
            <div className="flex items-center gap-2 text-on-surface-variant font-medium text-sm min-w-0 max-w-[240px]" title={workspaceName}>
              <span className="material-symbols-outlined text-[16px] shrink-0">description</span>
              <span className="truncate">{workspaceName}</span>
            </div>
          </>
        )}

        {/* Search */}
        {user && (
          <div ref={searchRef} className="hidden lg:block relative max-w-xs flex-1 min-w-[180px]">
            <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-[18px]">
              search
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onFocus={() => searchQuery.trim() && setSearchOpen(true)}
              placeholder={t("searchPlaceholder")}
              className="w-full bg-surface-container-low dark:bg-slate-800 border-none rounded-xl pl-9 pr-4 py-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none placeholder:text-on-surface-variant"
            />
            {searchOpen && searchResults.length > 0 && (
              <div className="absolute top-full mt-1.5 left-0 w-full bg-white dark:bg-slate-900 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 overflow-hidden z-50">
                {searchResults.map((ws) => (
                  <button
                    key={ws.id}
                    type="button"
                    onClick={() => {
                      router.push(`/workspace/${ws.id}`);
                      setSearchQuery("");
                      setSearchOpen(false);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2.5 text-sm text-left hover:bg-surface-container-low dark:hover:bg-slate-800 transition-colors"
                  >
                    <span className="material-symbols-outlined text-[16px] text-on-surface-variant shrink-0">description</span>
                    <span className="truncate text-on-surface dark:text-slate-200">{ws.name}</span>
                  </button>
                ))}
              </div>
            )}
            {searchOpen && searchResults.length === 0 && searchQuery.trim() !== "" && (
              <div className="absolute top-full mt-1.5 left-0 w-full bg-white dark:bg-slate-900 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 px-3 py-2.5 z-50">
                <p className="text-xs text-on-surface-variant">{t("noWorkspace")}</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right: Controls */}
      <div className="flex items-center gap-2 shrink-0">
        {/* AI status */}
        <div className="hidden xl:flex items-center gap-2 rounded-full bg-surface-container-low dark:bg-slate-800 px-3 py-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
          <span className="text-xs font-medium text-on-surface-variant">{t("aiActive")}</span>
        </div>

        {/* Language selector */}
        <div className="relative flex items-center">
          <span className="material-symbols-outlined text-[16px] text-on-surface-variant absolute left-2.5 pointer-events-none">
            language
          </span>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value as "en" | "vi")}
            className="appearance-none cursor-pointer rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 pl-8 pr-6 py-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200 outline-none hover:border-primary/50 focus:border-primary focus:ring-2 focus:ring-primary/15 transition-all"
            aria-label={t("lang")}
          >
            <option value="vi">VI</option>
            <option value="en">EN</option>
          </select>
          <span className="material-symbols-outlined text-[14px] text-on-surface-variant absolute right-1.5 pointer-events-none">
            expand_more
          </span>
        </div>

        {/* Theme toggle */}
        <button
          type="button"
          onClick={() => setTheme(theme === "light" ? "dark" : "light")}
          className="flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-primary/50 transition-all"
          aria-label={theme === "light" ? t("dark") : t("light")}
        >
          {theme === "light" ? (
            <>
              <span className="material-symbols-outlined text-[16px]">dark_mode</span>
              <span className="hidden sm:inline">{t("dark")}</span>
            </>
          ) : (
            <>
              <span className="material-symbols-outlined text-[16px]">light_mode</span>
              <span className="hidden sm:inline">{t("light")}</span>
            </>
          )}
        </button>

        {/* Account */}
        {user && (
          <div className="flex items-center gap-2 border-l border-slate-200 dark:border-slate-700 pl-2">
            <Link
              href="/usage"
              className={`flex hover:text-primary transition-colors p-1.5 rounded-lg hover:bg-surface-container-low ${
                pathname === "/usage" ? "text-primary" : "text-on-surface-variant"
              }`}
              aria-label={t("usageTitle")}
              title={t("usageTitle")}
            >
              <span className="material-symbols-outlined text-[20px]">bar_chart</span>
            </Link>
            <button
              type="button"
              className="flex text-on-surface-variant hover:text-primary transition-colors p-1.5 rounded-lg hover:bg-surface-container-low"
              aria-label={t("notifications")}
            >
              <span className="material-symbols-outlined text-[20px]">notifications</span>
            </button>
            <span className="hidden xl:inline max-w-[180px] truncate text-xs text-on-surface-variant" title={user.email}>
              {user.email}
            </span>
            <button
              type="button"
              onClick={() => void logout()}
              className="flex text-on-surface-variant hover:text-primary transition-colors p-1.5 rounded-lg hover:bg-surface-container-low"
              aria-label={t("logout")}
              title={t("logout")}
            >
              <span className="material-symbols-outlined text-[20px]">logout</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
