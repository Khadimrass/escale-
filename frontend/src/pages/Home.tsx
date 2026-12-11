import { useNavigate } from "react-router-dom";
import { Guilloche } from "../components/Brand";
import { Composer } from "../components/Composer";
import { newId, useStore } from "../lib/storeContext";
import { useIso3 } from "../lib/useOptions";

const SUGGESTIONS = [
  { tag: "Visa et transit", q: "Ai-je besoin d'un visa de transit pour une escale à Paris ?" },
  { tag: "Itinéraire et budget", q: "Prépare une semaine à Madagascar depuis Istanbul, petit budget." },
  { tag: "Escales", q: "Quelles escales européennes éviter avec mon passeport ?" },
  { tag: "Visa sur place", q: "Combien coûte l'e-visa pour Madagascar ?" },
];

export function Home() {
  const { ask, profile } = useStore();
  const navigate = useNavigate();
  const iso3 = useIso3();

  const start = (q: string) => {
    const id = newId();
    void ask(id, q);
    navigate(`/c/${id}`);
  };

  return (
    <>
      <div className="flex flex-1 flex-col justify-center gap-8 px-5 pt-10 pb-7 sm:px-8 sm:pt-12">
        <div className="relative mx-auto w-full max-w-[760px] overflow-hidden rounded-3xl border border-line bg-mint px-6 py-9 sm:px-9 sm:py-10">
          <Guilloche />
          <div className="relative">
            <p className="m-0 font-display text-base text-petrol">
              P&lt;{iso3(profile.passport)} · RÉSIDENT {iso3(profile.residence)} · ESCALE
            </p>
            <h1 className="mt-2.5 mb-0 font-display text-[40px] leading-[1.02] font-extrabold tracking-[-0.02em] sm:text-[52px]">Où veux-tu aller&nbsp;?</h1>
            <p className="mt-3.5 mb-0 max-w-[560px] text-[17px] leading-[1.55] text-soft">
              Je vérifie les visas et les escales pour ton passeport, je cherche les vols et je calcule le budget. Chaque réponse cite ses sources officielles.
            </p>
          </div>
        </div>
        <div className="mx-auto grid w-full max-w-[760px] gap-3 sm:grid-cols-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s.q}
              type="button"
              onClick={() => start(s.q)}
              className="flex flex-col gap-2 rounded-2xl border border-line bg-mint px-[18px] py-4 text-left text-black hover:bg-mint-lt"
            >
              <span className="text-[12.5px] font-semibold text-petrol">{s.tag}</span>
              <span className="text-[15.5px] leading-[1.45]">{s.q}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="px-5 pb-6 sm:px-8">
        <Composer onSend={start} autoFocus />
      </div>
    </>
  );
}
