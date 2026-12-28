import { t } from "./langue";

const NBSP = " ";

export function money(value: number, currency: string): string {
  const digits = currency === "EUR" || currency === "USD" ? (Number.isInteger(value) ? 0 : 2) : 0;
  const n = new Intl.NumberFormat(t("fr-FR", "en-GB"), { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
  if (currency === "EUR") return t(`${n}${NBSP}€`, `€${n}`);
  return `${n}${NBSP}${currency}`;
}

const MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

export function shortDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  if (!y || !m || !d) return iso;
  return `${d} ${t(MONTHS, MONTHS_EN)[m - 1]} ${y}`;
}

export function dayMonth(iso: string | null | undefined): string {
  return shortDate(iso).replace(/ \d{4}$/, "");
}

/** Titre de conversation tiré de la première question. */
export function titleFrom(question: string): string {
  const text = question.replace(/\s+/g, " ").trim();
  return text.length > 42 ? `${text.slice(0, 40).replace(/\s\S*$/, "")}…` : text;
}
