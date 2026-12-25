import { useQuery } from "@tanstack/react-query";
import { Icon } from "../components/Icon";
import { Topbar } from "../components/Topbar";
import { api, type EvalResult, type Ratio, type SourceDoc } from "../lib/api";
import { shortDate } from "../lib/format";

const STEPS = [
  { t: "Ta question", d: "Avec ton profil : passeport, pays de résidence, titres déjà obtenus, monnaie." },
  { t: "Recherche des passages utiles", d: "Les documents officiels sont découpés en passages ; je retrouve ceux qui répondent (RAG)." },
  { t: "Outils", d: "Règles de transit par pays, recherche de vols, taux de change, repères de budget." },
  { t: "Réponse vérifiée", d: "Chaque affirmation renvoie à un passage. Sans source, je le dis au lieu d'inventer." },
];

const STATUS: Record<SourceDoc["status"], { label: string; cls: string; icon: "check" | "alert" | "doc" }> = {
  ok: { label: "À jour", cls: "bg-[#E2F0E6] text-green", icon: "check" },
  changed: { label: "À relire", cls: "bg-[#F5EBDA] text-amber", icon: "alert" },
  unreachable: { label: "Page illisible", cls: "bg-paper text-soft", icon: "alert" },
  unchecked: { label: "Pas encore vérifié", cls: "bg-paper text-soft", icon: "doc" },
  manual: { label: "Suivi manuel", cls: "bg-paper text-soft", icon: "doc" },
};

function Metric({ r, waiting, title, detail }: { r?: Ratio; waiting: boolean; title: string; detail: string }) {
  return (
    <div className="rounded-2xl border border-line bg-mint p-5.25">
      <p className="m-0 font-mono text-[26px] font-semibold text-ink">{waiting ? <span className="bone" style={{ width: 89, height: 39, background: "var(--color-mint-lt)" }} /> : r && r.total ? `${r.score}/${r.total}` : "—"}</p>
      <p className="mt-2 mb-0 text-[15px] font-semibold">{title}</p>
      <p className="mt-0.75 mb-0 text-[13.5px] leading-[1.45] text-ink">{detail}</p>
    </div>
  );
}

function Evaluation({ e, waiting }: { e?: EvalResult; waiting: boolean }) {
  const ok = e?.available ? e : undefined;
  return (
    <section aria-labelledby="eval-title">
      <h2 id="eval-title" className="mt-0 mb-1.25 font-display text-[26px] font-extrabold text-white">
        Évaluation automatique
      </h2>
      <p className="mt-0 mb-3.25 text-[15px] text-on-petrol">
        {ok
          ? `L'assistant a repassé ${ok.questions} questions dont la bonne réponse est connue, le ${shortDate(ok.run_on)} (${ok.models.join(", ")}).`
          : "L'assistant repasse un jeu de questions dont la bonne réponse est connue. Pas encore de mesure publiée."}
      </p>
      <div className="grid gap-3.25 md:grid-cols-3">
        <Metric waiting={waiting} r={ok?.accuracy} title="Réponses justes" detail="sur les questions de visa et de transit dont la bonne réponse est connue" />
        <Metric waiting={waiting} r={ok?.sourced} title="Réponses sourcées" detail="dont chaque paragraphe renvoie à un document de la liste, sans référence inventée" />
        <Metric waiting={waiting} r={ok?.refusals} title="Refus justifiés" detail="quand aucun document ne permet de répondre, ou que la question sort du voyage" />
      </div>
    </section>
  );
}

