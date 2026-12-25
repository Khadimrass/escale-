import { createContext, useContext } from "react";
import type { Conversation, Profile } from "./types";

export type Store = {
  conversations: Conversation[];
  profile: Profile;
  setProfile: (p: Profile) => void;
  ask: (id: string, question: string) => Promise<void>;
  stop: (id: string) => void;
  /** Supprime une conversation et renvoie de quoi annuler. */
  remove: (id: string) => () => void;
};

export const StoreContext = createContext<Store | null>(null);

export function useStore(): Store {
  const s = useContext(StoreContext);
  if (!s) throw new Error("useStore hors de StoreProvider");
  return s;
}

export function newId(): string {
  return Math.random().toString(36).slice(2, 10);
}
