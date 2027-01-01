type SuggestionsProps = {
  questions: string[];
  /** Names the list for screen readers. */
  label: string;
  onPick: (question: string) => void;
};

/** Questions that the user can ask with one click. */
export default function Suggestions({ questions, label, onPick }: SuggestionsProps) {
  return (
    <ul aria-label={label} className="grid w-full gap-2.5 animate-fadeIn lg:grid-cols-3">
      {questions.map((question) => (
        <li key={question} className="flex">
          <button
            type="button"
            onClick={() => onPick(question)}
            className="flex w-full flex-col justify-between gap-3 rounded-2xl border border-outline-variant/20 bg-surface-container-low px-4 py-3 text-left text-[13px] leading-snug text-on-surface transition-colors hover:border-primary/40 hover:bg-surface-container dark:text-slate-100"
          >
            <span className="break-words">{question}</span>
            <span aria-hidden className="material-symbols-outlined text-[18px] text-on-surface-variant">
              subdirectory_arrow_right
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
