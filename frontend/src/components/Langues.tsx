import { changerLangue, type Langue, useLangue } from "../lib/langue";

const CHOIX: [Langue, string, string][] = [
  ["fr", "FR", "FR, français"],
  ["en", "EN", "EN, English"],
];

/** Le duo FR | EN. La pastille glisse vers la langue choisie. */
export function Langues({ className = "" }: { className?: string }) {
  const langue = useLangue();
  return (
    <div role="group" aria-label="Langue, language" className={`langues ${langue === "en" ? "est-en" : ""} ${className}`}>
      {CHOIX.map(([l, court, nom]) => (
        <button key={l} type="button" lang={l} aria-label={nom} aria-pressed={l === langue} onClick={() => changerLangue(l)}>
          {court}
        </button>
      ))}
    </div>
  );
}
