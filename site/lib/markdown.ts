/** The small part of Markdown the guide uses: headings, paragraphs, lists, bold, code and links. */
export type Inline = { kind: "text" | "bold" | "code"; text: string } | { kind: "link"; text: string; href: string };
export type Block =
  | { kind: "heading"; level: 1 | 2 | 3; content: Inline[] }
  | { kind: "paragraph"; content: Inline[] }
  | { kind: "list"; ordered: boolean; items: Inline[][] };

const INLINE = /\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\(((?:https:\/\/|\/|#)[^)\s]*)\)/g;
const ITEM = /^(?:[-*]|(\d+)\.) +/;

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  let from = 0;
  for (const m of text.matchAll(INLINE)) {
    if (m.index > from) out.push({ kind: "text", text: text.slice(from, m.index) });
    if (m[1] !== undefined) out.push({ kind: "bold", text: m[1] });
    else if (m[2] !== undefined) out.push({ kind: "code", text: m[2] });
    else out.push({ kind: "link", text: m[3], href: m[4] });
    from = m.index + m[0].length;
  }
  if (from < text.length) out.push({ kind: "text", text: text.slice(from) });
  return out;
}

/** Blocks are separated by blank lines; a list item may run over several lines. */
export function parseMarkdown(source: string): Block[] {
  return source
    .replaceAll("\r\n", "\n")
    .split(/\n\s*\n/)
    .map((block) => block.trim())
    .filter(Boolean)
    .map((block): Block => {
      const heading = /^(#{1,3}) +(.+)$/.exec(block);
      if (heading) return { kind: "heading", level: heading[1].length as 1 | 2 | 3, content: parseInline(heading[2]) };
      const first = ITEM.exec(block);
      if (!first) return { kind: "paragraph", content: parseInline(block.replace(/\s*\n\s*/g, " ")) };
      const items: string[] = [];
      for (const line of block.split("\n")) {
        if (ITEM.test(line)) items.push(line.replace(ITEM, ""));
        else items[items.length - 1] += ` ${line.trim()}`;
      }
      return { kind: "list", ordered: first[1] !== undefined, items: items.map(parseInline) };
    });
}
