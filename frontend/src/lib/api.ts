import type { ChatEvent, Profile } from "./types";
import { langue, t } from "./langue";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** L'API répond en français, ou en anglais avec ?langue=en. */
const inLanguage = (url: string) => (langue() === "en" ? `${url}${url.includes("?") ? "&" : "?"}langue=en` : url);

async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(inLanguage(url));
  if (!r.ok) throw new ApiError(r.status, t(`Erreur ${r.status}`, `Error ${r.status}`));
  return (await r.json()) as T;
}

export type Options = {
  countries: { code: string; iso3: string; name: string }[];
  currencies: string[];
  documents: Record<string, string>;
};
export type Health = { ok: boolean; assistant: boolean; live_flights: boolean; rules_as_of: string };
export type SourceDoc = {
  id: string;
  title: string;
  publisher: string;
  country: string;
  kind: string;
  url: string;
  read_on: string | null;
  passages: number;
  status: "ok" | "changed" | "unreachable" | "unchecked" | "manual";
  checked_on: string | null;
};
export type Ratio = { score: number; total: number; percent: number | null };
export type EvalResult = { available: false } | { available: true; run_on: string; models: string[]; questions: number; accuracy: Ratio; sourced: Ratio; refusals: Ratio };
export type Airport = { code: string; city: string; name: string; country: string };

export const api = {
  options: () => getJson<Options>("/api/options"),
  health: () => getJson<Health>("/api/health"),
  sources: () => getJson<{ checked_on: string | null; rules_as_of: string; documents: SourceDoc[] }>("/api/sources"),
  evaluation: () => getJson<EvalResult>("/api/eval"),
  airports: (q: string) => getJson<Airport[]>(`/api/airports?q=${encodeURIComponent(q)}`),
  feedback: (body: { verdict: "useful" | "error"; question: string; answer: string }) =>
    fetch("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
};

/** Découpe un flux SSE (« data: {…}\n\n ») en événements, même si un événement arrive en plusieurs morceaux. */
export function createSseParser(onEvent: (e: ChatEvent) => void) {
  let buffer = "";
  return (chunk: string) => {
    buffer += chunk;
    let sep = buffer.indexOf("\n\n");
    while (sep !== -1) {
      const block = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      for (const line of block.split("\n")) {
        if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)) as ChatEvent);
      }
      sep = buffer.indexOf("\n\n");
    }
  };
}

export type ChatBody = {
  question: string;
  profile: { passport: string; residence: string; documents: string[] };
  currency: string;
  home: string;
  history: { role: "user" | "assistant"; text: string }[];
};

export function chatBody(question: string, profile: Profile, history: ChatBody["history"]): ChatBody {
  return {
    question,
    profile: { passport: profile.passport, residence: profile.residence, documents: profile.documents },
    currency: profile.currency,
    home: profile.home,
    history,
  };
}

export async function streamChat(body: ChatBody, onEvent: (e: ChatEvent) => void, signal?: AbortSignal) {
  const r = await fetch(inLanguage("/api/chat"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });
  if (!r.ok || !r.body) {
    let message = t(`Le serveur a répondu ${r.status}.`, `The server answered ${r.status}.`);
    try {
      const j = await r.json();
      if (typeof j.detail === "string") message = j.detail;
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(r.status, message);
  }
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  const feed = createSseParser(onEvent);
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    feed(value);
  }
}
