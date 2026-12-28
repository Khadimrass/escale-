import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useStore } from "../lib/storeContext";
import { useToast } from "../lib/toastContext";
import { useCountryName } from "../lib/useOptions";
import { Logo } from "./Brand";
import { Icon } from "./Icon";
import { Langues } from "./Langues";
import { t } from "../lib/langue";

export function Sidebar({ onEditProfile, onNavigate }: { onEditProfile: () => void; onNavigate?: () => void }) {
  const { conversations, profile, remove } = useStore();
  const countryName = useCountryName();
  const navigate = useNavigate();
  const toast = useToast();
  const { pathname } = useLocation();

  return (
    <div className="flex h-full flex-col gap-5.25 px-3.25 py-5.25">
      <div className="flex items-center px-2">
        <Link to="/" onClick={onNavigate} className="no-underline" aria-label={t("Escale, accueil", "Escale, home")}>
          <Logo />
        </Link>
        <Langues className="ml-auto" />
      </div>
      <Link
        to="/"
        onClick={onNavigate}
        className="act flex min-h-12 items-center justify-center gap-2 rounded-xl bg-petrol text-[15px] font-semibold text-white no-underline hover:bg-petrol-dk hover:text-white"
      >
        <Icon name="plus" size={18} /> {t("Nouvelle conversation", "New conversation")}
      </Link>
      <nav aria-label={t("Conversations récentes", "Recent conversations")} className="flex min-h-0 flex-1 flex-col gap-0.75 overflow-y-auto">
        <p className="mb-2 ml-3.25 text-[13px] font-semibold text-soft">{t("Récentes", "Recent")}</p>
        {conversations.length === 0 && <p className="mx-3.25 text-sm text-soft">{t("Tes questions s'afficheront ici.", "Your questions will appear here.")}</p>}
        {conversations.map((c) => (
          <div key={c.id} className="group relative">
            <NavLink
              to={`/c/${c.id}`}
              onClick={onNavigate}
              className={({ isActive }) =>
                `act flex min-h-11 items-center gap-3.25 rounded-[10px] pr-13.75 pl-3.25 text-[15px] text-ink no-underline hover:bg-mint ${isActive ? "bg-mint font-semibold" : ""}`
              }
            >
              <span className="flex text-soft">
                <Icon name="chat" size={18} />
              </span>
              <span className="truncate">{c.title}</span>
            </NavLink>
            <button
              type="button"
              aria-label={t(`Supprimer « ${c.title} »`, `Delete "${c.title}"`)}
              onClick={() => {
                const undo = remove(c.id);
                const wasOpen = pathname === `/c/${c.id}`;
                if (wasOpen) navigate("/");
                toast({
                  text: t("Conversation supprimée", "Conversation deleted"),
                  undo: () => {
                    undo();
                    if (wasOpen) navigate(`/c/${c.id}`);
                  },
                });
              }}
              className="absolute top-1/2 right-0 flex size-11 -translate-y-1/2 items-center justify-center rounded-lg text-soft opacity-0 pointer-coarse:opacity-100 group-focus-within:opacity-100 group-hover:opacity-100 hover:bg-mint-lt focus:opacity-100"
            >
              <Icon name="trash" size={16} />
            </button>
          </div>
        ))}
      </nav>
      <div className="flex flex-col gap-3.25">
        <NavLink
          to="/sources"
          onClick={onNavigate}
          className={({ isActive }) =>
            `act flex min-h-11 items-center gap-3.25 rounded-[10px] px-3.25 text-[15px] text-white no-underline hover:text-white ${isActive ? "bg-petrol-dk font-semibold" : "bg-petrol hover:bg-petrol-dk"}`
          }
        >
          <Icon name="book" size={18} /> {t("Sources officielles", "Official sources")}
        </NavLink>
        <section aria-label={t("Profil voyageur", "Traveller profile")} className="rounded-[14px] border border-line bg-mint-lt p-5.25">
          <p className="m-0 flex items-center gap-2 text-[13px] font-semibold text-soft">
            <Icon name="passport" size={16} /> {t("Ton profil voyageur", "Your traveller profile")}
          </p>
          <dl className="mt-2 mb-0 grid grid-cols-[auto_1fr] gap-x-3.25 gap-y-1.25 text-sm">
            <dt className="text-soft">{t("Passeport", "Passport")}</dt>
            <dd className="m-0 font-semibold">{countryName(profile.passport)}</dd>
            <dt className="text-soft">{t("Résidence", "Residence")}</dt>
            <dd className="m-0 font-semibold">{countryName(profile.residence)}</dd>
            <dt className="text-soft">{t("Monnaie", "Currency")}</dt>
            <dd className="m-0 font-semibold">{profile.currency}</dd>
            <dt className="text-soft">{t("Départ", "Departure")}</dt>
            <dd className="m-0 font-semibold">{profile.home}</dd>
          </dl>
          <button
            type="button"
            onClick={onEditProfile}
            className="act mt-3.25 min-h-11 w-full rounded-full border border-line bg-soft px-3.25 text-[13px] font-semibold text-white hover:bg-ink"
          >
            {t("Modifier", "Edit")}
          </button>
        </section>
      </div>
    </div>
  );
}
