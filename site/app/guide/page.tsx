import type { Metadata } from "next";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { PageLink } from "@/components/PageLink";
import { parseMarkdown, type Inline } from "@/lib/markdown";

export const metadata: Metadata = { title: "Guide" };

const Words = ({ content }: { content: Inline[] }) =>
  content.map((part, i) => {
    if (part.kind === "bold") return <strong key={i}>{part.text}</strong>;
    if (part.kind === "code") return <code key={i}>{part.text}</code>;
    if (part.kind === "link")
      return part.href.startsWith("/") ? <PageLink key={i} href={part.href as `/${string}`}>{part.text}</PageLink> : <a key={i} href={part.href}>{part.text}</a>;
    return part.text;
  });

export default function Guide() {
  const blocks = parseMarkdown(readFileSync(join(process.cwd(), "content", "guide.md"), "utf8"));
  return (
    <div className="wrap prose">
      {blocks.map((block, i) => {
        if (block.kind === "heading") {
          const Heading = `h${block.level}` as const;
          return <Heading key={i}><Words content={block.content} /></Heading>;
        }
        if (block.kind === "paragraph") return <p key={i}><Words content={block.content} /></p>;
        const List = block.ordered ? "ol" : "ul";
        return <List key={i}>{block.items.map((item, j) => <li key={j}><Words content={item} /></li>)}</List>;
      })}
    </div>
  );
}
