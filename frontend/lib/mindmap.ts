import { MindmapContent, MindmapNode } from "@/lib/api";

/**
 * Where to draw the boxes of a mind map. Every level has its own column, and the text is divided
 * into lines here, so the page and the PNG image look the same.
 */

export type BoxKind = "root" | "branch" | "group" | "idea";

export type Box = {
  /** The place in the tree, such as "0.2.1". The root is "0". */
  id: string;
  kind: BoxKind;
  title: string;
  lines: string[];
  /** The titles of the boxes above, without the root. */
  path: string[];
  /** The sources of this box and of everything below it. */
  passageIds: string[];
  childCount: number;
  isOpen: boolean;
  parent: Box | null;
  x: number;
  y: number;
  width: number;
  height: number;
};

export type MindmapLayout = { boxes: Box[]; width: number; height: number };

export const ROOT_ID = "0";
export const FONT_SIZE = 13;
export const LINE_HEIGHT = 18;
export const PADDING = { x: 12, y: 9 };
export const TOGGLE_GAP = 4; // Between a box and the button that opens it

const COLUMNS = [
  { x: 0, width: 190 },
  { x: 250, width: 210 },
  { x: 522, width: 240 },
  { x: 824, width: 250 },
];
const ROW_GAP = 10;
const FONT_WEIGHT: Record<BoxKind, number> = { root: 700, branch: 600, group: 600, idea: 500 };

function font(kind: BoxKind): string {
  return `${FONT_WEIGHT[kind]} ${FONT_SIZE}px Inter, sans-serif`;
}

/** Without the font, the text would be measured with the wrong letters. */
export async function loadFonts(text: string): Promise<void> {
  const kinds = Object.keys(FONT_WEIGHT) as BoxKind[];
  await Promise.allSettled(kinds.map((kind) => document.fonts.load(font(kind), text)));
}

export function layOut(mindmap: MindmapContent, openIds: ReadonlySet<string>): MindmapLayout {
  const context = document.createElement("canvas").getContext("2d");
  const boxes: Box[] = [];

  /** Place a box and everything below it, starting at `top`. Return it and where it ends. */
  const place = (node: MindmapNode, id: string, level: number, parent: Box | null, top: number): { box: Box; bottom: number } => {
    const column = COLUMNS[level];
    const kind = level === 0 ? "root" : level === 1 ? "branch" : node.children.length > 0 ? "group" : "idea";
    const lines = wrap(node.title, column.width - 2 * PADDING.x, (text) => {
      if (!context) return text.length * 7;
      context.font = font(kind);
      return context.measureText(text).width;
    });
    const box: Box = {
      id,
      kind,
      title: node.title,
      lines,
      path: parent && parent.id !== ROOT_ID ? [...parent.path, parent.title] : [],
      passageIds: collectPassages(node),
      childCount: node.children.length,
      isOpen: node.children.length > 0 && openIds.has(id),
      parent,
      x: column.x,
      y: top,
      width: column.width,
      height: lines.length * LINE_HEIGHT + 2 * PADDING.y,
    };
    boxes.push(box);
    if (!box.isOpen) return { box, bottom: top + box.height };

    const firstBelow = boxes.length;
    const children: Box[] = [];
    let bottom = top - ROW_GAP;
    node.children.forEach((child, index) => {
      const placed = place(child, `${id}.${index}`, level + 1, box, bottom + ROW_GAP);
      children.push(placed.box);
      bottom = placed.bottom;
    });
    // A box stands next to the middle of its children. If it is the taller one, they move down.
    box.y = (middle(children[0]) + middle(children[children.length - 1]) - box.height) / 2;
    const missing = top - box.y;
    if (missing > 0) {
      box.y = top;
      for (const below of boxes.slice(firstBelow)) below.y += missing;
      bottom += missing;
    }
    return { box, bottom: Math.max(bottom, box.y + box.height) };
  };

  const root = { title: mindmap.title, passage_ids: [], children: mindmap.branches };
  const { bottom } = place(root, ROOT_ID, 0, null, 0);
  return { boxes, width: Math.max(...boxes.map((box) => box.x + box.width)), height: bottom };
}

