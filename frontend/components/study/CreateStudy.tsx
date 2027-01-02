"use client";

import { ReactNode, useState } from "react";

import Choice from "@/components/study/Choice";
import DocumentPicker from "@/components/study/DocumentPicker";
import { DocumentPreview, StudyRequest } from "@/lib/api";
import { DIFFICULTIES, KIND_ICONS, QUESTION_COUNTS } from "@/lib/study";
import { Language, useUi } from "@/lib/ui";

type CreateStudyProps = {
  /** Documents that are ready. */
  documents: DocumentPreview[];
  isCreating: boolean;
  onCreate: (request: StudyRequest) => void;
  onAddSource: () => void;
};

// Each language is written in itself, so that its readers recognise it.
const LANGUAGES: { value: Language; label: string }[] = [
  { value: "vi", label: "Tiếng Việt" },
  { value: "en", label: "English" },
];

/** One card for each thing that can be created. They share nothing, so each has its own choices. */
export default function CreateStudy(props: CreateStudyProps) {
  const { t } = useUi();
  const [questionCount, setQuestionCount] = useState<(typeof QUESTION_COUNTS)[number]>(10);
  const [difficulty, setDifficulty] = useState<(typeof DIFFICULTIES)[number]>("medium");

  return (
    <div className="flex flex-1 flex-col items-center overflow-y-auto p-4 sm:p-6">
      <div className="my-auto grid w-full max-w-6xl shrink-0 grid-cols-[repeat(auto-fit,minmax(min(100%,24rem),1fr))] gap-5">
        <SkillCard
          {...props}
          title={t("mindmapCreateTitle")}
          hint={t("mindmapCreateHint")}
          preview={<MindmapPreview />}
          languageTitle={t("mindmapLanguage")}
          button={t("mindmapCreate")}
          icon={KIND_ICONS.mindmap}
          onCreate={(shared) => props.onCreate({ kind: "mindmap", input: shared })}
        />
        <SkillCard
          {...props}
          title={t("quizCreateTitle")}
          hint={t("quizCreateHint")}
          preview={<QuizPreview />}
          languageTitle={t("quizLanguage")}
          button={t("quizCreate").replace("{count}", String(questionCount))}
          icon={KIND_ICONS.quiz}
          onCreate={(shared) =>
            props.onCreate({ kind: "quiz", input: { ...shared, question_count: questionCount, difficulty } })
          }
        >
          <div className="grid gap-5 sm:grid-cols-2 sm:gap-4">
            <Choice
              title={t("quizCount")}
              icon="format_list_numbered"
              options={QUESTION_COUNTS.map((value) => ({ value, label: String(value) }))}
              value={questionCount}
              onChange={setQuestionCount}
            />
            <Choice
              title={t("quizDifficulty")}
              icon="signal_cellular_alt"
              options={DIFFICULTIES.map((value) => ({ value, label: t(value) }))}
              value={difficulty}
              onChange={setDifficulty}
            />
          </div>
        </SkillCard>
      </div>
    </div>
  );
}

type SkillCardProps = Omit<CreateStudyProps, "onCreate"> & {
  title: string;
  hint: string;
  preview: ReactNode;
  languageTitle: string;
  button: string;
  icon: string;
  /** Choices that only this skill has. */
  children?: ReactNode;
  onCreate: (shared: { language: Language; document_ids: string[] | null }) => void;
};

