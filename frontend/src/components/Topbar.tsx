import { useStore } from "../lib/storeContext";
import { useToast } from "../lib/toastContext";
import { useIso3 } from "../lib/useOptions";
import { usePhase } from "../lib/usePhase";
import { ActionButton } from "./ActionButton";
import { Icon } from "./Icon";
import { t } from "../lib/langue";

export function Topbar({ title, shareText }: { title: string; shareText?: () => string }) {
  const { profile } = useStore();
  const iso3 = useIso3();
  const toast = useToast();
  const [phase, run] = usePhase(2000);

  const share = async () => {
    if (!shareText) return;
    const text = shareText();
    try {
      if (navigator.share) await navigator.share({ title: `${t("Escale : ", "Escale: ")}${title}`, text });
      else await run(() => navigator.clipboard.writeText(text));
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return; // partage annulé
      toast({ text: t("La copie n'a pas marché. Sélectionne le texte à la main.", "Copying did not work. Select the text by hand."), tone: "error" });
    }
  };

  return (
    <header className="flex flex-wrap items-center gap-3.25 border-b border-[rgba(231,247,242,0.25)] px-5.25 py-3.25 sm:px-8.5">
      <h1 className="m-0 min-w-0 truncate font-display text-[22px] font-semibold text-white">{title}</h1>
      <span className="rounded-full bg-mint px-3.25 py-1.25 text-[12.5px] font-semibold text-petrol">
        {t("Passeport", "Passport")} {iso3(profile.passport)} · {t("Résidence", "Residence")} {iso3(profile.residence)}
      </span>
      {shareText && (
        <ActionButton type="button" phase={phase} busy={t("Copie…", "Copying…")} done={t("Copié", "Copied")} onClick={() => void share()} className="no-print ml-auto inline-flex min-h-11 cursor-pointer items-center rounded-full bg-mint-lt px-5.25 text-sm font-semibold text-ink hover:bg-white">
          <Icon name="share" size={16} /> {t("Partager", "Share")}
        </ActionButton>
      )}
    </header>
  );
}
