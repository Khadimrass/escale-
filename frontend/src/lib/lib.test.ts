import { createSseParser } from "./api";
import { applyEvent, historyOf, reducer, restore } from "./chatState";
import { money, shortDate, titleFrom } from "./format";
import { parseBlocks, parseInline, plainText } from "./markdown";
import type { AssistantMessage, ChatEvent } from "./types";

const empty: AssistantMessage = { role: "assistant", text: "", steps: [], widgets: [], sources: [], status: "streaming", question: "q" };

describe("markdown", () => {
  it("parses bold, italics and citations", () => {
    expect(parseInline("**Oui.** Un *VTA* est exigé [1][2].")).toEqual([
      { kind: "bold", text: "Oui." },
      { kind: "text", text: " Un " },
      { kind: "italic", text: "VTA" },
      { kind: "text", text: " est exigé " },
      { kind: "cite", n: 1 },
      { kind: "cite", n: 2 },
      { kind: "text", text: "." },
    ]);
  });

  it("splits paragraphs and lists", () => {
    const blocks = parseBlocks("Intro.\n\n- un\n- deux\n\n1. a\n2. b\nFin.");
    expect(blocks.map((b) => b.kind)).toEqual(["p", "ul", "ol", "p"]);
    expect(plainText("**Oui**[1]")).toBe("Oui [1]");
  });
});

describe("format", () => {
  it("formats money and dates in French", () => {
    expect(money(48730, "TRY")).toBe("48 730 TRY");
    expect(money(30, "EUR")).toBe("30 €");
    expect(shortDate("2026-12-11")).toBe("11 déc. 2026");
    expect(titleFrom("Ai-je besoin d'un visa de transit pour une escale à Paris ?")).toBe("Ai-je besoin d'un visa de transit pour…");
  });
});

describe("SSE parser", () => {
  it("handles events split across chunks", () => {
    const got: ChatEvent[] = [];
    const feed = createSseParser((e) => got.push(e));
    feed('data: {"type":"text","del');
    feed('ta":"Oui"}\n\ndata: {"type":"text","delta":"."}\n\n');
    expect(got).toEqual([
      { type: "text", delta: "Oui" },
      { type: "text", delta: "." },
    ]);
  });
});

describe("chat state", () => {
  it("applies steps, widgets, text and final", () => {
    let m = applyEvent(empty, { type: "step", id: "t1", label: "Règles", status: "running" });
    m = applyEvent(m, { type: "step", id: "t1", status: "done", summary: "OK" });
    m = applyEvent(m, { type: "widget", kind: "stamp", data: { text: "A", sub: "B", tone: "visa" } });
    m = applyEvent(m, { type: "text", delta: "Oui" });
    expect(m.steps).toEqual([{ id: "t1", label: "Règles", status: "done", summary: "OK" }]);
    expect(m.widgets).toHaveLength(1);
    m = applyEvent(m, { type: "final", text: "Oui [1].", sources: [], stats: { tool_calls: 1, seconds: 2 } });
    expect(m.status).toBe("done");
  });

  it("creates conversations, keeps history and marks interrupted answers", () => {
    let s = reducer({ conversations: [] }, { type: "start", id: "a", question: "Escale à Paris ?", now: 1 });
    s = reducer(s, { type: "event", id: "a", event: { type: "final", text: "Oui[1].", sources: [], stats: { tool_calls: 1, seconds: 1 } } });
    s = reducer(s, { type: "start", id: "a", question: "Et Doha ?", now: 2 });
    expect(s.conversations[0].messages).toHaveLength(4);
    expect(historyOf(s.conversations[0])).toEqual([
      { role: "user", text: "Escale à Paris ?" },
      { role: "assistant", text: "Oui[1]." },
      { role: "user", text: "Et Doha ?" },
    ]);
    const restored = restore(JSON.stringify(s));
    const last = restored.conversations[0].messages[3] as AssistantMessage;
    expect(last.status).toBe("error");
    expect(restore("pas du json")).toEqual({ conversations: [] });
  });
});
