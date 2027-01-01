import { uploadFile } from "@/lib/api";
import { MAX_UPLOAD_MB } from "@/lib/documents";

export const ACCEPTED_FILES = [".pdf", ".txt", ".md"];

export function isAccepted(file: File): boolean {
  return ACCEPTED_FILES.some((extension) => file.name.toLowerCase().endsWith(extension));
}

/**
 * Upload a file, or throw an error with a text for the user. Every way to add a file uses this, so
 * the same rules apply. The worker checks later what only the content shows, such as a password.
 */
export async function checkAndUpload(file: File, workspaceId: string, t: (key: string) => string): Promise<void> {
  if (!isAccepted(file)) throw new Error(`${t("errorFileType")} ${ACCEPTED_FILES.join(", ")}.`);
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) throw new Error(`${t("errorTooLarge")} ${MAX_UPLOAD_MB} MB.`);
  await uploadFile(file, workspaceId);
}
