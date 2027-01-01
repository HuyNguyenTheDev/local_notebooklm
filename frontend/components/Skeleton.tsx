import { useUi } from "@/lib/ui";

/** Gray shapes in the place of content that is still loading. Set the size with `className`. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <span aria-hidden="true" className={`skeleton block rounded-lg ${className}`} />;
}

/** Puts shapes together and tells screen readers that something is loading. */
export function SkeletonGroup({ className = "", children }: { className?: string; children: React.ReactNode }) {
  const { t } = useUi();
  return (
    <div role="status" className={`animate-appear ${className}`}>
      <span className="sr-only">{t("loading")}</span>
      {children}
    </div>
  );
}

/** For the lists in the side columns. */
export function SkeletonList({ rows = 3 }: { rows?: number }) {
  return (
    <SkeletonGroup className="space-y-2">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="space-y-2.5 rounded-xl border border-outline-variant bg-surface-container-low p-3">
          <Skeleton className="h-3 w-4/5" />
          <Skeleton className="h-2.5 w-2/5" />
        </div>
      ))}
    </SkeletonGroup>
  );
}

export function SkeletonText() {
  return (
    <SkeletonGroup className="space-y-3 py-1">
      {["w-full", "w-11/12", "w-full", "w-4/5", "w-3/5"].map((width, index) => (
        <Skeleton key={index} className={`h-3 ${width}`} />
      ))}
    </SkeletonGroup>
  );
}
