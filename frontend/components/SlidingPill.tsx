/**
 * The highlight behind the chosen option. It slides because only its position changes.
 * The parent needs `relative grid p-1` and columns of equal width.
 */
export default function SlidingPill({ index, count }: { index: number; count: number }) {
  return (
    <span
      aria-hidden="true"
      className="absolute inset-y-1 left-1 rounded-lg bg-raised shadow-sm transition-transform duration-[240ms] ease-[cubic-bezier(0.2,0.8,0.2,1)] motion-reduce:transition-none"
      style={{ width: `calc((100% - 0.5rem) / ${count})`, transform: `translateX(${index * 100}%)` }}
    />
  );
}
