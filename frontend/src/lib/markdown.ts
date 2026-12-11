/** Mini-Markdown des réponses : paragraphes, listes, **gras**, *italique* et citations [n]. Pas de HTML brut. */

export type Inline = { kind: "text"; text: string } | { kind: "bold"; text: string } | { kind: "italic"; text: string } | { kind: "cite"; n: number };
export type Block = { kind: "p"; inline: Inline[] } | { kind: "ul" | "ol"; items: Inline[][] };

const TOKEN = /(\*\*[^*]+\*\*|\[\d+\]|(?<![*\w])\*[^*\s][^*]*\*(?!\w))/g;

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const m of text.matchAll(TOKEN)) {
    if (m.index > last) out.push({ kind: "text", text: text.slice(last, m.index) });
    const t = m[0];
    if (t.startsWith("**")) out.push({ kind: "bold", text: t.slice(2, -2) });
    else if (t.startsWith("[")) out.push({ kind: "cite", n: Number(t.slice(1, -1)) });
    else out.push({ kind: "italic", text: t.slice(1, -1) });
    last = m.index + t.length;
  }
  if (last < text.length) out.push({ kind: "text", text: text.slice(last) });
  return out;
}

export function parseBlocks(md: string): Block[] {
  const blocks: Block[] = [];
  for (const chunk of md.split(/\n\s*\n/)) {
    const lines = chunk.split("\n").map((l) => l.trimEnd()).filter((l) => l.trim());
    if (!lines.length) continue;
    let para: string[] = [];
    let list: { kind: "ul" | "ol"; items: Inline[][] } | null = null;
    const flushPara = () => {
      if (para.length) blocks.push({ kind: "p", inline: parseInline(para.join(" ")) });
      para = [];
    };
    for (const line of lines) {
      const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
      const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
      if (bullet || numbered) {
        flushPara();
        const kind = bullet ? "ul" : "ol";
        if (!list || list.kind !== kind) {
          list = { kind, items: [] };
          blocks.push(list);
        }
        list.items.push(parseInline((bullet ?? numbered)![1]));
      } else if (list && /^\s{2,}/.test(line)) {
        list.items[list.items.length - 1].push({ kind: "text", text: ` ${line.trim()}` });
      } else {
        list = null;
        para.push(line.trim());
      }
    }
    flushPara();
  }
  return blocks;
}

export function plainText(md: string): string {
  return md.replace(/\*\*([^*]+)\*\*/g, "$1").replace(/\[(\d+)\]/g, " [$1]");
}
