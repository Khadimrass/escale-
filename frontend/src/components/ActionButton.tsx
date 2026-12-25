import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { Phase } from "../lib/usePhase";

/** La coche qui se dessine (voir gestes.css). */
export function DrawnCheck({ size = 18 }: { size?: number }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round" className="drawn">
      <path pathLength={1} d="M5 12.5l4.5 4.5L19 7" />
    </svg>
  );
}

function Spin() {
  return (
    <svg aria-hidden="true" width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3} strokeLinecap="round" className="spin">
      <circle cx={12} cy={12} r={9} strokeOpacity={0.25} />
      <path d="M21 12a9 9 0 0 0-9-9" />
    </svg>
  );
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { phase: Phase; busy: string; done: string; children: ReactNode };

/** Un bouton qui montre son état : le texte de repos, l'attente, puis une coche verte quand c'est fait. */
export function ActionButton({ phase, busy, done, children, className = "", disabled, ...rest }: Props) {
  const off = (p: Phase) => (phase === p ? "" : "is-off");
  return (
    <button {...rest} disabled={disabled || phase === "busy"} aria-busy={phase === "busy"} className={`act ${phase === "idle" ? "" : `is-${phase}`} ${className}`}>
      <span className="act__texts">
        <span className={off("idle")}>{children}</span>
        <span className={off("busy")}>
          <Spin />
          {busy}
        </span>
        <span className={off("done")}>
          <DrawnCheck />
          {done}
        </span>
      </span>
    </button>
  );
}
