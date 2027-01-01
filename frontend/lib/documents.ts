import { DocumentPreview, IngestErrorCode, ParseStatus, SourcePassage } from "@/lib/api";

/** By file type, in lower case. */
export const FILE_ICONS: Record<string, string> = {
  pdf: "picture_as_pdf",
  txt: "text_snippet",
  md: "article",
};

export const FILE_BADGE_COLORS: Record<string, string> = {
  pdf: "bg-red-100 text-red-700 dark:bg-red-950/40 dark:text-red-400",
  txt: "bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400",
  md: "bg-purple-100 text-purple-700 dark:bg-purple-950/40 dark:text-purple-400",
};

/** How to show each state of a document. The labels are keys of the texts in `ui.tsx`. */
export const STATUS_STYLES = {
  uploading: {
    label: "statusUploading",
    color: "bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400",
  },
  pending: {
    label: "statusPending",
    color: "bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400",
  },
  processing: {
    label: "statusProcessing",
    color: "bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400",
  },
  done: {
    label: "statusDone",
    color: "bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400",
  },
  failed: {
    label: "statusFailed",
    color: "bg-red-100 text-red-700 dark:bg-red-950/40 dark:text-red-400",
  },
} as const satisfies Record<ParseStatus, { label: string; color: string }>;

export const INGEST_ERRORS = {
  unreadable: "errorUnreadable",
  encrypted: "errorEncrypted",
  no_text: "errorNoText",
  too_long: "errorTooLong",
  file_missing: "errorFileMissing",
  processing_failed: "errorProcessingFailed",
} as const satisfies Record<IngestErrorCode, string>;

/**
 * Shown to the user, and checked before the upload starts. The server has the final say, so keep
 * these the same as MAX_UPLOAD_MB and MAX_PDF_PAGES in `.env`.
 */
export const MAX_UPLOAD_MB = 50;
export const MAX_PDF_PAGES = 1000;

/** PDF files have pages. Other files only have the position of the chunk. */
export function formatLocation(
  { page_start, page_end, chunk_index }: SourcePassage,
  t: (key: string) => string,
): string {
  if (page_start === null) return `${t("chunk")} ${chunk_index + 1}`;
  return `${t("page")} ${page_start}${page_end !== page_start ? `–${page_end}` : ""}`;
}

/** Only documents that are fully processed can be searched, and therefore selected. */
export function isSearchable(document: DocumentPreview): boolean {
  return document.parse_status === "done";
}

/** The worker will change this document soon, so the list must be refreshed. */
export function isInProgress(document: DocumentPreview): boolean {
  return document.parse_status === "pending" || document.parse_status === "processing";
}
