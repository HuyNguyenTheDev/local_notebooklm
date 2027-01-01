"use client";

import { DragEvent, ReactNode, useEffect, useState } from "react";

import { ACCEPTED_FILES, checkAndUpload } from "@/lib/upload";
import { useUi } from "@/lib/ui";

type FileDropZoneProps = {
  workspaceId: string;
  /** Called after each file, so the list grows while the others are still on their way. */
  onUploaded: () => void;
  className: string;
  children: ReactNode;
};

const hasFiles = (transfer: DataTransfer | null) => transfer?.types.includes("Files") ?? false;

/** Files that are dropped anywhere on the children are uploaded at once. */
export default function FileDropZone({ workspaceId, onUploaded, className, children }: FileDropZoneProps) {
  const { t } = useUi();
  const [isDragging, setIsDragging] = useState(false);
  const [waitingCount, setWaitingCount] = useState(0);
  const [errors, setErrors] = useState<string[]>([]);

  // A file that misses the zone would otherwise replace the whole app in this browser tab.
  useEffect(() => {
    const ignore = (event: globalThis.DragEvent) => {
      if (event.defaultPrevented || !hasFiles(event.dataTransfer)) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "none";
    };
    window.addEventListener("dragover", ignore);
    window.addEventListener("drop", ignore);
    return () => {
      window.removeEventListener("dragover", ignore);
      window.removeEventListener("drop", ignore);
    };
  }, []);

  const handleDragOver = (event: DragEvent) => {
    if (!hasFiles(event.dataTransfer)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    setIsDragging(true);
  };

  const handleDragLeave = (event: DragEvent) => {
    // Moving over something inside the zone is not leaving it.
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setIsDragging(false);
  };

  const handleDrop = async (event: DragEvent) => {
    if (!hasFiles(event.dataTransfer)) return;
    event.preventDefault();
    setIsDragging(false);
    setErrors([]);
    const files = Array.from(event.dataTransfer.files);
    setWaitingCount((count) => count + files.length);
    for (const file of files) {
      try {
        await checkAndUpload(file, workspaceId, t);
        onUploaded();
      } catch (err) {
        const message = `${file.name}: ${err instanceof Error ? err.message : t("serverUnavailable")}`;
        setErrors((prev) => [...prev, message]);
      } finally {
        setWaitingCount((count) => count - 1);
      }
    }
  };

  return (
    <div
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={(event) => void handleDrop(event)}
      className={`relative ${className}`}
    >
      {children}

      <div aria-live="polite" className="shrink-0">
        {waitingCount > 0 && (
          <p className="mt-3 flex items-center gap-2 rounded-xl bg-primary-container/60 px-3 py-2.5 text-xs font-semibold text-on-primary-container dark:bg-indigo-950 dark:text-indigo-100">
            <span aria-hidden="true" className="material-symbols-outlined animate-spin text-[16px]">
              progress_activity
            </span>
            {t("uploading")} ({waitingCount})
          </p>
        )}
      </div>
      {errors.length > 0 && (
        <div role="alert" className="mt-3 flex max-h-40 shrink-0 gap-2 overflow-y-auto rounded-xl border border-error/20 bg-error/10 py-2 pl-3 pr-1">
          <ul className="min-w-0 flex-1 space-y-1.5 py-1 text-xs font-medium text-error dark:text-red-300">
            {errors.map((error, index) => (
              <li key={index} className="break-words">
                {error}
              </li>
            ))}
          </ul>
          <button
            type="button"
            onClick={() => setErrors([])}
            aria-label={t("close")}
            className="sticky top-0 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-error transition-colors hover:bg-error/10 dark:text-red-300"
          >
            <span className="material-symbols-outlined text-[16px]">close</span>
          </button>
        </div>
      )}

      {isDragging && (
        <div className="pointer-events-none absolute inset-2 z-40 flex flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-primary bg-primary-container/95 p-4 text-center dark:border-indigo-300 dark:bg-indigo-950/95">
          <span aria-hidden="true" className="material-symbols-outlined text-4xl text-primary dark:text-indigo-200">
            upload_file
          </span>
          <p className="text-sm font-bold text-on-primary-container dark:text-indigo-50">{t("dropHere")}</p>
          <p className="text-xs text-on-primary-container/80 dark:text-indigo-200">{ACCEPTED_FILES.join(", ")}</p>
        </div>
      )}
    </div>
  );
}
