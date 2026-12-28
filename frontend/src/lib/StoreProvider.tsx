import { useCallback, useEffect, useMemo, useReducer, useRef, useState, type ReactNode } from "react";
import { chatBody, streamChat } from "./api";
import { DEFAULT_PROFILE, historyOf, reducer, restore } from "./chatState";
import { load, save } from "./storage";
import { StoreContext } from "./storeContext";
import type { Profile } from "./types";
import { t } from "./langue";

const CONV_KEY = "escale.conversations";
const PROFILE_KEY = "escale.profile";

function loadProfile(): Profile {
  try {
    return { ...DEFAULT_PROFILE, ...(JSON.parse(load(PROFILE_KEY) ?? "{}") as Partial<Profile>) };
  } catch {
    return DEFAULT_PROFILE;
  }
}

export function StoreProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, undefined, () => restore(load(CONV_KEY)));
  const [profile, setProfileState] = useState<Profile>(loadProfile);
  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  }, [state]);
  const controllers = useRef(new Map<string, AbortController>());

  useEffect(() => {
    // Pas d'écriture à chaque morceau de texte : on attend la fin des réponses en cours.
    if (state.conversations.some((c) => c.messages.some((m) => m.role === "assistant" && m.status === "streaming"))) return;
    save(CONV_KEY, JSON.stringify(state));
  }, [state]);

  const setProfile = useCallback((p: Profile) => {
    setProfileState(p);
    save(PROFILE_KEY, JSON.stringify(p));
  }, []);

  const ask = useCallback(
    async (id: string, question: string) => {
      const history = historyOf(stateRef.current.conversations.find((c) => c.id === id));
      dispatch({ type: "start", id, question, now: Date.now() });
      const controller = new AbortController();
      controllers.current.set(id, controller);
      try {
        await streamChat(chatBody(question, profile, history), (event) => dispatch({ type: "event", id, event }), controller.signal);
      } catch (e) {
        const aborted = e instanceof DOMException && e.name === "AbortError";
        dispatch({ type: "fail", id, message: aborted ? t("Réponse arrêtée.", "Answer stopped.") : e instanceof Error ? e.message : t("Erreur réseau.", "Network error.") });
      } finally {
        controllers.current.delete(id);
      }
    },
    [profile],
  );

  const stop = useCallback((id: string) => controllers.current.get(id)?.abort(), []);
  const remove = useCallback((id: string) => {
    const index = stateRef.current.conversations.findIndex((c) => c.id === id);
    const conversation = stateRef.current.conversations[index];
    controllers.current.get(id)?.abort();
    dispatch({ type: "remove", id });
    return () => {
      if (conversation) dispatch({ type: "putBack", conversation, index });
    };
  }, []);

  const value = useMemo(() => ({ conversations: state.conversations, profile, setProfile, ask, stop, remove }), [state, profile, setProfile, ask, stop, remove]);
  return <StoreContext value={value}>{children}</StoreContext>;
}
