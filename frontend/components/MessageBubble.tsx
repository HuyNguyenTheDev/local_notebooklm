import AgentSteps from "@/components/AgentSteps";
import Markdown from "@/components/Markdown";
import StudyCard from "@/components/study/StudyCard";
import { ChatMessage, ChatSearchMode } from "@/lib/api";
import { hasCitations } from "@/lib/citations";
import { formatLocation } from "@/lib/documents";
import { useUi } from "@/lib/ui";

type MessageBubbleProps = {
  message: ChatMessage;
  workspaceId: string;
  onOpenStudy: (artifactId: string) => void;
  /** The answer is still on its way. */
  isLive?: boolean;
};

const SEARCH_MODES = {
  hybrid: "searchHybrid",
  vector: "searchVector",
  bm25: "searchBm25",
} as const satisfies Record<ChatSearchMode, string>;

export default function MessageBubble({ message, workspaceId, onOpenStudy, isLive = false }: MessageBubbleProps) {
  const { t } = useUi();
  const isUser = message.role === "user";
  const sources = !isUser ? message.sources ?? [] : [];
  const artifactId = message.steps?.find((step) => step.artifact_id)?.artifact_id;

  return (
    <div className={`flex items-end gap-2.5 animate-fadeIn ${isUser ? "flex-row-reverse" : "flex-row"}`}>
      {/* Avatar */}
      <div
        className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 shadow-sm ${
          isUser
            ? "bg-surface-container-high"
            : "bg-primary"
        }`}
      >
        {isUser ? (
          <span className="material-symbols-outlined text-on-surface-variant text-[16px]">person</span>
        ) : (
          <span
            className="material-symbols-outlined text-on-primary text-[16px]"
            style={{ fontVariationSettings: "'FILL' 1" }}
          >
            smart_toy
          </span>
        )}
      </div>

      {/* Bubble */}
      <div
        className={[
          "min-w-0 max-w-[78%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm",
          isUser
            ? "bg-primary text-on-primary rounded-br-sm"
            : "bg-surface-container-lowest text-on-surface border border-outline-variant rounded-bl-sm",
        ].join(" ")}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <>
            <AgentSteps steps={message.steps ?? []} isWorking={isLive && !message.content} />
            <Markdown text={message.content} sources={message.sources} />
            {artifactId && (
              <StudyCard
                workspaceId={workspaceId}
                artifactId={artifactId}
                onOpen={isLive ? undefined : () => onOpenStudy(artifactId)}
              />
            )}
          </>
        )}
        {sources.length > 0 && (
          <details className="mt-3 rounded-lg border border-outline-variant bg-surface-container-low">
            <summary className="cursor-pointer px-3 py-2 text-[11px] font-semibold text-on-surface-variant hover:text-primary">
              {/* The server sends only the cited ones, or all of them if the answer has no citations. */}
              {t(hasCitations(message.content) ? "citedSources" : "retrievedSources")}
              {/* Only known for answers of this visit. It is not saved with the message. */}
              {message.search_mode && ` · ${t(SEARCH_MODES[message.search_mode])}`} ({sources.length})
            </summary>
            <div className="space-y-2 border-t border-outline-variant px-3 py-2">
              {sources.map((source) => (
                <details
                  key={source.number}
                  className="rounded-md bg-surface-container-low p-2 text-[11px] leading-relaxed text-on-surface-variant"
                >
                  <summary className="cursor-pointer break-words font-semibold text-on-surface hover:text-primary">
                    [{source.number}] {source.filename} · {formatLocation(source, t)}
                  </summary>
                  <p className="mt-2 max-h-72 overflow-y-auto whitespace-pre-wrap break-words">{source.content}</p>
                </details>
              ))}
            </div>
          </details>
        )}
      </div>
    </div>
  );
}
