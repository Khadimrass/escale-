import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Icon } from "../components/Icon";
import { Topbar } from "../components/Topbar";
import { api, type EvalResult, type Ratio, type SourceDoc } from "../lib/api";
import { shortDate } from "../lib/format";
import { langue, t } from "../lib/langue";

const steps = () => [
  { t: t("Ta question", "Your question"), d: t("Avec ton profil : passeport, pays de résidence, titres déjà obtenus, monnaie.", "With your profile: passport, country of residence, permits you already hold, currency.") },
  { t: t("Recherche des passages utiles", "Finding the useful passages"), d: t("Les documents officiels sont découpés en passages ; je retrouve ceux qui répondent (RAG).", "Official documents are cut into passages; I find the ones that answer (RAG).") },
  { t: t("Outils", "Tools"), d: t("Règles de transit par pays, recherche de vols, taux de change, repères de budget.", "Transit rules by country, flight search, exchange rates, budget references.") },
  { t: t("Réponse vérifiée", "Checked answer"), d: t("Chaque affirmation renvoie à un passage. Sans source, je le dis au lieu d'inventer.", "Every statement points to a passage. Without a source, I say so instead of making things up.") },
];

const statuses = (): Record<SourceDoc["status"], { label: string; cls: string; icon: "check" | "alert" | "doc" }> => ({
  ok: { label: t("À jour", "Up to date"), cls: "bg-[#E2F0E6] text-green", icon: "check" },
  changed: { label: t("À relire", "To reread"), cls: "bg-[#F5EBDA] text-amber", icon: "alert" },
  unreachable: { label: t("Page illisible", "Page unreadable"), cls: "bg-paper text-soft", icon: "alert" },
  unchecked: { label: t("Pas encore vérifié", "Not checked yet"), cls: "bg-paper text-soft", icon: "doc" },
  manual: { label: t("Suivi manuel", "Followed by hand"), cls: "bg-paper text-soft", icon: "doc" },
});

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
      <h2 id="eval-title" className="mt-0 mb-1.25 font-display text-[26px] font-semibold text-white">
        {t("Évaluation automatique", "Automatic evaluation")}
      </h2>
      <p className="mt-0 mb-3.25 text-[15px] text-on-petrol">
        {ok
          ? t(
              `L'assistant a repassé ${ok.questions} questions dont la bonne réponse est connue, le ${shortDate(ok.run_on)} (${ok.models.join(", ")}).`,
              `The assistant answered ${ok.questions} questions whose right answer is known, on ${shortDate(ok.run_on)} (${ok.models.join(", ")}). These questions are asked in French.`,
            )
          : t("L'assistant repasse un jeu de questions dont la bonne réponse est connue. Pas encore de mesure publiée.", "The assistant is tested on a set of questions whose right answer is known. No measurement published yet.")}
      </p>
      <div className="grid gap-3.25 md:grid-cols-3">
        <Metric waiting={waiting} r={ok?.accuracy} title={t("Réponses justes", "Right answers")} detail={t("sur les questions de visa et de transit dont la bonne réponse est connue", "on visa and transit questions whose right answer is known")} />
        <Metric waiting={waiting} r={ok?.sourced} title={t("Réponses sourcées", "Sourced answers")} detail={t("dont chaque paragraphe renvoie à un document de la liste, sans référence inventée", "where every paragraph points to a document in the list, with no invented reference")} />
        <Metric waiting={waiting} r={ok?.refusals} title={t("Refus justifiés", "Justified refusals")} detail={t("quand aucun document ne permet de répondre, ou que la question sort du voyage", "when no document can answer, or when the question is not about travel")} />
      </div>
    </section>
  );
}

export default function SourcesPage() {
  const { data, isError, isPending } = useQuery({ queryKey: ["sources", langue()], placeholderData: keepPreviousData, queryFn: api.sources });
  const { data: evaluation, isPending: scoring } = useQuery({ queryKey: ["eval"], queryFn: api.evaluation });
  // Les prix et taux en direct ne sont pas des documents : ils n'apparaissent que dans les réponses.
  const docs = (data?.documents ?? []).filter((d) => d.id !== "google-flights" && d.id !== "taux-bce");

  return (
    <>
      <Topbar title={t("Sources officielles", "Official sources")} />
      <div className="mx-auto box-border flex w-full max-w-[1040px] flex-col gap-8.5 px-5.25 pt-8.5 pb-13.75 sm:px-8.5">
        <div className="max-w-[700px]">
          <h2 className="m-0 font-display text-[34px] leading-[1.05] font-semibold tracking-[-0.02em] text-white sm:text-[40px]">{t("Ce que sait Escale", "What Escale knows")}</h2>
          <p className="mt-3.25 mb-0 text-[17px] leading-[1.55] text-on-petrol">
            {t("Les réponses s'appuient sur ces documents. Chaque semaine, un robot relit les pages officielles : si une phrase clé disparaît, le document passe « à relire ».", "Answers rely on these documents, which are in their original language. Every week, a robot rereads the official pages: if a key sentence disappears, the document is marked \"To reread\".")}
            {data?.rules_as_of && t(` Règles de transit à jour au ${shortDate(data.rules_as_of)}.`, ` Transit rules as of ${shortDate(data.rules_as_of)}.`)}
          </p>
        </div>
        <ol className="m-0 flex list-none flex-wrap gap-3.25 p-0">
          {steps().map((s, i) => (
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
          {isError && <p className="m-0 p-5.25 text-soft">{t("Impossible de charger la liste des documents.", "The list of documents could not be loaded.")}</p>}
          <table className="w-full min-w-[760px] border-collapse text-left">
            <thead>
              <tr className="text-[13px] text-soft">
                <th className="p-5.25 font-semibold">Document</th>
                <th className="p-5.25 font-semibold">{t("Pays", "Country")}</th>
                <th className="p-5.25 font-semibold">Type</th>
                <th className="p-5.25 font-semibold">{t("Dernière lecture", "Last read")}</th>
                <th className="p-5.25 font-semibold">{t("État", "Status")}</th>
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
                const st = statuses()[d.status];
                return (
                  <tr key={d.id}>
                    <td className="border-t border-line px-5.25 py-3.25 text-[15px] font-semibold">
                      <a href={d.url} target="_blank" rel="noreferrer">
                        {d.title}
                      </a>
                      {d.passages > 0 && <span className="block text-[13px] font-normal text-soft">{d.passages} passage{d.passages > 1 ? "s" : ""} {t(d.passages > 1 ? "indexés" : "indexé", "indexed")}</span>}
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
        <p className="m-0 text-[15px] text-on-petrol">
          {t("Le code, les règles et les questions de l'évaluation sont publics :", "The code, the rules and the evaluation questions are public:")}{" "}
          <a href="https://github.com/Khadimrass/escale-" target="_blank" rel="noreferrer" className="inline-block py-1.25 font-semibold text-white">
            {t("voir sur GitHub", "see on GitHub")}
          </a>
        </p>
      </div>
    </>
  );
}
