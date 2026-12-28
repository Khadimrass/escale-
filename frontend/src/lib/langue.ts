import { useSyncExternalStore } from "react";

export type Langue = "fr" | "en";
const CLE = "langue";
const valide = (x: string | null | undefined): Langue | null => (x === "fr" || x === "en" ? x : null);

/** D'abord l'adresse (?lang=en, pour un lien envoyé), puis le choix gardé, puis la langue du navigateur. */
export function deviner(adresse: string, garde: string | null, navigateur: string): Langue {
  return valide(new URLSearchParams(adresse).get("lang")) ?? valide(garde) ?? (/^fr\b/i.test(navigateur) ? "fr" : "en");
}
function gardee(): string | null {
  try {
    return localStorage.getItem(CLE);
  } catch {
    return null; // navigation privée
  }
}
let courante: Langue = typeof window === "undefined" ? "fr" : deviner(location.search, gardee(), navigator.language);
const abonnes = new Set<() => void>();
/** Les lecteurs d'écran choisissent leur voix d'après cet attribut. */
const annoncer = () => typeof document !== "undefined" && document.documentElement.setAttribute("lang", courante);
annoncer();

export const langue = () => courante;
/** Les deux versions d'un texte côte à côte : impossible d'en oublier une. */
export const t = <T>(fr: T, en: T): T => (courante === "fr" ? fr : en);

export function changerLangue(l: Langue) {
  courante = l;
  annoncer();
  try {
    localStorage.setItem(CLE, l);
  } catch {
    // Navigation privée : le choix dure le temps de la visite
  }
  for (const f of abonnes) f();
}
/** Le titre de l'onglet et la description suivent la langue. */
export function titrer(titre: string, description: string) {
  document.title = titre;
  document.querySelector('meta[name="description"]')?.setAttribute("content", description);
}
/** À appeler en haut de l'application : tout se redessine quand la langue change. */
export const useLangue = () =>
  useSyncExternalStore(
    (f) => {
      abonnes.add(f);
      return () => abonnes.delete(f);
    },
    langue,
  );
