import { useEffect, useRef, useState } from "react";

export type Phase = "idle" | "busy" | "done";

/** Suit une action : en cours, réussie un instant, puis retour au repos. `run` renvoie true si l'action a réussi. */
export function usePhase(stay = 1600): [Phase, (action: () => Promise<unknown>) => Promise<boolean>, (phase: Phase) => void] {
  const [phase, setPhase] = useState<Phase>("idle");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  async function run(action: () => Promise<unknown>) {
    clearTimeout(timer.current);
    setPhase("busy");
    try {
      const ok = (await action()) !== false;
      setPhase(ok ? "done" : "idle");
      if (ok) timer.current = setTimeout(() => setPhase("idle"), stay);
      return ok;
    } catch (e) {
      setPhase("idle");
      throw e;
    }
  }
  return [phase, run, setPhase];
}
