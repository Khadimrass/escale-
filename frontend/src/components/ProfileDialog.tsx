import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../lib/api";
import type { Profile } from "../lib/types";
import { Flag } from "./Flag";
import { Icon } from "./Icon";
import { Menu } from "./Menu";
import { langue, t } from "../lib/langue";

export function ProfileDialog({ open, profile, onClose, onSave }: { open: boolean; profile: Profile; onClose: () => void; onSave: (p: Profile) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState(profile);
  const [airportQuery, setAirportQuery] = useState("");
  const { data: options } = useQuery({ queryKey: ["options", langue()], queryFn: api.options, staleTime: Infinity });
  const { data: airports, isFetching } = useQuery({
    queryKey: ["airports", airportQuery, langue()],
    queryFn: () => api.airports(airportQuery),
    enabled: airportQuery.trim().length >= 2 && open,
  });
  const { data: home } = useQuery({ queryKey: ["airports", draft.home, langue()], queryFn: () => api.airports(draft.home), enabled: open, staleTime: Infinity });

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setDraft(profile);
      d.showModal?.();
    } else if (!open && d.open) d.close?.();
  }, [open, profile]);

  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setDraft((p) => ({ ...p, [k]: v }));
  const countries = useMemo(() => (options?.countries ?? []).map((c) => ({ value: c.code, label: c.name, keywords: `${c.code} ${c.iso3}`, icon: <Flag code={c.code} /> })), [options]);
  const place = (a: { code: string; city: string; name: string }) => ({ value: a.code, label: a.city, detail: `${a.code} · ${a.name}` });
  const homeCity = home?.find((a) => a.code === draft.home)?.city;

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby="profile-title"
      className="m-auto w-[min(520px,calc(100vw-24px))] window rounded-[21px] border border-line bg-mint-lt p-0 text-ink"
    >
      <form
        method="dialog"
        className="flex flex-col gap-3.25 p-5.25"
        onSubmit={(e) => {
          e.preventDefault();
          onSave(draft);
          onClose();
        }}
      >
        <div className="flex items-center gap-3.25">
          <h2 id="profile-title" className="m-0 flex items-center gap-2 font-display text-2xl font-semibold">
            <Icon name="passport" size={22} /> {t("Ton profil voyageur", "Your traveller profile")}
          </h2>
          <button type="button" onClick={onClose} aria-label={t("Fermer", "Close")} className="act ml-auto flex size-12 flex-none items-center justify-center rounded-xl text-soft hover:bg-mint">
            <Icon name="close" />
          </button>
        </div>
        <p className="m-0 text-sm text-soft">{t("Escale vérifie chaque règle pour ce passeport et ces documents. Rien n'est envoyé ailleurs que pour répondre à tes questions.", "Escale checks every rule for this passport and these documents. Nothing is sent anywhere except to answer your questions.")}</p>
        <div className="grid gap-3.25 sm:grid-cols-2">
          <Field label={t("Passeport", "Passport")}>
            <Menu floating label={t("Passeport", "Passport")} search={t("Chercher un pays", "Find a country")} value={draft.passport} choices={countries} onChange={(v) => set("passport", v)} />
          </Field>
          <Field label={t("Pays de résidence", "Country of residence")}>
            <Menu floating label={t("Pays de résidence", "Country of residence")} search={t("Chercher un pays", "Find a country")} value={draft.residence} choices={countries} onChange={(v) => set("residence", v)} />
          </Field>
          <Field label={t("Monnaie", "Currency")}>
            <Menu floating label={t("Monnaie", "Currency")} value={draft.currency} choices={(options?.currencies ?? [draft.currency]).map((c) => ({ value: c, label: c }))} onChange={(v) => set("currency", v)} />
          </Field>
          <Field label={t("Aéroport de départ", "Departure airport")}>
            <Menu
              floating
              label={t("Aéroport de départ", "Departure airport")}
              search={t("Ville ou code, ex. IST", "City or code, e.g. IST")}
              hint={t("Écris une ville ou un code d'aéroport.", "Type a city or an airport code.")}
              value={draft.home}
              selected={{ value: draft.home, label: homeCity ? `${homeCity} (${draft.home})` : draft.home }}
              choices={airportQuery.trim().length < 2 ? [] : (airports ?? []).map(place)}
              loading={isFetching}
              onQuery={setAirportQuery}
              onChange={(v) => set("home", v)}
            />
          </Field>
        </div>
        <fieldset className="m-0 rounded-xl border border-line p-3.25">
          <legend className="px-1.25 text-sm font-semibold">{t("Visas et titres que tu as déjà", "Visas and permits you already have")}</legend>
          <div className="grid gap-1.25 sm:grid-cols-2">
            {Object.entries(options?.documents ?? {}).map(([code, label]) => (
              <label key={code} className="tick text-[15px]">
                <input
                  type="checkbox"
                  checked={draft.documents.includes(code)}
                  onChange={(e) => set("documents", e.target.checked ? [...draft.documents, code] : draft.documents.filter((d) => d !== code))}
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="sticky -bottom-5.25 -mx-5.25 -mb-5.25 flex justify-end gap-3.25 border-t border-line bg-mint-lt p-5.25">
          <button type="button" onClick={onClose} className="act min-h-12 rounded-xl border-[1.5px] border-line bg-white px-5.25 font-semibold text-ink hover:border-ink">
            {t("Annuler", "Cancel")}
          </button>
          <button type="submit" className="act min-h-12 rounded-xl bg-petrol px-5.25 font-semibold text-white hover:bg-petrol-dk">
            {t("Enregistrer", "Save")}
          </button>
        </div>
      </form>
    </dialog>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1.25">
      <span aria-hidden="true" className="text-sm font-semibold">
        {label}
      </span>
      {children}
    </div>
  );
}
