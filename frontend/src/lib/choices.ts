import type { ReactNode } from "react";

export type Choice<T> = { value: T; label: string; detail?: string; icon?: ReactNode; keywords?: string };

export const fold = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/** Au-delà de la limite, l'élément résiste comme un élastique. */
export const rubber = (d: number, room = 55) => (d * room) / (d + room);

/** Les choix qui correspondent à la saisie : ceux qui commencent par elle d'abord. */
export function filterChoices<T>(choices: Choice<T>[], query: string): Choice<T>[] {
  const q = fold(query.trim());
  if (!q) return choices;
  const rank = (c: Choice<T>) => (fold(c.label).startsWith(q) ? 0 : fold(c.detail ?? "").startsWith(q) ? 1 : fold(`${c.label} ${c.detail ?? ""} ${c.keywords ?? ""}`).includes(q) ? 2 : 9);
  return choices
    .map((c) => ({ c, r: rank(c) }))
    .filter((x) => x.r < 9)
    .sort((a, b) => a.r - b.r)
    .map((x) => x.c);
}
