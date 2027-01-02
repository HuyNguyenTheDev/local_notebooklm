import { Step } from "@/lib/api";
import { useUi } from "@/lib/ui";

const STEPS = {
  recalling: { icon: "history", label: "stepRecalling" },
  thinking: { icon: "psychology", label: "stepThinking" },
  searching: { icon: "search", label: "stepSearching" },
  listing: { icon: "list_alt", label: "stepListing" },
  reading: { icon: "menu_book", label: "stepReading" },
  creating: { icon: "account_tree", label: "mindmapCreate" },
  checking: { icon: "account_tree", label: "stepChecking" },
} as const satisfies Record<Step["kind"], { icon: string; label: string }>;

type AgentStepsProps = {
  steps: Step[];
  /** The AI has not started to write the answer yet. */
  isWorking: boolean;
};

/** What the AI did before it answered: its thoughts, searches and readings. */
export default function AgentSteps({ steps, isWorking }: AgentStepsProps) {
  const { t } = useUi();
  const last = steps.at(-1);
  // A search or a reading shows its own progress. In between, the model is thinking.
  const isThinking = isWorking && (!last || last.kind === "thinking" || last.count !== null);

  if (steps.length === 0) return isThinking ? <Pending text={t("stepPending")} /> : null;
  return (
    // Closes by itself when the answer starts. After that it only moves when the user clicks it.
    <details open={isWorking} className="mb-3 text-xs text-on-surface-variant">
      <summary className="fold-title cursor-pointer text-xs font-semibold hover:text-primary">
        {t("stepsTitle")} ({steps.length})
      </summary>
      <ol className="mt-2 space-y-2 border-l-2 border-outline-variant pl-3">
        {steps.map((step, index) => (
          <li key={index} className="flex items-start gap-2 animate-fadeIn">
            <span aria-hidden className="material-symbols-outlined shrink-0 text-[16px] text-primary">
              {STEPS[step.kind].icon}
            </span>
            <div className="min-w-0 break-words leading-relaxed">
              <span className="font-semibold text-on-surface">{t(STEPS[step.kind].label)}</span>
              {step.text && (step.kind === "thinking" ? (
                <p className="max-h-40 overflow-y-auto whitespace-pre-wrap italic">{step.text}</p>
              ) : (
                <span>: {step.text}</span>
              ))}
              {step.count !== null && <p className="text-xs opacity-80">{describeResult(step, t)}</p>}
              {isWorking && step === last && !isThinking && <> <Dots /></>}
            </div>
          </li>
        ))}
        {isThinking && (
          <li>
            <Pending text={t("stepPending")} />
          </li>
        )}
      </ol>
    </details>
  );
}

function describeResult(step: Step, t: (key: string) => string): string {
  const count = step.count ?? 0;
  if (count === 0) return t("stepNothing");
  if (step.kind === "creating" && !step.artifact_id) return t("stepNotCreated");
  if (step.kind === "creating" && !step.is_new) return t("stepAlreadyThere");
  if (step.kind === "checking") return `${t("stepMindmaps")}: ${count}`;
  if (step.kind === "listing" || step.kind === "creating") return `${t("stepDocuments")}: ${count}`;
  if (step.kind === "reading" && step.start !== null) {
    return `${t("stepPassages")} ${step.start}–${step.start + count - 1} / ${step.total}`;
  }
  const label = step.kind === "recalling" ? "stepPassageCount" : "stepPassagesFound";
  return `${t(label)}: ${count} · ${step.filenames.join(", ")}`;
}

function Pending({ text }: { text: string }) {
  return (
    <span className="flex items-center gap-2 text-xs text-on-surface-variant">
      <Dots />
      {text}
    </span>
  );
}

function Dots() {
  return (
    <span aria-hidden className="inline-flex items-center gap-1">
      {[0, 150, 300].map((delay) => (
        <span
          key={delay}
          className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary"
          style={{ animationDelay: `${delay}ms` }}
        />
      ))}
    </span>
  );
}