export default function SourcesPage() {
  const { data, isError, isPending } = useQuery({ queryKey: ["sources"], queryFn: api.sources });
  const { data: evaluation, isPending: scoring } = useQuery({ queryKey: ["eval"], queryFn: api.evaluation });
  // Les prix et taux en direct ne sont pas des documents : ils n'apparaissent que dans les réponses.
  const docs = (data?.documents ?? []).filter((d) => d.kind !== "Prix en direct" && d.kind !== "Taux de change");

  return (
    <>
      <Topbar title="Sources officielles" />
      <div className="mx-auto box-border flex w-full max-w-[1040px] flex-col gap-8.5 px-5.25 pt-8.5 pb-13.75 sm:px-8.5">
        <div className="max-w-[700px]">
          <h2 className="m-0 font-display text-[34px] leading-[1.05] font-extrabold tracking-[-0.02em] text-white sm:text-[40px]">Ce que sait Escale</h2>
          <p className="mt-3.25 mb-0 text-[17px] leading-[1.55] text-on-petrol">
            Les réponses s'appuient sur ces documents. Chaque semaine, un robot relit les pages officielles : si une phrase clé disparaît, le document passe « à relire ».
            {data?.rules_as_of && ` Règles de transit à jour au ${shortDate(data.rules_as_of)}.`}
          </p>
        </div>
        <ol className="m-0 flex list-none flex-wrap gap-3.25 p-0">
          {STEPS.map((s, i) => (
            <li key={s.t} className="min-w-0 flex-[1_1_200px] rounded-2xl border border-line bg-mint p-5.25 text-black">
              <p className="m-0 flex items-center gap-3.25 text-base font-semibold">
                <span className="inline-flex size-7 flex-none items-center justify-center rounded-full border-2 border-petrol font-mono text-[13px] text-petrol">{i + 1}</span>
                {s.t}
              </p>
              <p className="mt-2 mb-0 text-sm leading-normal text-ink">{s.d}</p>
            </li>
          ))}
        </ol>
        <section aria-label="Documents" className="overflow-x-auto rounded-[18px] border border-line bg-mint-lt">
          {isError && <p className="m-0 p-5.25 text-soft">Impossible de charger la liste des documents.</p>}
          <table className="w-full min-w-[760px] border-collapse text-left">
            <thead>
              <tr className="text-[13px] text-soft">
                <th className="p-5.25 font-semibold">Document</th>
                <th className="p-5.25 font-semibold">Pays</th>
                <th className="p-5.25 font-semibold">Type</th>
                <th className="p-5.25 font-semibold">Dernière lecture</th>
                <th className="p-5.25 font-semibold">État</th>
              </tr>
            </thead>
            <tbody>
              {isPending &&
                [0, 1, 2, 3, 4].map((i) => (
                  <tr key={i} aria-hidden="true">
                    {[72, 55, 62, 72, 55].map((w, k) => (
                      <td key={k} className="border-t border-line px-5.25 py-5.25">
                        <span className="bone" style={{ width: `${w}%`, height: 16 }} />
                      </td>
                    ))}
                  </tr>
                ))}
              {docs.map((d) => {
                const st = STATUS[d.status];
                return (
                  <tr key={d.id}>
                    <td className="border-t border-line px-5.25 py-3.25 text-[15px] font-semibold">
                      <a href={d.url} target="_blank" rel="noreferrer">
                        {d.title}
                      </a>
                      {d.passages > 0 && <span className="block text-[13px] font-normal text-soft">{d.passages} passage{d.passages > 1 ? "s" : ""} indexé{d.passages > 1 ? "s" : ""}</span>}
                    </td>
                    <td className="border-t border-line px-5.25 py-3.25 text-sm">{d.country}</td>
                    <td className="border-t border-line px-5.25 py-3.25 text-sm text-soft">{d.kind}</td>
                    <td className="border-t border-line px-5.25 py-3.25 font-mono text-[13px] whitespace-nowrap">{shortDate(d.status === "ok" || d.status === "changed" ? (d.checked_on ?? d.read_on) : d.read_on) || "—"}</td>
                    <td className="border-t border-line px-5.25 py-3.25">
                      <span className={`inline-flex items-center gap-2 rounded-full px-3.25 py-0.75 text-[13px] font-semibold whitespace-nowrap ${st.cls}`}>
                        <Icon name={st.icon} size={14} stroke={2.2} /> {st.label}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
        <Evaluation e={evaluation} waiting={scoring} />
      </div>
    </>
  );
}
