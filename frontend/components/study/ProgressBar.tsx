import { useUi } from "@/lib/ui";

export default function ProgressBar({ percent }: { percent: number }) {
  const { t } = useUi();
  return (
    <div
      role="progressbar"
      aria-label={t("studyInProgress")}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(percent)}
      className="h-2 overflow-hidden rounded-full bg-surface-container dark:bg-slate-700"
    >
      <div className="h-full rounded-full bg-primary transition-[width] duration-500" style={{ width: `${percent}%` }} />
    </div>
  );
}
