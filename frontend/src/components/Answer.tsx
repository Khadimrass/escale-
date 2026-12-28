import { useMemo, useState } from "react";
import { api } from "../lib/api";
import { shortDate } from "../lib/format";
import { parseBlocks, plainText } from "../lib/markdown";
import type { AssistantMessage, Source, Step, Widget } from "../lib/types";
import { Stamp } from "./Brand";
import { usePhase } from "../lib/usePhase";
import { ActionButton, DrawnCheck } from "./ActionButton";
import { BudgetCard, Checklist, FlightCard, Followups } from "./Cards";
import { Icon, Spinner } from "./Icon";
import { BlockView } from "./Markdown";
import { t } from "../lib/langue";

function find<K extends Widget["kind"]>(widgets: Widget[], kind: K) {
  return widgets.find((w) => w.kind === kind) as Extract<Widget, { kind: K }> | undefined;
}

function Trace({ steps, streaming }: { steps: Step[]; streaming: boolean }) {
  if (!steps.length) return null;
  const done = steps.filter((s) => s.status !== "running").length;
  return (
    <details open className="rounded-[14px] bg-mint px-5.25 py-3.25">
      <summary className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-soft">
        <Icon name="tool" size={16} />
        {streaming && done < steps.length ? t(`Je vérifie… ${done}/${steps.length}`, `Checking… ${done}/${steps.length}`) : t(`Ce que j'ai vérifié · ${steps.length} étape${steps.length > 1 ? "s" : ""}`, `What I checked · ${steps.length} step${steps.length > 1 ? "s" : ""}`)}
      </summary>
      <ul className="mt-3.25 mb-0 flex list-none flex-col gap-2 p-0 text-sm text-ink" aria-live="polite">
        {steps.map((s) => (
          <li key={s.id} className="flex items-start gap-2">
            <span className={`mt-0.75 flex ${s.status === "error" ? "text-violet" : s.status === "done" ? "text-green" : "text-petrol"}`}>
              {s.status === "running" ? <Spinner /> : s.status === "error" ? <Icon name="alert" size={16} stroke={2.2} /> : <DrawnCheck size={16} />}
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
      <h3 className="mt-0 mb-1.25 text-sm text-soft">Sources</h3>
      <ol className="m-0 list-none p-0">
        {sources.map((s) => {
          const host = s.url.split("//")[1]?.split("/")[0].replace(/^www\./, "");
          return (
            <li key={s.n} id={`${anchor}-${s.n}`} className="grid scroll-mt-6 grid-cols-[28px_minmax(0,1fr)] gap-3.25 border-t border-line py-3.25">
              <span className="font-mono text-[13px] font-semibold text-petrol">[{s.n}]</span>
              <span className="min-w-0">
                <a href={s.url} target="_blank" rel="noreferrer" className="text-[14.5px] font-semibold break-words">
                  {s.title}
                </a>
                <span className="block text-[13px] text-soft">
                  {host} · {s.kind}
                  {s.read_on ? t(` · lu le ${shortDate(s.read_on)}`, ` · read on ${shortDate(s.read_on)}`) : ""}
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
  const [phase, run] = usePhase(2000);
  const [verdict, setVerdict] = useState<"" | "useful" | "error">("");
  const btn = "act inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-xl border-[1.5px] border-line bg-card px-3.25 text-sm font-semibold text-ink hover:border-ink";

  const copy = async () => {
    const refs = m.sources.map((s) => `[${s.n}] ${s.title}${t(" : ", ": ")}${s.url}`).join("\n");
    try {
      await run(() => navigator.clipboard.writeText(`${plainText(m.text)}\n\nSources${t(" :", ":")}\n${refs}`));
      setNote(t("Réponse copiée.", "Answer copied."));
    } catch {
      setNote(t("La copie n'a pas marché.", "Copying did not work."));
    }
  };

  const send = async (v: "useful" | "error") => {
    setVerdict(v); // réaction immédiate, corrigée si l'envoi échoue
    try {
      const r = await api.feedback({ verdict: v, question: m.question, answer: m.text });
      if (!r.ok) throw new Error(String(r.status));
      setNote(v === "useful" ? t("Merci, c'est noté", "Thank you, noted") : t("Merci, l'erreur est signalée.", "Thank you, the error is reported."));
    } catch {
      setVerdict("");
      setNote(t("Ton avis n'a pas pu être envoyé. Réessaie.", "Your feedback could not be sent. Try again."));
    }
  };

  return (
    <div className="no-print flex flex-wrap items-center gap-2">
      <ActionButton type="button" phase={phase} busy={t("Copie…", "Copying…")} done={t("Copié", "Copied")} className={btn} title={t("Copier la réponse", "Copy the answer")} onClick={() => void copy()}>
        <Icon name="copy" size={18} /> {t("Copier", "Copy")}
      </ActionButton>
      <button type="button" className={`${btn} ${verdict === "useful" ? "is-done" : ""}`} aria-label={t("Réponse utile", "Useful answer")} aria-pressed={verdict === "useful"} onClick={() => void send("useful")}>
        <DrawnCheck /> {t("Utile", "Useful")}
      </button>
      <button type="button" className={`${btn} aria-pressed:border-violet aria-pressed:text-violet`} aria-label={t("Signaler une erreur", "Report an error")} aria-pressed={verdict === "error"} onClick={() => void send("error")}>
        <Icon name="alert" size={18} /> {t("Erreur", "Error")}
      </button>
      {printable && (
        <button type="button" onClick={() => window.print()} className={btn}>
          <Icon name="print" size={18} /> {t("Exporter en PDF", "Export to PDF")}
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
    <article aria-label={t("Réponse d'Escale", "Escale's answer")} aria-busy={streaming} className="flex flex-col gap-3.25 rounded-[20px] border border-line bg-mint-lt px-5.25 py-5.25 sm:px-5.25">
      <Trace steps={m.steps} streaming={streaming} />
      {streaming && !m.text && !m.steps.length && (
        <div className="flex flex-col gap-3.25">
          <p className="m-0 flex items-center gap-2 text-soft">
            <Spinner /> {t("Je lis ta question…", "Reading your question…")}
          </p>
          <span className="bone" style={{ width: "89%", height: 16 }} />
          <span className="bone" style={{ width: "62%", height: 16 }} />
        </div>
      )}
      {first && stamp ? (
        <div className="flex flex-wrap items-center gap-5.25">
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
        <div className={`grid gap-3.25 ${budget && checklist ? "md:grid-cols-2" : ""}`}>
          {budget && <BudgetCard b={budget.data} />}
          {checklist && <Checklist items={checklist.data.items} />}
        </div>
      )}
      {m.status === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3.25 rounded-[14px] border border-[#d9c9ef] bg-card px-5.25 py-3.25 text-[15px]">
          <span className="flex text-violet">
            <Icon name="alert" size={18} />
          </span>
          <span className="flex-1">{m.error ?? t("La réponse n'a pas pu aboutir.", "The answer could not be completed.")}</span>
          <button type="button" onClick={onRetry} disabled={busy} className="act min-h-11 rounded-xl bg-petrol px-5.25 text-sm font-semibold text-white hover:bg-petrol-dk disabled:opacity-60">
            {t("Réessayer", "Try again")}
          </button>
        </div>
      )}
      {followups && m.status === "done" && <Followups questions={followups.data.questions} onAsk={onAsk} disabled={busy} />}
      <SourceList sources={m.sources} anchor={anchor} />
      {m.status === "done" && <Actions m={m} printable={Boolean(flight || budget)} />}
    </article>
  );
}
