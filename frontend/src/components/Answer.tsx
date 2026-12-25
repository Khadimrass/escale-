import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { shortDate } from "../lib/format";
import { parseBlocks, plainText } from "../lib/markdown";
import type { AssistantMessage, Source, Step, Widget } from "../lib/types";
import { Stamp } from "./Brand";
import { BudgetCard, Checklist, FlightCard, Followups } from "./Cards";
import { Icon, Spinner, SwapIcon } from "./Icon";
import { BlockView } from "./Markdown";

function find<K extends Widget["kind"]>(widgets: Widget[], kind: K) {
  return widgets.find((w) => w.kind === kind) as Extract<Widget, { kind: K }> | undefined;
}

function Trace({ steps, streaming }: { steps: Step[]; streaming: boolean }) {
  if (!steps.length) return null;
  const done = steps.filter((s) => s.status !== "running").length;
  return (
    <details open className="rounded-[14px] bg-mint px-4 py-3">
      <summary className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-soft">
        <Icon name="tool" size={16} />
        {streaming && done < steps.length ? `Je vérifie… ${done}/${steps.length}` : `Ce que j'ai vérifié · ${steps.length} étape${steps.length > 1 ? "s" : ""}`}
      </summary>
      <ul className="mt-3 mb-0 flex list-none flex-col gap-2 p-0 text-sm text-ink" aria-live="polite">
        {steps.map((s) => (
          <li key={s.id} className="flex items-start gap-2">
            <span className={`mt-0.5 flex ${s.status === "error" ? "text-violet" : s.status === "done" ? "text-green" : "text-petrol"}`}>
              {s.status === "running" ? <Spinner /> : <Icon name={s.status === "error" ? "alert" : "check"} size={16} stroke={2.2} />}
            </span>
            <span>
              {s.label}
              {s.summary && <span className="block text-[13px] text-soft">{s.summary}</span>}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

function SourceList({ sources, anchor }: { sources: Source[]; anchor: string }) {
  if (!sources.length) return null;
  return (
    <section aria-label="Sources">
      <h3 className="mt-0 mb-1 text-sm text-soft">Sources</h3>
      <ol className="m-0 list-none p-0">
        {sources.map((s) => {
          const host = s.url.split("//")[1]?.split("/")[0].replace(/^www\./, "");
          return (
            <li key={s.n} id={`${anchor}-${s.n}`} className="grid scroll-mt-6 grid-cols-[28px_minmax(0,1fr)] gap-3 border-t border-line py-3">
              <span className="font-mono text-[13px] font-semibold text-petrol">[{s.n}]</span>
              <span className="min-w-0">
                <a href={s.url} target="_blank" rel="noreferrer" className="text-[14.5px] font-semibold break-words">
                  {s.title}
                </a>
                <span className="block text-[13px] text-soft">
                  {host} · {s.kind}
                  {s.read_on ? ` · lu le ${shortDate(s.read_on)}` : ""}
                </span>
              </span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function Actions({ m, printable }: { m: AssistantMessage; printable: boolean }) {
  const [note, setNote] = useState("");
  const [copied, setCopied] = useState(false);
  const [verdict, setVerdict] = useState<"" | "useful" | "error">("");
  const btn = "flex size-10 items-center justify-center rounded-[10px] border border-line bg-card text-soft hover:text-ink aria-pressed:border-petrol aria-pressed:bg-mint aria-pressed:text-petrol";

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(timer);
  }, [copied]);

  const copy = async () => {
    const refs = m.sources.map((s) => `[${s.n}] ${s.title} : ${s.url}`).join("\n");
    try {
      await navigator.clipboard.writeText(`${plainText(m.text)}\n\nSources :\n${refs}`);
      setCopied(true);
      setNote("Réponse copiée.");
    } catch {
      setNote("La copie n'a pas marché.");
    }
  };

  const send = async (v: "useful" | "error") => {
    setVerdict(v); // réaction immédiate, corrigée si l'envoi échoue
    try {
      const r = await api.feedback({ verdict: v, question: m.question, answer: m.text });
      if (!r.ok) throw new Error(String(r.status));
      setNote(v === "useful" ? "Merci !" : "Merci, l'erreur est signalée.");
    } catch {
      setVerdict("");
      setNote("Ton avis n'a pas pu être envoyé. Réessaie.");
    }
  };

  return (
    <div className="no-print flex flex-wrap items-center gap-2">
      <button type="button" className={btn} aria-label="Copier la réponse" onClick={copy}>
        <SwapIcon from="copy" to="check" on={copied} size={18} />
      </button>
      <button type="button" className={btn} aria-label="Réponse utile" aria-pressed={verdict === "useful"} onClick={() => send("useful")}>
        <Icon name="check" size={18} />
      </button>
      <button type="button" className={btn} aria-label="Signaler une erreur" aria-pressed={verdict === "error"} onClick={() => send("error")}>
        <Icon name="alert" size={18} />
      </button>
      {printable && (
        <button type="button" onClick={() => window.print()} className="inline-flex min-h-10 items-center gap-2 rounded-xl border-[1.5px] border-line bg-card px-4 text-sm font-semibold text-ink">
          <Icon name="print" size={18} /> Exporter en PDF
        </button>
      )}
      <span className="text-[13px] text-soft" aria-live="polite">
        {note}
      </span>
    </div>
  );
}

export function Answer({ m, anchor, onAsk, onRetry, busy }: { m: AssistantMessage; anchor: string; onAsk: (q: string) => void; onRetry: () => void; busy: boolean }) {
  const blocks = useMemo(() => parseBlocks(m.text), [m.text]);
  const streaming = m.status === "streaming";
  const stamp = find(m.widgets, "stamp");
  const flight = find(m.widgets, "flight");
  const budget = find(m.widgets, "budget");
  const checklist = find(m.widgets, "checklist");
  const followups = find(m.widgets, "followups");
  const flightRef = flight ? m.sources.find((s) => s.ref === flight.data.source)?.n : undefined;
  const [first, ...rest] = blocks;
  const lastIndex = blocks.length - 1;

  return (
    <article aria-label="Réponse d'Escale" aria-busy={streaming} className="flex flex-col gap-4 rounded-[20px] border border-line bg-mint-lt px-4 py-6 sm:px-6">
      <Trace steps={m.steps} streaming={streaming} />
      {streaming && !m.text && !m.steps.length && (
        <p className="m-0 flex items-center gap-2 text-soft">
          <Spinner /> Je lis ta question…
        </p>
      )}
      {first && stamp ? (
        <div className="flex flex-wrap items-center gap-6">
          <Stamp {...stamp.data} />
          <BlockView block={first} anchor={anchor} className="flex-[1_1_320px] text-[17px] leading-[1.55]" caret={streaming && lastIndex === 0} />
        </div>
      ) : (
        first && <BlockView block={first} anchor={anchor} className="text-[17px] leading-[1.55]" caret={streaming && lastIndex === 0} />
      )}
      {rest.map((b, i) => (
        <BlockView key={i} block={b} anchor={anchor} className="text-base" caret={streaming && i + 1 === lastIndex} />
      ))}
      {flight && <FlightCard f={flight.data} anchor={anchor} refNumber={flightRef} />}
      {(budget || checklist) && (
        <div className={`grid gap-4 ${budget && checklist ? "md:grid-cols-2" : ""}`}>
          {budget && <BudgetCard b={budget.data} />}
          {checklist && <Checklist items={checklist.data.items} />}
        </div>
      )}
      {m.status === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-[14px] border border-[#d9c9ef] bg-card px-4 py-3 text-[15px]">
          <span className="flex text-violet">
            <Icon name="alert" size={18} />
          </span>
          <span className="flex-1">{m.error ?? "La réponse n'a pas pu aboutir."}</span>
          <button type="button" onClick={onRetry} disabled={busy} className="min-h-10 rounded-xl bg-petrol px-4 text-sm font-semibold text-white disabled:opacity-60">
            Réessayer
          </button>
        </div>
      )}
      {followups && m.status === "done" && <Followups questions={followups.data.questions} onAsk={onAsk} disabled={busy} />}
      <SourceList sources={m.sources} anchor={anchor} />
      {m.status === "done" && <Actions m={m} printable={Boolean(flight || budget)} />}
    </article>
  );
}
