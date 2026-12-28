import { titleFrom } from "./format";
import type { AssistantMessage, ChatEvent, Conversation, Profile } from "./types";
import { t } from "./langue";

export const DEFAULT_PROFILE: Profile = { passport: "SN", residence: "TR", currency: "TRY", home: "IST", documents: [] };

export type State = { conversations: Conversation[] };

export type Action =
  | { type: "start"; id: string; question: string; now: number }
  | { type: "event"; id: string; event: ChatEvent }
  | { type: "fail"; id: string; message: string }
  | { type: "remove"; id: string }
  | { type: "putBack"; conversation: Conversation; index: number };

function updateLast(c: Conversation, fn: (m: AssistantMessage) => AssistantMessage): Conversation {
  const messages = [...c.messages];
  const last = messages[messages.length - 1];
  if (!last || last.role !== "assistant") return c;
  messages[messages.length - 1] = fn(last);
  return { ...c, messages };
}

export function applyEvent(m: AssistantMessage, e: ChatEvent): AssistantMessage {
  switch (e.type) {
    case "step": {
      const existing = m.steps.find((s) => s.id === e.id);
      const steps = existing
        ? m.steps.map((s) => (s.id === e.id ? { ...s, status: e.status ?? s.status, summary: e.summary ?? s.summary } : s))
        : [...m.steps, { id: e.id, label: e.label ?? "", status: e.status ?? "running", summary: e.summary }];
      return { ...m, steps };
    }
    case "widget": {
      const { type: _type, ...widget } = e;
      return { ...m, widgets: [...m.widgets.filter((w) => w.kind !== widget.kind), widget] };
    }
    case "text":
      return { ...m, text: m.text + e.delta };
    case "final":
      return { ...m, text: e.text, sources: e.sources, status: "done" };
    case "error":
      return { ...m, status: "error", error: e.message };
  }
}

export function reducer(state: State, a: Action): State {
  switch (a.type) {
    case "start": {
      const assistant: AssistantMessage = { role: "assistant", text: "", steps: [], widgets: [], sources: [], status: "streaming", question: a.question };
      const existing = state.conversations.find((c) => c.id === a.id);
      if (existing) {
        const updated = { ...existing, messages: [...existing.messages, { role: "user" as const, text: a.question }, assistant] };
        return { conversations: [updated, ...state.conversations.filter((c) => c.id !== a.id)] };
      }
      const created: Conversation = { id: a.id, title: titleFrom(a.question), createdAt: a.now, messages: [{ role: "user", text: a.question }, assistant] };
      return { conversations: [created, ...state.conversations].slice(0, 30) };
    }
    case "event":
      return { conversations: state.conversations.map((c) => (c.id === a.id ? updateLast(c, (m) => applyEvent(m, a.event)) : c)) };
    case "fail":
      return {
        conversations: state.conversations.map((c) => (c.id === a.id ? updateLast(c, (m) => ({ ...m, status: "error", error: a.message })) : c)),
      };
    case "remove":
      return { conversations: state.conversations.filter((c) => c.id !== a.id) };
    case "putBack":
      return { conversations: state.conversations.filter((c) => c.id !== a.conversation.id).toSpliced(a.index, 0, interrupted(a.conversation)) };
  }
}

/** Une réponse restée « en cours » (page rechargée, conversation supprimée) ne reprendra pas : on la marque interrompue. */
const interrupted = (c: Conversation) => updateLast(c, (m) => (m.status === "streaming" ? { ...m, status: "error", error: t("Réponse interrompue.", "Answer interrupted.") } : m));

export function restore(raw: string | null): State {
  try {
    const parsed = raw ? (JSON.parse(raw) as State) : null;
    if (!parsed || !Array.isArray(parsed.conversations)) return { conversations: [] };
    return { conversations: parsed.conversations.map(interrupted) };
  } catch {
    return { conversations: [] };
  }
}

export function historyOf(c: Conversation | undefined) {
  if (!c) return [];
  return c.messages
    .filter((m) => m.role === "user" || m.status === "done")
    .map((m) => ({ role: m.role, text: m.text }))
    .slice(-6);
}
