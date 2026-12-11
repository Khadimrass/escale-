import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { Profile } from "../lib/types";
import { Icon } from "./Icon";

const field = "mt-1 block min-h-11 w-full rounded-xl border-[1.5px] border-line bg-white px-3 text-[15px] text-ink";

export function ProfileDialog({ open, profile, onClose, onSave }: { open: boolean; profile: Profile; onClose: () => void; onSave: (p: Profile) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState(profile);
  const [airportQuery, setAirportQuery] = useState(profile.home);
  const { data: options } = useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity });
  const { data: airports } = useQuery({
    queryKey: ["airports", airportQuery],
    queryFn: () => api.airports(airportQuery),
    enabled: airportQuery.length >= 2 && open,
  });

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setDraft(profile);
      setAirportQuery(profile.home);
      d.showModal?.();
    } else if (!open && d.open) d.close?.();
  }, [open, profile]);

  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => setDraft((p) => ({ ...p, [k]: v }));
  const countries = options?.countries ?? [];

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby="profile-title"
      className="m-auto w-[min(520px,calc(100vw-24px))] rounded-[20px] border border-line bg-mint-lt p-0 text-ink backdrop:bg-[rgba(22,35,43,0.55)]"
    >
      <form
        method="dialog"
        className="flex flex-col gap-4 p-6"
        onSubmit={(e) => {
          e.preventDefault();
          const home = /^[A-Za-z]{3}$/.test(airportQuery) ? airportQuery.toUpperCase() : draft.home;
          onSave({ ...draft, home });
          onClose();
        }}
      >
        <div className="flex items-center gap-3">
          <h2 id="profile-title" className="m-0 flex items-center gap-2 font-display text-2xl font-extrabold">
            <Icon name="passport" size={22} /> Ton profil voyageur
          </h2>
          <button type="button" onClick={onClose} aria-label="Fermer" className="ml-auto flex size-10 items-center justify-center rounded-xl text-soft hover:bg-mint">
            <Icon name="close" />
          </button>
        </div>
        <p className="m-0 text-sm text-soft">Escale vérifie chaque règle pour ce passeport et ces documents. Rien n'est envoyé ailleurs que pour répondre à tes questions.</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm font-semibold">
            Passeport
            <select className={field} value={draft.passport} onChange={(e) => set("passport", e.target.value)}>
              {countries.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-semibold">
            Pays de résidence
            <select className={field} value={draft.residence} onChange={(e) => set("residence", e.target.value)}>
              {countries.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-semibold">
            Monnaie
            <select className={field} value={draft.currency} onChange={(e) => set("currency", e.target.value)}>
              {(options?.currencies ?? [draft.currency]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label className="text-sm font-semibold">
            Aéroport de départ
            <input className={field} list="airport-options" value={airportQuery} onChange={(e) => setAirportQuery(e.target.value)} placeholder="IST" autoComplete="off" />
            <datalist id="airport-options">
              {airports?.map((a) => (
                <option key={a.code} value={a.code}>
                  {a.city} · {a.name}
                </option>
              ))}
            </datalist>
          </label>
        </div>
        <fieldset className="m-0 rounded-xl border border-line p-3">
          <legend className="px-1 text-sm font-semibold">Visas et titres que tu as déjà</legend>
          <div className="grid gap-1 sm:grid-cols-2">
            {Object.entries(options?.documents ?? {}).map(([code, label]) => (
              <label key={code} className="flex min-h-10 items-center gap-2.5 text-[14px]">
                <input
                  type="checkbox"
                  className="size-5 accent-petrol"
                  checked={draft.documents.includes(code)}
                  onChange={(e) => set("documents", e.target.checked ? [...draft.documents, code] : draft.documents.filter((d) => d !== code))}
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="flex justify-end gap-2.5">
          <button type="button" onClick={onClose} className="min-h-11 rounded-xl border-[1.5px] border-line bg-white px-4 font-semibold text-ink">
            Annuler
          </button>
          <button type="submit" className="min-h-11 rounded-xl bg-petrol px-5 font-semibold text-white">
            Enregistrer
          </button>
        </div>
      </form>
    </dialog>
  );
}
