import { lazy, Suspense, useEffect, useState } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import { Logo } from "./components/Brand";
import { Icon } from "./components/Icon";
import { Langues } from "./components/Langues";
import { ProfileDialog } from "./components/ProfileDialog";
import { ScrollToTop } from "./components/ScrollToTop";
import { Sidebar } from "./components/Sidebar";
import { useStore } from "./lib/storeContext";
import { useToast } from "./lib/toastContext";
import { ConversationPage } from "./pages/Conversation";
import { Home } from "./pages/Home";
import { NotFound } from "./pages/NotFound";
import { t, titrer, useLangue } from "./lib/langue";

const SourcesPage = lazy(() => import("./pages/Sources"));

export default function App() {
  useLangue();
  const { profile, setProfile, conversations } = useStore();
  const { pathname } = useLocation();
  const page = pathname === "/sources" ? t("Sources officielles", "Official sources") : conversations.find((c) => pathname === `/c/${c.id}`)?.title;
  useEffect(() =>
    titrer(
      page ? `${page} | Escale` : t("Escale : assistant de voyage", "Escale: travel assistant"),
      t("Escale, assistant IA de voyage : visas, escales, vols et budget, avec les sources officielles.", "Escale, an AI travel assistant: visas, layovers, flights and budget, with official sources."),
    ),
  );
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawer]);

  return (
    <div className="flex min-h-dvh bg-mint-lt text-ink">
      <ScrollToTop />
      <a href="#contenu" className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3.25 focus:py-2">
        {t("Aller au contenu", "Skip to content")}
      </a>
      <aside className="no-print sticky top-0 hidden h-dvh w-[288px] flex-none bg-mint-lt lg:block">
        <Sidebar onEditProfile={() => setEditing(true)} />
      </aside>

      {drawer && (
        <div className="no-print fixed inset-0 z-40 lg:hidden">
          <button type="button" aria-label={t("Fermer le menu", "Close the menu")} className="drawer-shade absolute inset-0 bg-[rgba(22,35,43,0.55)]" onClick={() => setDrawer(false)} />
          <aside className="drawer absolute inset-y-0 left-0 w-[min(300px,85vw)] bg-mint-lt shadow-xl" aria-label="Menu">
            <Sidebar
              onEditProfile={() => {
                setDrawer(false);
                setEditing(true);
              }}
              onNavigate={() => setDrawer(false)}
            />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col bg-petrol">
        <header className="no-print flex items-center gap-2 bg-mint-lt px-3.25 py-3.25 lg:hidden">
          <button type="button" aria-label="Menu" onClick={() => setDrawer(true)} className="act flex size-12 items-center justify-center rounded-xl text-ink">
            <Icon name="menu" size={22} />
          </button>
          <Link to="/" className="no-underline" aria-label={t("Escale, accueil", "Escale, home")}>
            <Logo size={28} />
          </Link>
          <Langues className="ml-auto" />
          <Link to="/" aria-label={t("Nouvelle conversation", "New conversation")} className="act flex size-12 items-center justify-center rounded-xl bg-petrol text-white hover:text-white">
            <Icon name="plus" size={20} />
          </Link>
        </header>
        <main id="contenu" className="flex min-w-0 flex-1 flex-col bg-petrol">
          <Suspense fallback={<Waiting />}>
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/c/:id" element={<ConversationPage />} />
              <Route path="/sources" element={<SourcesPage />} />
              <Route path="*" element={<NotFound />} />
            </Routes>
          </Suspense>
        </main>
      </div>
      <ProfileDialog
        open={editing}
        profile={profile}
        onClose={() => setEditing(false)}
        onSave={(p) => {
          setProfile(p);
          toast({ text: t("Profil enregistré", "Profile saved") });
        }}
      />
    </div>
  );
}

/** La forme de la page à venir, le temps de la charger. */
function Waiting() {
  return (
    <div className="flex flex-col gap-3.25 p-5.25 sm:p-8.5">
      <p role="status" className="sr-only">
        {t("Chargement…", "Loading…")}
      </p>
      <span className="bone" style={{ width: "38%", height: 34 }} />
      <span className="bone" style={{ width: "62%", height: 16 }} />
      <span className="bone" style={{ height: 233, borderRadius: 21 }} />
    </div>
  );
}
