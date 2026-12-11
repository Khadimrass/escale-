import { useState } from "react";
import { useStore } from "../lib/storeContext";
import { useIso3 } from "../lib/useOptions";

export function Topbar({ title, shareText }: { title: string; shareText?: () => string }) {
  const { profile } = useStore();
  const iso3 = useIso3();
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
    } catch {
      /* partage annulé */
    }
  };

  return (
    <header className="flex flex-wrap items-center gap-3 border-b border-[rgba(231,247,242,0.25)] px-5 py-4 sm:px-8">
      <h1 className="m-0 min-w-0 truncate font-display text-[22px] font-extrabold text-white">{title}</h1>
      <span className="rounded-full bg-mint px-2.5 py-1 text-[12.5px] font-semibold text-petrol">
        Passeport {iso3(profile.passport)} · Résidence {iso3(profile.residence)}
      </span>
      {shareText && (
        <button type="button" onClick={share} className="no-print ml-auto min-h-10 rounded-full bg-mint-lt px-3.5 text-sm font-semibold text-ink" aria-live="polite">
          {copied ? "Copié" : "Partager"}
        </button>
      )}
    </header>
  );
}