function SkillCard({
  documents,
  isCreating,
  onAddSource,
  title,
  hint,
  preview,
  languageTitle,
  button,
  icon,
  children,
  onCreate,
}: SkillCardProps) {
  const { language: uiLanguage, t } = useUi();
  // Null until the user leaves something out, so that a new document is included as well.
  const [chosenIds, setChosenIds] = useState<ReadonlySet<string> | null>(null);
  const [chosenLanguage, setChosenLanguage] = useState<Language | null>(null);
  const language = chosenLanguage ?? uiLanguage;
  const chosen = documents.filter((document) => chosenIds === null || chosenIds.has(document.id));

  return (
    <section aria-label={title} className="flex flex-col overflow-hidden rounded-2xl bg-surface-container-lowest">
      <header className="flex items-center gap-5 bg-primary-container/50 px-5 py-5 sm:min-h-[8.25rem] sm:px-6">
        <div className="min-w-0 flex-1">
          <h1 className="font-headline text-xl font-extrabold text-on-surface">{title}</h1>
          <p className="mt-1.5 text-sm leading-relaxed text-on-surface-variant">{hint}</p>
        </div>
        {preview}
      </header>

      <div className="flex flex-1 flex-col gap-5 p-5 sm:p-6">
        {/* Takes the free room, so that the buttons of both cards are on one line */}
        <div className="flex-1">
          {documents.length > 0 ? (
            <DocumentPicker documents={documents} chosen={chosen} onChange={setChosenIds} />
          ) : (
            <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-outline px-4 py-6 text-center">
              <p className="text-sm text-on-surface-variant">{t("studyNoDocuments")}</p>
              <button
                type="button"
                onClick={onAddSource}
                className="flex min-h-10 items-center gap-2 rounded-xl px-4 text-sm font-bold text-primary transition-colors hover:bg-primary/10"
              >
                <span aria-hidden="true" className="material-symbols-outlined text-[18px]">note_add</span>
                {t("addSource")}
              </button>
            </div>
          )}
        </div>

        {children}
        <Choice title={languageTitle} icon="translate" options={LANGUAGES} value={language} onChange={setChosenLanguage} />

        <button
          type="button"
          onClick={() => onCreate({ language, document_ids: chosenIds && chosen.map((document) => document.id) })}
          disabled={chosen.length === 0 || isCreating}
          className="flex min-h-12 items-center justify-center gap-2 rounded-xl bg-primary px-5 text-sm font-bold text-on-primary transition-colors hover:bg-primary-dim disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span aria-hidden="true" className="material-symbols-outlined text-[18px]">{icon}</span>
          {button}
        </button>
      </div>
    </section>
  );
}

// Small drawings of what the user will get

const PREVIEW_STYLE = "hidden w-36 shrink-0 sm:block";

function Bar({ x, y, width, height, style }: { x: number; y: number; width: number; height: number; style: string }) {
  return <rect x={x} y={y} width={width} height={height} rx={height / 3} className={style} />;
}

function MindmapPreview() {
  return (
    <svg aria-hidden="true" viewBox="30 10 340 110" className={PREVIEW_STYLE}>
      {[30, 65, 100].map((y) => (
        <g key={y}>
          <path className="stroke-outline" fill="none" strokeWidth={1.5} d={`M110 65C140 65 140 ${y} 170 ${y}M250 ${y}C275 ${y} 275 ${y - 8} 300 ${y - 8}M250 ${y}C275 ${y} 275 ${y + 8} 300 ${y + 8}`} />
          <Bar x={170} y={y - 8} width={80} height={16} style="fill-sky-400 dark:fill-sky-600" />
          <Bar x={300} y={y - 14} width={60} height={12} style="fill-emerald-400 dark:fill-emerald-600" />
          <Bar x={300} y={y + 2} width={60} height={12} style="fill-emerald-400 dark:fill-emerald-600" />
        </g>
      ))}
      <Bar x={40} y={57} width={70} height={16} style="fill-primary dark:fill-inverse-primary" />
    </svg>
  );
}

function QuizPreview() {
  return (
    <svg aria-hidden="true" viewBox="30 10 340 110" className={PREVIEW_STYLE}>
      <Bar x={40} y={16} width={190} height={16} style="fill-primary dark:fill-inverse-primary" />
      {[92, 70, 64, 100].map((width, index) => {
        const [x, y] = [40 + 166 * (index % 2), 48 + 38 * (index >> 1)];
        const isRight = index === 1;
        return (
          <g key={index}>
            <rect
              x={x}
              y={y}
              width={154}
              height={28}
              rx={9}
              strokeWidth={1.5}
              className={isRight ? "fill-emerald-400 dark:fill-emerald-600" : "fill-surface-container-lowest stroke-outline"}
            />
            <circle cx={x + 16} cy={y + 14} r={7} className={isRight ? "fill-white" : "fill-sky-400 dark:fill-sky-600"} />
            {isRight && (
              <path d={`M${x + 12} ${y + 14}l3 3 5-6`} className="fill-none stroke-emerald-700" strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" />
            )}
            <Bar x={x + 32} y={y + 10} width={width} height={8} style={isRight ? "fill-white" : "fill-surface-container-highest"} />
          </g>
        );
      })}
    </svg>
  );
}
