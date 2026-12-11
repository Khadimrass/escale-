const NBSP = " ";

export function money(value: number, currency: string): string {
  const digits = currency === "EUR" || currency === "USD" ? (Number.isInteger(value) ? 0 : 2) : 0;
  const n = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
  return currency === "EUR" ? `${n}${NBSP}€` : `${n}${NBSP}${currency}`;
}

const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

export function shortDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  if (!y || !m || !d) return iso;
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function dayMonth(iso: string | null | undefined): string {
  return shortDate(iso).replace(/ \d{4}$/, "");
}

/** Titre de conversation tiré de la première question. */
export function titleFrom(question: string): string {
  const t = question.replace(/\s+/g, " ").trim();
  return t.length > 42 ? `${t.slice(0, 40).replace(/\s\S*$/, "")}…` : t;
}
