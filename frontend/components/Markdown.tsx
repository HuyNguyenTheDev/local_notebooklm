import { createContext, memo, useContext } from "react";
import ReactMarkdown, { Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import Citation, { CITATION_STYLE } from "@/components/Citation";
import { Source } from "@/lib/api";
import { citationNumber, hideUnfinishedCitation, remarkCitations } from "@/lib/citations";

/** The sources of the answer being shown. Undefined while the answer is still being written. */
const SourcesContext = createContext<Source[] | undefined>(undefined);

function NumberedCitation({ number }: { number: number }) {
  const sources = useContext(SourcesContext);
  if (!sources) return <span className={CITATION_STYLE}>{number}</span>;
  // No source: the model made the number up, or the document was deleted.
  const source = sources.find((item) => item.number === number);
  return source ? <Citation source={source} /> : null;
}

const COMPONENTS: Components = {
  p: ({ children }) => <p className="my-2">{children}</p>,
  h1: ({ children }) => <h3 className="mb-1.5 mt-4 text-base font-bold">{children}</h3>,
  h2: ({ children }) => <h3 className="mb-1.5 mt-4 text-base font-bold">{children}</h3>,
  h3: ({ children }) => <h4 className="mb-1 mt-3 font-bold">{children}</h4>,
  h4: ({ children }) => <h5 className="mb-1 mt-3 font-semibold">{children}</h5>,
  ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children, start }) => (
    <ol start={start} className="my-2 list-decimal space-y-1 pl-5">
      {children}
    </ol>
  ),
  a: ({ children, href }) => {
    const number = citationNumber(href);
    if (number !== null) return <NumberedCitation number={number} />;
    return (
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="text-primary underline dark:text-indigo-300"
      >
        {children}
      </a>
    );
  },
  blockquote: ({ children }) => (
    <blockquote className="my-2 border-l-4 border-primary/30 pl-3 opacity-80">{children}</blockquote>
  ),
  hr: () => <hr className="my-3 border-outline-variant/30" />,
  pre: ({ children }) => (
    <pre className="my-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100 [&>code]:bg-transparent [&>code]:p-0">
      {children}
    </pre>
  ),
  code: ({ children }) => (
    <code className="rounded bg-slate-500/15 px-1 py-0.5 font-mono text-[0.9em]">{children}</code>
  ),
  table: ({ children }) => (
    <div className="my-2 overflow-x-auto">
      <table className="w-full border-collapse text-left text-xs">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-outline-variant/40 bg-slate-500/10 px-2 py-1.5 font-semibold">
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="border border-outline-variant/40 px-2 py-1.5 align-top">{children}</td>
  ),
};

/**
 * Show Markdown written by the AI model.
 *
 * Raw HTML in the text is never rendered. Images are blocked too: a malicious document could
 * make the model add an image whose address sends private text to another server.
 */
function Markdown({ text, sources }: { text: string; sources?: Source[] }) {
  return (
    <SourcesContext.Provider value={sources}>
      <div className="break-words [&>:first-child]:mt-0 [&>:last-child]:mb-0">
        <ReactMarkdown
          remarkPlugins={[remarkGfm, remarkCitations]}
          disallowedElements={["img"]}
          components={COMPONENTS}
        >
          {sources ? text : hideUnfinishedCitation(text)}
        </ReactMarkdown>
      </div>
    </SourcesContext.Provider>
  );
}

// While an answer streams in, the finished messages above it do not need to be parsed again.
export default memo(Markdown);
