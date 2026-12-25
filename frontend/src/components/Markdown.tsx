import type { ReactNode } from "react";
import type { Block, Inline } from "../lib/markdown";

export function Cite({ n, anchor }: { n: number; anchor: string }) {
  return (
    <a
      href={`#${anchor}-${n}`}
      aria-label={`Source ${n}`}
      className="mx-px inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-cite px-1.25 align-[1px] font-mono text-xs font-semibold text-petrol no-underline"
    >
      {n}
    </a>
  );
}

export function InlineText({ parts, anchor }: { parts: Inline[]; anchor: string }): ReactNode {
  const out: ReactNode[] = [];
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    if (p.kind === "cite") {
      // Les citations et la ponctuation qui les suit restent sur la même ligne.
      const group: ReactNode[] = [];
      while (i < parts.length && parts[i].kind === "cite") {
        const c = parts[i] as Extract<Inline, { kind: "cite" }>;
        group.push(<Cite key={i} n={c.n} anchor={anchor} />);
        i++;
      }
      const next = parts[i];
      if (next?.kind === "text") {
        const punct = next.text.match(/^[.,;:!?)»]+/)?.[0] ?? "";
        if (punct) group.push(<span key="p">{punct}</span>);
        if (next.text.length > punct.length) out.push(<span key={`g${i}`} className="whitespace-nowrap">{group}</span>, <span key={i}>{next.text.slice(punct.length)}</span>);
        else out.push(<span key={`g${i}`} className="whitespace-nowrap">{group}</span>);
      } else {
        out.push(<span key={`g${i}`} className="whitespace-nowrap">{group}</span>);
        i--;
      }
      continue;
    }
    if (p.kind === "bold") out.push(<strong key={i}>{p.text}</strong>);
    else if (p.kind === "italic") out.push(<em key={i}>{p.text}</em>);
    else out.push(<span key={i}>{p.text}</span>);
  }
  return out;
}

export function BlockView({ block, anchor, className = "", caret = false }: { block: Block; anchor: string; className?: string; caret?: boolean }) {
  const c = caret ? " caret" : "";
  if (block.kind === "p")
    return (
      <p className={`m-0 leading-[1.6] ${className}${c}`}>
        <InlineText parts={block.inline} anchor={anchor} />
      </p>
    );
  const Tag = block.kind;
  return (
    <Tag className={`m-0 flex flex-col gap-2 pl-5.25 leading-[1.55] ${block.kind === "ul" ? "list-disc" : "list-decimal"} ${className}${c}`}>
      {block.items.map((item, i) => (
        <li key={i}>
          <InlineText parts={item} anchor={anchor} />
        </li>
      ))}
    </Tag>
  );
}
