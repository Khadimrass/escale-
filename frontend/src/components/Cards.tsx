import { useState, type ReactNode } from "react";
import { dayMonth, money, shortDate } from "../lib/format";
import type { BudgetData, FlightData } from "../lib/types";
import { Icon, type IconName } from "./Icon";
import { Cite } from "./Markdown";
import { t } from "../lib/langue";

export function Card({ title, icon, children, className = "" }: { title: string; icon: IconName; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-line bg-card px-5.25 py-3.25 ${className}`}>
      <h3 className="mt-0 mb-3.25 flex items-center gap-2 text-[15px] text-soft">
        <Icon name={icon} size={18} /> {title}
      </h3>
      {children}
    </section>
  );
}

function Leg({ code, city, label }: { code: string; city: string; label: string }) {
  return (
    <div className="min-w-0">
      <p className="m-0 font-mono text-[26px] font-semibold tracking-[0.02em] sm:text-[30px]">{code}</p>
      <p className="m-0 mt-0.75 truncate text-[13px] text-soft">{city}</p>
      <p className="m-0 mt-2 text-sm font-semibold">{label}</p>
    </div>
  );
}

export function FlightCard({ f, anchor, refNumber }: { f: FlightData; anchor: string; refNumber?: number }) {
  const legs = [
    { code: f.origin, city: f.origin_city, label: t(`Aller ${dayMonth(f.dates.aller)}`, `Out ${dayMonth(f.dates.aller)}`) },
    ...f.via.map((v) => ({ code: v.code, city: v.city, label: t("Escale", "Layover") })),
    { code: f.destination, city: f.destination_city, label: f.dates.retour ? t(`Retour ${dayMonth(f.dates.retour)}`, `Back ${dayMonth(f.dates.retour)}`) : t("Arrivée", "Arrival") },
  ];
  return (
    <section aria-label={t("Vol proposé", "Suggested flight")} className="grid overflow-hidden rounded-2xl border border-line bg-card sm:grid-cols-[minmax(0,1fr)_190px]">
      <div className="px-5.25 py-3.25">
        <h3 className="mt-0 mb-3.25 flex items-center gap-2 text-[15px] text-soft">
          <Icon name="plane" size={18} /> {t("Vol", "Flight")}{f.carriers.length ? `, ${f.carriers.join(t(" et ", " and "))}` : ""}
        </h3>
        <div className="flex items-center gap-3.25 sm:gap-3.25">
          {legs.map((l, i) => (
            <div key={`${l.code}-${i}`} className="contents">
              {i > 0 && <span aria-hidden="true" className="h-0 min-w-4 flex-1 border-t-2 border-dashed border-line" />}
              <Leg {...l} />
            </div>
          ))}
        </div>
        {f.transit_ok ? (
          <p className="m-0 mt-3.25 flex items-start gap-2 text-sm font-semibold text-green">
            <Icon name="check" size={16} stroke={2.2} className="mt-0.75 flex-none" />
            {f.via.length ? t(`Escale${f.via.length > 1 ? "s" : ""} sans visa de transit pour ton passeport`, `Layover${f.via.length > 1 ? "s" : ""} without a transit visa for your passport`) : t("Vol direct", "Direct flight")}
          </p>
        ) : (
          <ul className="m-0 mt-3.25 flex list-none flex-col gap-1.25 p-0 text-sm font-semibold text-violet">
            {f.transit_problems.map((p) => (
              <li key={p} className="flex items-start gap-2">
                <Icon name="alert" size={16} className="mt-0.75 flex-none" /> {p}
              </li>
            ))}
          </ul>
        )}
        {f.warnings.map((w) => (
          <p key={w} className="m-0 mt-2 flex items-start gap-2 text-sm text-amber">
            <Icon name="alert" size={16} className="mt-0.75 flex-none" /> {w}
          </p>
        ))}
        {f.note && <p className="m-0 mt-3.25 text-[13px] leading-snug text-soft">{f.note}</p>}
      </div>
      <div className="flex flex-col justify-center gap-1.25 border-t-2 border-dashed border-line bg-paper px-5.25 py-3.25 sm:border-t-0 sm:border-l-2">
        <p className="m-0 text-[13px] text-soft">{f.dates.retour ? t("Aller-retour", "Return") : t("Aller simple", "One way")}</p>
        <p className="m-0 font-mono text-[26px] font-semibold">{money(f.price, f.currency)}</p>
        <p className="m-0 text-[13px] text-soft">
          {f.live ? t("le moins cher trouvé", "cheapest found") : t("prix relevé", "price noted")} {refNumber ? <Cite n={refNumber} anchor={anchor} /> : null}
        </p>
      </div>
    </section>
  );
}

export function BudgetCard({ b }: { b: BudgetData }) {
  const lines = b.lines.filter((l) => l.eur > 0);
  return (
    <Card title="Budget" icon="wallet">
      <table className="w-full border-collapse">
        <caption className="sr-only">{t("Budget du voyage en", "Trip budget in")} {b.currency}</caption>
        <tbody>
          {lines.map((l) => (
            <tr key={l.label}>
              <td className="border-t border-line py-2 text-[15px]">{l.label}</td>
              <td className="border-t border-line py-2 text-right font-mono text-[15px] font-semibold whitespace-nowrap">{money(l.target, b.currency)}</td>
            </tr>
          ))}
          <tr>
            <td className="border-t-2 border-ink py-3.25 text-[15px] font-semibold">{t("Total estimé", "Estimated total")}</td>
            <td className="border-t-2 border-ink py-3.25 text-right font-mono text-[17px] font-semibold whitespace-nowrap">{money(b.total_target, b.currency)}</td>
          </tr>
        </tbody>
      </table>
      <p className="m-0 mt-2 text-[13px] text-soft">
        {b.rates_live ? t(`Au taux BCE du ${shortDate(b.rates_date)}.`, `At the ECB rate of ${shortDate(b.rates_date)}.`) : t(`Taux approximatifs du ${shortDate(b.rates_date)} (service de change injoignable).`, `Approximate rates of ${shortDate(b.rates_date)} (exchange service unreachable).`)} {t("Soit", "That is")}{" "}
        {money(b.total_eur, "EUR")}.
      </p>
    </Card>
  );
}

export function Checklist({ items }: { items: string[] }) {
  const [done, setDone] = useState<boolean[]>(() => items.map(() => false));
  return (
    <Card title={t("Avant de partir", "Before you leave")} icon="list">
      {items.map((item, i) => (
        <label key={item} className="tick text-[15px]">
          <input
            type="checkbox"
            checked={done[i] ?? false}
            onChange={(e) => setDone((d) => d.map((v, k) => (k === i ? e.target.checked : v)))}
          />
          <span className={done[i] ? "text-soft line-through" : ""}>{item}</span>
        </label>
      ))}
    </Card>
  );
}

export function Followups({ questions, onAsk, disabled }: { questions: string[]; onAsk: (q: string) => void; disabled?: boolean }) {
  if (!questions.length) return null;
  return (
    <div className="no-print rounded-[14px] bg-card px-5.25 py-3.25">
      <p className="mt-0 mb-3.25 text-[15px] font-semibold">{t("Pour aller plus loin :", "To go further:")}</p>
      <div className="flex flex-wrap gap-2">
        {questions.map((q) => (
          <button
            key={q}
            type="button"
            disabled={disabled}
            onClick={() => onAsk(q)}
            className="act inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border-[1.5px] border-line bg-card px-5.25 text-left text-sm font-semibold text-ink hover:border-petrol disabled:opacity-60"
          >
            <Icon name="search" size={16} /> {q}
          </button>
        ))}
      </div>
    </div>
  );
}
