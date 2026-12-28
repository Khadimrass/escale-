import { useNavigate } from "react-router-dom";
import { Guilloche, Stamp } from "../components/Brand";
import { Composer } from "../components/Composer";
import { morph } from "../lib/morph";
import { newId, useStore } from "../lib/storeContext";
import { useIso3 } from "../lib/useOptions";
import { t } from "../lib/langue";

const suggestions = () => [
  { tag: t("Visa et transit", "Visa and transit"), q: t("Ai-je besoin d'un visa de transit pour une escale à Paris ?", "Do I need a transit visa for a layover in Paris?") },
  { tag: t("Itinéraire et budget", "Itinerary and budget"), q: t("Prépare une semaine à Madagascar depuis Istanbul, petit budget.", "Plan a week in Madagascar from Istanbul, on a small budget.") },
  { tag: t("Escales", "Layovers"), q: t("Quelles escales européennes éviter avec mon passeport ?", "Which European layovers should I avoid with my passport?") },
  { tag: t("Visa sur place", "Destination visa"), q: t("Combien coûte l'e-visa pour Madagascar ?", "How much does the e-visa for Madagascar cost?") },
];

export function Home() {
  const { ask, profile } = useStore();
  const navigate = useNavigate();
  const iso3 = useIso3();

  // La suggestion touchée devient la question de la conversation.
  const start = (q: string, from: HTMLElement | null = document.querySelector("form textarea")) => {
    const id = newId();
    morph(
      from,
      () => {
        void ask(id, q);
        navigate(`/c/${id}`);
      },
      "[data-question]",
    );
  };

  return (
    <>
      <div className="flex flex-1 flex-col justify-center gap-8.5 px-5.25 pt-13.75 pb-8.5 sm:px-8.5 sm:pt-13.75">
        <div className="mx-auto grid w-full max-w-[988px] items-center gap-8.5 lg:grid-cols-[minmax(0,21fr)_minmax(0,21fr)] lg:gap-13.75">
          <div className="text-white">
            <p className="m-0 font-mono text-[14px] text-mint">
              P&lt;{iso3(profile.passport)}, {t("résident", "resident")} {iso3(profile.residence)}
            </p>
            <h1 className="masked mt-3.25 mb-0 font-display text-[40px] leading-[1.05] font-semibold tracking-[-0.02em] sm:text-[52px]">{t("Où veux-tu aller ?", "Where do you want to go?")}</h1>
            <p className="mt-3.25 mb-0 max-w-[30em] text-[17px] leading-[1.55] text-mint-lt">
              {t("Je vérifie les visas et les escales pour ton passeport, je cherche les vols et je calcule le budget. Chaque réponse cite ses sources officielles.", "I check visas and layovers for your passport, search for flights and work out the budget. Every answer cites its official sources.")}
            </p>
          </div>
          <Example />
        </div>
        <ul className="m-0 mx-auto w-full max-w-[988px] list-none border-b border-white/16 p-0">
          {suggestions().map((s) => (
            <li key={s.q} className="border-t border-white/16">
              <button
                type="button"
                onClick={(e) => start(s.q, e.currentTarget)}
                className="act grid min-h-12 w-full cursor-pointer gap-x-5.25 rounded-lg px-2 py-2 text-left text-white hover:bg-white/8 sm:grid-cols-[13em_minmax(0,1fr)] sm:items-center"
              >
                <span className="text-[14px] text-mint">{s.tag}</span>
                <span className="text-[16px] leading-[1.45]">{s.q}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
      <div className="px-5.25 pb-5.25 sm:px-8.5">
        <Composer onSend={(q) => start(q)} autoFocus />
      </div>
    </>
  );
}

/** Une réponse telle qu'Escale la donne : le tampon, la phrase, la source. */
function Example() {
  return (
    <figure className="relative m-0 overflow-hidden rounded-2xl bg-mint-lt p-5.25 text-ink sm:p-8.5">
      <Guilloche opacity={0.06} />
      <div className="relative flex flex-col gap-3.25">
        <figcaption className="text-[14px] text-soft">{t("Exemple, avec un passeport sénégalais", "Example, with a Senegalese passport")}</figcaption>
        <p className="m-0 text-[17px] font-semibold">{t("Une escale à Paris ?", "A layover in Paris?")}</p>
        <div className="py-2">
          <Stamp text={t("VISA DE TRANSIT EXIGÉ", "TRANSIT VISA REQUIRED")} sub={t("PARIS CDG · PASSEPORT SEN", "PARIS CDG · PASSPORT SEN")} tone="visa" />
        </div>
        <p className="m-0 text-[16px] leading-[1.55]">{t("Il te faut un visa de transit aéroportuaire, même sans sortir de l'aéroport, sauf dispense : visa américain valide, titre de séjour Schengen…", "You need an airport transit visa, even without leaving the airport, unless you are exempt: valid US visa, Schengen residence permit…")}</p>
        <p className="m-0 border-t border-ink/12 pt-3.25 text-[14px] text-soft">
          <span className="mr-2 rounded bg-mint px-1.25 font-mono text-[12px] text-ink">1</span>{t("France-Visas, page officielle", "France-Visas, official page")}
        </p>
      </div>
    </figure>
  );
}
