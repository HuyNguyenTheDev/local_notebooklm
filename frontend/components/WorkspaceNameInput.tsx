"use client";

import { useRef, useState } from "react";

import { ApiError, renameWorkspace } from "@/lib/api";
import type { WorkspacePreview } from "@/lib/api";
import { useUi } from "@/lib/ui";

type WorkspaceNameInputProps = {
  workspaceId: string;
  name: string;
  onRenamed: (workspace: WorkspacePreview) => void;
  onClose: () => void;
  className: string;
};

/** Enter or a click elsewhere saves the new name. Escape keeps the old one. */
export default function WorkspaceNameInput({ workspaceId, name, onRenamed, onClose, className }: WorkspaceNameInputProps) {
  const { t } = useUi();
  const [value, setValue] = useState(name);
  const [error, setError] = useState<string | null>(null);
  // Enter closes the input, which can also fire blur. The name must be saved only once.
  const isBusy = useRef(false);

  const save = async () => {
    if (isBusy.current) return;
    isBusy.current = true;
    const newName = value.trim();
    if (!newName || newName === name) {
      onClose();
      return;
    }
    try {
      onRenamed(await renameWorkspace(workspaceId, newName));
      onClose();
    } catch (err) {
      const isDuplicate = err instanceof ApiError && err.status === 409;
      setError(t(isDuplicate ? "workspaceExistsAlert" : "serverUnavailable"));
      isBusy.current = false;
    }
  };

  return (
    <div>
      <input
        autoFocus
        value={value}
        maxLength={200}
        aria-label={t("renameWorkspace")}
        aria-invalid={error !== null}
        onFocus={(event) => event.target.select()}
        onChange={(event) => {
          setValue(event.target.value);
          setError(null);
        }}
        onBlur={() => void save()}
        onKeyDown={(event) => {
          // While typing Vietnamese, Enter can also finish a word.
          if (event.key === "Enter" && !event.nativeEvent.isComposing) void save();
          if (event.key === "Escape") {
            isBusy.current = true;
            onClose();
          }
        }}
        className={`-mx-2 -my-1 block min-w-32 max-w-[calc(100%+1rem)] border-b-2 border-primary/50 bg-transparent px-2 py-1 font-headline text-on-surface caret-primary outline-none transition-colors [field-sizing:content] selection:bg-primary/25 selection:text-on-surface focus:border-primary aria-[invalid=true]:border-error ${className}`}
      />
      {error && (
        <p role="alert" className="mt-2 text-xs font-medium text-error">
          {error}
        </p>
      )}
    </div>
  );
}
