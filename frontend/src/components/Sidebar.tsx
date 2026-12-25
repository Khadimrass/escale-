import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useStore } from "../lib/storeContext";
import { useToast } from "../lib/toastContext";
import { useCountryName } from "../lib/useOptions";
import { Logo } from "./Brand";
import { Icon } from "./Icon";

export function Sidebar({ onEditProfile, onNavigate }: { onEditProfile: () => void; onNavigate?: () => void }) {
  const { conversations, profile, remove } = useStore();
  const countryName = useCountryName();
  const navigate = useNavigate();
  const toast = useToast();
  const { pathname } = useLocation();

  return (
    <div className="flex h-full flex-col gap-6 px-4 py-6">
      <Link to="/" onClick={onNavigate} className="px-2 no-underline" aria-label="Escale, accueil">
        <Logo />
      </Link>
      <Link
        to="/"
        onClick={onNavigate}
        className="flex min-h-[46px] items-center justify-center gap-2 rounded-xl bg-petrol text-[15px] font-semibold text-white no-underline hover:bg-petrol-dk hover:text-white"
      >
        <Icon name="plus" size={18} /> Nouvelle conversation
      </Link>
      <nav aria-label="Conversations récentes" className="flex min-h-0 flex-1 flex-col gap-0.5 overflow-y-auto">
        <p className="mb-2 ml-3 text-[13px] font-semibold text-soft">Récentes</p>
        {conversations.length === 0 && <p className="mx-3 text-sm text-soft">Tes questions s'afficheront ici.</p>}
        {conversations.map((c) => (
          <div key={c.id} className="group relative">
            <NavLink
              to={`/c/${c.id}`}
              onClick={onNavigate}
              className={({ isActive }) =>
                `flex min-h-11 items-center gap-3 rounded-[10px] pr-12 pl-3 text-[15px] text-ink no-underline hover:bg-mint ${isActive ? "bg-mint font-semibold" : ""}`
              }
            >
              <span className="flex text-soft">
                <Icon name="chat" size={18} />
              </span>
              <span className="truncate">{c.title}</span>
            </NavLink>
            <button
              type="button"
              aria-label={`Supprimer « ${c.title} »`}
              onClick={() => {
                const undo = remove(c.id);
                const wasOpen = pathname === `/c/${c.id}`;
                if (wasOpen) navigate("/");
                toast({
                  text: "Conversation supprimée",
                  undo: () => {
                    undo();
                    if (wasOpen) navigate(`/c/${c.id}`);
                  },
                });
              }}
              className="absolute top-1/2 right-1 flex size-10 -translate-y-1/2 items-center justify-center rounded-lg text-soft opacity-0 pointer-coarse:opacity-100 group-focus-within:opacity-100 group-hover:opacity-100 hover:bg-mint-lt focus:opacity-100"
            >
              <Icon name="trash" size={16} />
            </button>
          </div>
        ))}
      </nav>
      <div className="flex flex-col gap-3">
        <NavLink
          to="/sources"
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex min-h-11 items-center gap-3 rounded-[10px] px-3 text-[15px] text-white no-underline hover:text-white ${isActive ? "bg-petrol-dk font-semibold" : "bg-petrol hover:bg-petrol-dk"}`
          }
        >
          <Icon name="book" size={18} /> Sources officielles
        </NavLink>
        <section aria-label="Profil voyageur" className="rounded-[14px] border border-line bg-mint-lt p-4">
          <p className="m-0 flex items-center gap-2 text-[13px] font-semibold text-soft">
            <Icon name="passport" size={16} /> Ton profil voyageur
          </p>
          <dl className="mt-2 mb-0 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            <dt className="text-soft">Passeport</dt>
            <dd className="m-0 font-semibold">{countryName(profile.passport)}</dd>
            <dt className="text-soft">Résidence</dt>
            <dd className="m-0 font-semibold">{countryName(profile.residence)}</dd>
            <dt className="text-soft">Monnaie</dt>
            <dd className="m-0 font-semibold">{profile.currency}</dd>
            <dt className="text-soft">Départ</dt>
            <dd className="m-0 font-semibold">{profile.home}</dd>
          </dl>
          <button
            type="button"
            onClick={onEditProfile}
            className="mt-3 min-h-9 w-full rounded-full border border-line bg-soft px-3 text-[13px] font-semibold text-white hover:bg-ink"
          >
            Modifier
          </button>
        </section>
      </div>
    </div>
  );
}