/** The boxes that can be opened, apart from the root. */
export function listParents(mindmap: MindmapContent): string[] {
  const ids: string[] = [];
  const visit = (nodes: MindmapNode[], parentId: string) =>
    nodes.forEach((node, index) => {
      if (node.children.length === 0) return;
      ids.push(`${parentId}.${index}`);
      visit(node.children, `${parentId}.${index}`);
    });
  visit(mindmap.branches, ROOT_ID);
  return ids;
}

/** The line from a box to the one it belongs to, as an SVG path. */
export function connect(box: Box, parent: Box): string {
  const start = { x: parent.x + parent.width, y: middle(parent) };
  const bend = (start.x + box.x) / 2;
  return `M${start.x} ${start.y}C${bend} ${start.y} ${bend} ${middle(box)} ${box.x} ${middle(box)}`;
}

export function middle(box: Box): number {
  return box.y + box.height / 2;
}

function collectPassages(node: MindmapNode): string[] {
  return [...new Set([...node.passage_ids, ...node.children.flatMap(collectPassages)])];
}

function wrap(text: string, maxWidth: number, measure: (text: string) => number): string[] {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(" ")) {
    const longer = line ? `${line} ${word}` : word;
    if (measure(longer) <= maxWidth) {
      line = longer;
      continue;
    }
    if (line) lines.push(line);
    line = "";
    // A word that is too long for one line, such as a link, is cut.
    for (const letter of word) {
      if (line && measure(line + letter) > maxWidth) {
        lines.push(line);
        line = "";
      }
      line += letter;
    }
  }
  return [...lines, line];
}

// The PNG image. It is always light, because people put it into documents and print it.

const IMAGE_COLORS: Record<BoxKind, { box: string; text: string }> = {
  root: { box: "#d2d0ff", text: "#2a13c5" },
  branch: { box: "#d3e4fe", text: "#314055" },
  group: { box: "#cdeee2", text: "#0b4a3a" },
  idea: { box: "#eef4f1", text: "#0b4a3a" },
};
const IMAGE_MARGIN = 32;
const MAX_IMAGE_SIDE = 16000; // Browsers return an empty image if it is larger

/** Save the boxes that are open as a PNG image. */
export async function downloadImage({ boxes, width, height }: MindmapLayout, title: string): Promise<void> {
  const fullWidth = width + 2 * IMAGE_MARGIN;
  const fullHeight = height + 2 * IMAGE_MARGIN;
  const scale = Math.min(2, MAX_IMAGE_SIDE / fullWidth, MAX_IMAGE_SIDE / fullHeight);
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(fullWidth * scale);
  canvas.height = Math.round(fullHeight * scale);
  const context = canvas.getContext("2d");
  if (!context) throw new Error("This browser cannot draw the image");

  context.scale(scale, scale);
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, fullWidth, fullHeight);
  context.translate(IMAGE_MARGIN, IMAGE_MARGIN);
  context.strokeStyle = "#a9b9d6";
  context.lineWidth = 1.5;
  for (const box of boxes) {
    if (box.parent) context.stroke(new Path2D(connect(box, box.parent)));
  }
  context.textBaseline = "middle";
  for (const box of boxes) {
    const colors = IMAGE_COLORS[box.kind];
    context.fillStyle = colors.box;
    context.beginPath();
    context.roundRect(box.x, box.y, box.width, box.height, 10);
    context.fill();
    context.fillStyle = colors.text;
    context.font = font(box.kind);
    box.lines.forEach((line, index) =>
      context.fillText(line, box.x + PADDING.x, box.y + PADDING.y + (index + 0.5) * LINE_HEIGHT),
    );
  }

  const image = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!image) throw new Error("This browser cannot save the image");
  const url = URL.createObjectURL(image);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${title.replace(/[\\/:*?"<>|]+/g, " ").trim() || "mindmap"}.png`;
  link.click();
  URL.revokeObjectURL(url);
}
