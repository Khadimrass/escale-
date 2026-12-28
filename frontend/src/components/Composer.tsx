import { useEffect, useRef, useState } from "react";
import { Icon } from "./Icon";
import { t } from "../lib/langue";

type Props = {
  onSend: (question: string) => void;
  onStop?: () => void;
  busy?: boolean;
  placeholder?: string;
  autoFocus?: boolean;
};

export function Composer({ onSend, onStop, busy = false, placeholder = t("Pose ta question : visa, transit, vols, budget…", "Ask your question: visa, transit, flights, budget…"), autoFocus }: Props) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [value]);

  const submit = () => {
    const q = value.trim();
    if (q.length < 2 || busy) return;
    onSend(q);
    setValue("");
  };

  return (
    <form
      className="no-print mx-auto flex w-full max-w-[760px] flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <div className="flex items-end gap-3.25 rounded-[18px] border-[1.5px] border-line bg-mint-lt focus-within:border-petrol focus-within:outline-3 focus-within:outline-offset-2 focus-within:outline-[#f2c14e] py-3.25 pr-3.25 pl-5.25 shadow-[0_10px_24px_-18px_rgba(22,35,43,0.5)]">
        <label className="min-w-0 flex-1">
          <span className="sr-only">{t("Ta question", "Your question")}</span>
          <textarea
            ref={ref}
            rows={1}
            value={value}
            autoFocus={autoFocus}
            maxLength={1200}
            placeholder={placeholder}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                submit();
              }
            }}
            className="block min-h-7 w-full resize-none border-0 bg-transparent py-2 text-base text-ink outline-none focus-visible:outline-none"
          />
        </label>
        {busy ? (
          <button type="button" onClick={onStop} aria-label={t("Arrêter la réponse", "Stop the answer")} className="act flex size-12 flex-none items-center justify-center rounded-xl bg-soft text-white">
            <Icon name="stop" size={20} />
          </button>
        ) : (
          <button
            type="submit"
            aria-label={t("Envoyer", "Send")}
            disabled={value.trim().length < 2}
            className="act flex size-12 flex-none items-center justify-center rounded-xl bg-petrol text-white hover:bg-petrol-dk disabled:opacity-60"
          >
            <Icon name="send" size={20} />
          </button>
        )}
      </div>
      <p className="m-0 text-center text-[12.5px] text-on-petrol">{t("Escale cite ses sources. Vérifie toujours auprès de l'ambassade ou de la compagnie avant de réserver.", "Escale cites its sources. Always check with the embassy or the airline before you book.")}</p>
    </form>
  );
}
