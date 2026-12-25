import { useState } from "react";
import { useStore } from "../lib/storeContext";
import { useToast } from "../lib/toastContext";
import { useIso3 } from "../lib/useOptions";
import { SwapIcon } from "./Icon";

export function Topbar({ title, shareText }: { title: string; shareText?: () => string }) {
  const { profile } = useStore();
  const iso3 = useIso3();
  const toast = useToast();
  const [copied, setCopied] = useState(false);

  const share = async () => {
    if (!shareText) return;
    const text = shareText();
    try {
      if (navigator.share) await navigator.share({ title: `Escale : ${title}`, text });
      else {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return; // partage annulé
      toast({ text: "La copie n'a pas marché. Sélectionne le texte à la main.", tone: "error" });
    }
  };

  return (
    <header className="flex flex-wrap items-center gap-3 border-b border-[rgba(231,247,242,0.25)] px-4 py-4 sm:px-8">
      <h1 className="m-0 min-w-0 truncate font-display text-[22px] font-extrabold text-white">{title}</h1>
      <span className="rounded-full bg-mint px-3 py-1 text-[12.5px] font-semibold text-petrol">
        Passeport {iso3(profile.passport)} · Résidence {iso3(profile.residence)}
      </span>
      {shareText && (
        <button type="button" onClick={share} className="no-print ml-auto inline-flex min-h-10 items-center gap-2 rounded-full bg-mint-lt px-4 text-sm font-semibold text-ink" aria-live="polite">
          <SwapIcon from="share" to="check" on={copied} size={16} />
          {copied ? "Copié" : "Partager"}
        </button>
      )}
    </header>
  );
}
