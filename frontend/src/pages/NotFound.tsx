import { Link } from "react-router-dom";
import { t } from "../lib/langue";

export function NotFound() {
  return (
    <div className="mx-auto flex max-w-[560px] flex-1 flex-col justify-center gap-3.25 px-8.5 py-13.75 text-white">
      <h1 className="m-0 font-display text-4xl font-semibold">{t("Page introuvable", "Page not found")}</h1>
      <p className="m-0 text-on-petrol">{t("Cette conversation n'existe pas sur cet appareil : elles sont gardées dans ton navigateur.", "This conversation does not exist on this device: conversations are kept in your browser.")}</p>
      <Link to="/" className="self-start rounded-xl bg-mint-lt px-5.25 py-3.25 font-semibold text-ink no-underline">
        {t("Nouvelle conversation", "New conversation")}
      </Link>
    </div>
  );
}
