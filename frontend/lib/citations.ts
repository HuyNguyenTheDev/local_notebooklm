/** The part of a Markdown syntax tree that we need. */
type Node = { type: string; value?: string; url?: string; children?: Node[] };

const LINK_PREFIX = "#source-";
const CITATION = /\[\s*(c\d+(?:\s*[,;]\s*c\d+)*)\s*\]/gi;

/** Remark plugin: turn citations such as [c1] into links. Code blocks stay as they are. */
export function remarkCitations() {
  return (tree: Node) => replaceIn(tree);
}

/** The number of the source if this link was made by the plugin above. */
export function citationNumber(href: string | undefined): number | null {
  return href?.startsWith(LINK_PREFIX) ? Number(href.slice(LINK_PREFIX.length)) : null;
}

export function hasCitations(text: string): boolean {
  return text.search(CITATION) !== -1;
}

/** The answer as plain Markdown. The codes mean nothing outside of this app. */
export function removeCitations(text: string): string {
  return text.replace(new RegExp(`[ \\t]*(?:${CITATION.source})+`, "gi"), "");
}

/** While an answer streams in, it can end in the middle of a citation. */
export function hideUnfinishedCitation(text: string): string {
  return text.replace(/\[[c\d,; ]*$/i, "");
}

function replaceIn(node: Node): void {
  node.children = node.children?.flatMap((child) => {
    if (child.type === "text") return splitText(child.value ?? "");
    replaceIn(child);
    return [child];
  });
}

function splitText(text: string): Node[] {
  const nodes: Node[] = [];
  let end = 0;
  for (const match of text.matchAll(CITATION)) {
    nodes.push({ type: "text", value: text.slice(end, match.index) });
    for (const number of match[1].match(/\d+/g) ?? []) {
      nodes.push({ type: "link", url: LINK_PREFIX + number, children: [{ type: "text", value: number }] });
    }
    end = match.index + match[0].length;
  }
  nodes.push({ type: "text", value: text.slice(end) });
  return nodes;
}
