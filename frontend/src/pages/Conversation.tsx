import { useEffect, useRef } from "react";
import { useParams } from "react-router-dom";
import { Answer } from "../components/Answer";
import { Composer } from "../components/Composer";
import { Topbar } from "../components/Topbar";
import { plainText } from "../lib/markdown";
import { useStore } from "../lib/storeContext";
import { NotFound } from "./NotFound";
import { t } from "../lib/langue";

export function ConversationPage() {
  const { id = "" } = useParams();
  const { conversations, ask, stop } = useStore();
  const conv = conversations.find((c) => c.id === id);
  const endRef = useRef<HTMLDivElement>(null);
  const last = conv?.messages[conv.messages.length - 1];
  const busy = last?.role === "assistant" && last.status === "streaming";
  const size = last?.role === "assistant" ? last.text.length + last.steps.length * 50 + last.widgets.length * 100 : 0;
  const count = conv?.messages.length ?? 0;

  // Suit la réponse en cours, sauf si l'utilisateur est remonté lire plus haut.
  useEffect(() => {
    const nearBottom = window.innerHeight + window.scrollY > document.body.scrollHeight - 260;
    if (nearBottom || size === 0) endRef.current?.scrollIntoView({ block: "end" });
  }, [size, count]);

  if (!conv) return <NotFound />;

  const shareText = () =>
    conv.messages
      .map((m) => (m.role === "user" ? `${t("Question : ", "Question: ")}${m.text}` : `${t("Escale : ", "Escale: ")}${plainText(m.text)}\n${m.sources.map((s) => `[${s.n}] ${s.url}`).join("\n")}`))
      .join("\n\n");

  return (
    <>
      <Topbar title={conv.title} shareText={shareText} />
      <div className="mx-auto box-border flex w-full max-w-[820px] flex-1 flex-col gap-5.25 px-5.25 py-8.5 sm:px-8.5">
        {conv.messages.map((m, i) =>
          m.role === "user" ? (
            <div key={i} data-question className="max-w-[560px] self-end rounded-[18px_18px_4px_18px] bg-mint px-5.25 py-3.25 text-base leading-normal whitespace-pre-wrap text-black">
              {m.text}
            </div>
          ) : (
            <Answer
              key={i}
              m={m}
              anchor={`src-${i}`}
              busy={busy}
              onAsk={(q) => void ask(conv.id, q)}
              onRetry={() => void ask(conv.id, m.question)}
            />
          ),
        )}
        <div ref={endRef} />
      </div>
      <div className="sticky bottom-0 bg-petrol px-5.25 pt-2 pb-5.25 sm:px-8.5">
        <Composer onSend={(q) => void ask(conv.id, q)} onStop={() => stop(conv.id)} busy={busy} placeholder={t("Pose une autre question…", "Ask another question…")} />
      </div>
    </>
  );
}
