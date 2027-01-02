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
      className="h-2 overflow-hidden rounded-full bg-surface-container"
    >
      {/* Moved and not resized, which is smoother */}
      <div
        className="h-full overflow-hidden rounded-full bg-primary transition-transform duration-700 ease-out motion-reduce:transition-none"
        style={{ transform: `translateX(${percent - 100}%)` }}
      >
        {percent < 100 && (
          <div className="h-full animate-sheen bg-gradient-to-r from-transparent via-white/50 to-transparent motion-reduce:hidden" />
        )}
      </div>
    </div>
  );
}
