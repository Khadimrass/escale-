import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { AssistantMessage } from "../lib/types";
import { Answer } from "./Answer";

const done: AssistantMessage = {
  role: "assistant",
  question: "Escale à Paris ?",
  status: "done",
  text: "**Oui.** Il te faut un visa de transit [1].\n\nLa demande se fait en ligne [1].",
  steps: [{ id: "t1", label: "Règles de transit", status: "done", summary: "Visa requis" }],
  widgets: [
    { kind: "stamp", data: { text: "VISA DE TRANSIT EXIGÉ", sub: "PARIS CDG · PASSEPORT SN", tone: "visa" } },
    { kind: "followups", data: { questions: ["Vérifier une escale à Doha"] } },
  ],
  sources: [{ n: 1, ref: "S1", id: "fr-vta", title: "France-Visas", publisher: "MEAE", country: "France", kind: "Page officielle", url: "https://france-visas.gouv.fr/x", read_on: "2026-12-11" }],
};

describe("Answer", () => {
  it("shows the stamp, citations linked to sources and the trace", () => {
    render(<Answer m={done} anchor="src-1" onAsk={() => {}} onRetry={() => {}} busy={false} />);
    expect(screen.getByRole("img", { name: /VISA DE TRANSIT EXIGÉ/ })).toBeInTheDocument();
    const cites = screen.getAllByRole("link", { name: "Source 1" });
    expect(cites).toHaveLength(2);
    expect(cites[0]).toHaveAttribute("href", "#src-1-1");
    expect(document.getElementById("src-1-1")).toHaveTextContent("France-Visas");
    expect(screen.getByText(/Ce que j'ai vérifié · 1 étape/)).toBeInTheDocument();
  });

  it("asks a follow-up in one click", async () => {
    const onAsk = vi.fn();
    render(<Answer m={done} anchor="a" onAsk={onAsk} onRetry={() => {}} busy={false} />);
    await userEvent.click(screen.getByRole("button", { name: /Vérifier une escale à Doha/ }));
    expect(onAsk).toHaveBeenCalledWith("Vérifier une escale à Doha");
  });

  it("offers a retry on error", async () => {
    const onRetry = vi.fn();
    render(<Answer m={{ ...done, status: "error", error: "Quota atteint", widgets: [], text: "" }} anchor="a" onAsk={() => {}} onRetry={onRetry} busy={false} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Quota atteint");
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(onRetry).toHaveBeenCalled();
  });
});
