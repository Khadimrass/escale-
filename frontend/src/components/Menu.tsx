import { type CSSProperties, type KeyboardEvent, type PointerEvent, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { type Choice, filterChoices, fold, rubber } from "../lib/choices";
import { DrawnCheck } from "./ActionButton";
import { t } from "../lib/langue";

type Props<T> = {
  /** Ce que l'on choisit : « Passeport », « Monnaie »… */
  label: string;
  value: T;
  choices: Choice<T>[];
  onChange: (value: T) => void;
  /** Un champ de recherche en haut, pour les longues listes */
  search?: string;
  /** Ce qu'affiche le bouton quand aucun choix ne correspond à la valeur */
  empty?: string;
  /** La liste vient du serveur : appelé à chaque lettre, `choices` contient alors déjà la réponse */
  onQuery?: (query: string) => void;
  loading?: boolean;
  /** Ce qu'on lit avant d'avoir écrit, quand la liste vient du serveur */
  hint?: string;
  /** Le choix actuel, s'il n'est pas dans `choices` */
  selected?: Choice<T>;
  /** Dans une fenêtre qui défile : le menu se pose par-dessus */
  floating?: boolean;
  className?: string;
};

const media = (q: string) => typeof matchMedia === "function" && matchMedia(q).matches;
const LEAVE = 140;

const Stroke = ({ d, size = 18 }: { d: string; size?: number }) => (
  <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

/**
 * Une liste déroulante dessinée par le site. Elle s'ouvre depuis son bouton, le reste de la page s'efface derrière.
 * Sur téléphone, elle monte du bas de l'écran et se ferme en la tirant. Clavier : flèches, Entrée, Échap, premières lettres.
 */
export function Menu<T extends string | number>({ label, value, choices, onChange, search, onQuery, loading = false, hint, selected, empty = "Choisir", floating = false, className = "" }: Props<T>) {
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const pulled = useRef<number | null>(null);
  const [state, setState] = useState<"closed" | "open" | "leaving">("closed");
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [place, setPlace] = useState({ side: "", style: {} as CSSProperties });

  const [start] = useState(value); // à l'ouverture de la page, la valeur est juste là : seul un changement s'anime
  const current = choices.find((c) => c.value === value) ?? selected;
  const rows = useMemo(() => (onQuery ? choices : filterChoices(choices, query)), [onQuery, choices, query]);

  useEffect(() => () => clearTimeout(timer.current), []);

  function open() {
    clearTimeout(timer.current);
    const r = box.current!.getBoundingClientRect();
    const height = search ? 372 : Math.min(372, choices.length * 44 + 18);
    const up = innerHeight - r.bottom < height + 8 && r.top > innerHeight - r.bottom;
    const width = Math.max(r.width, 280);
    const style = { "--top": `${Math.max(8, up ? r.top - height - 8 : Math.min(r.bottom + 8, innerHeight - height - 8))}px`, "--left": `${Math.max(8, Math.min(r.left, innerWidth - width - 8))}px`, "--width": `${width}px` };
    setPlace({ side: floating ? "is-fixed" : `${up ? "is-up" : ""} ${r.left + width > innerWidth - 8 ? "is-right" : ""}`, style: style as CSSProperties });
    setQuery("");
    onQuery?.("");
    setPicked(null);
    setActive(Math.max(0, choices.findIndex((c) => c.value === value)));
    setState("open");
  }

  function close(after = 0) {
    clearTimeout(timer.current);
    trigger.current?.focus({ preventScroll: true });
    timer.current = setTimeout(() => {
      setState("leaving");
      timer.current = setTimeout(() => setState("closed"), LEAVE);
    }, after);
  }

  function pick(i: number) {
    const c = rows[i];
    if (!c || picked !== null) return;
    setPicked(i);
    onChange(c.value);
    close(180); // le temps de voir ce qu'on a choisi
  }

  // Sur écran tactile, on ne sort pas le clavier tout de suite : il cacherait la liste.
  useLayoutEffect(() => {
    if (state !== "open") return;
    (search && !media("(pointer: coarse)") ? field.current : list.current)?.focus({ preventScroll: true });
    const l = list.current;
    const on = l?.querySelector<HTMLElement>('[data-active="true"]');
    if (l && on) l.scrollTop = on.offsetTop - (l.clientHeight - on.clientHeight) / 2; // le choix actuel au milieu
  }, [state, search]);

  // Quand le clavier du téléphone sort, le menu se pose juste au-dessus.
  useEffect(() => {
    const view = window.visualViewport;
    if (state !== "open" || !view) return;
    const fit = () => {
      menu.current?.style.setProperty("--keyboard", `${Math.max(0, innerHeight - view.height - view.offsetTop)}px`);
      menu.current?.style.setProperty("--room", `${view.height}px`);
    };
    fit();
    view.addEventListener("resize", fit);
    view.addEventListener("scroll", fit);
    return () => {
      view.removeEventListener("resize", fit);
      view.removeEventListener("scroll", fit);
    };
  }, [state]);

  // Téléphone : on tire le menu par son titre. Vers le bas il suit le doigt, vers le haut il résiste.
  function pull(e: PointerEvent) {
    const m = menu.current;
    if (!m || (e.target as Element).closest("button")) return;
    if (e.type === "pointerdown") {
      pulled.current = e.clientY;
      m.classList.remove("is-back");
      (e.currentTarget as Element).setPointerCapture(e.pointerId);
    } else if (pulled.current !== null) {
      const d = e.clientY - pulled.current;
      if (e.type === "pointermove") m.style.setProperty("--pull", `${d > 0 ? d : -rubber(-d)}px`);
      else {
        pulled.current = null;
        if (e.type === "pointerup" && d > 89) close();
        else {
          m.classList.add("is-back");
          m.style.setProperty("--pull", "0px");
        }
      }
    }
  }

  function move(to: number) {
    const i = Math.min(rows.length - 1, Math.max(0, to));
    setActive(i);
    requestAnimationFrame(() => list.current?.querySelector('[data-active="true"]')?.scrollIntoView?.({ block: "nearest" }));
  }

  function onKey(e: KeyboardEvent) {
    const typing = e.target === field.current;
    const steps: Record<string, number> = { ArrowDown: active + 1, ArrowUp: active - 1, ...(typing ? {} : { Home: 0, End: rows.length - 1 }) };
    if (e.key in steps) move(steps[e.key]);
    else if (e.key === "Enter" || (e.key === " " && !typing)) pick(active);
    else if (e.key === "Escape" || e.key === "Tab") close();
    else if (!typing && e.key.length === 1 && !e.ctrlKey && !e.metaKey) {
      const i = rows.findIndex((c) => fold(c.label).startsWith(fold(e.key)));
      if (i < 0) return;
      move(i);
    } else return;
    e.preventDefault();
    e.stopPropagation(); // Échap ferme le menu, pas la fenêtre qui le contient
  }

  const row = (i: number) => `${id}-${i}`;
  const shown = state !== "closed";
  const leaving = state === "leaving" ? "is-leaving" : "";
  const on = rows[active] ? row(active) : undefined;
  return (
    <div ref={box} className={`pick ${shown ? "is-shown" : ""} ${state === "open" ? "is-open" : ""} ${className}`}>
      <button
        ref={trigger}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={state === "open"}
        aria-label={`${label}${t(" : ", ": ")}${current?.label ?? empty}`}
        onClick={() => (state === "open" ? close() : open())}
        onKeyDown={(e) => {
          if (state !== "open" && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
            e.preventDefault();
            open();
          }
        }}
        className="pick__button"
      >
        <span key={String(value)} className={`pick__value ${value === start ? "" : "is-fresh"}`}>
          {current?.icon}
          <span className="pick__text">{current?.label ?? empty}</span>
        </span>
        <span className="pick__chevron">
          <Stroke d="M6 9l6 6 6-6" />
        </span>
      </button>

      {shown && (
        <>
          <div aria-hidden="true" className={`pick__veil ${leaving}`} onClick={() => close()} />
          <div ref={menu} onKeyDown={onKey} style={place.style} className={`pick__menu ${search ? "is-long" : ""} ${place.side} ${leaving}`}>
            <div className="pick__head" onPointerDown={pull} onPointerMove={pull} onPointerUp={pull} onPointerCancel={pull}>
              {label}
              <button type="button" aria-label={t("Fermer", "Close")} onClick={() => close()} className="pick__close">
                <Stroke d="M6 6l12 12M18 6L6 18" size={22} />
              </button>
            </div>
            {search && (
              <div className="pick__search">
                <Stroke d="M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0zM20 20l-4-4" />
                <input
                  ref={field}
                  role="combobox"
                  aria-label={t(`Chercher : ${label.toLowerCase()}`, `Search: ${label.toLowerCase()}`)}
                  aria-expanded="true"
                  aria-controls={`${id}-list`}
                  aria-activedescendant={on}
                  autoComplete="off"
                  placeholder={search}
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value);
                    onQuery?.(e.target.value);
                    setActive(0);
                    list.current?.scrollTo?.(0, 0);
                  }}
                />
              </div>
            )}
            <ul ref={list} id={`${id}-list`} role="listbox" aria-label={label} tabIndex={-1} aria-activedescendant={on} className="pick__list">
              {rows.length === 0 && (loading ? [0, 1, 2].map((i) => <li key={i} aria-hidden="true" className="pick__option"><span className="bone" style={{ width: `${72 - i * 13}%`, height: 16 }} /></li>) : <li className="pick__empty">{onQuery && query.trim().length < 2 ? hint : t(`Rien ne correspond à « ${query} ».`, `Nothing matches "${query}".`)}</li>)}
              {rows.map((c, i) => {
                const chosen = picked === null ? c.value === value : picked === i;
                return (
                  <li
                    key={c.value}
                    id={row(i)}
                    role="option"
                    aria-selected={chosen}
                    data-active={i === active}
                    onMouseMove={() => i !== active && setActive(i)}
                    onClick={() => pick(i)}
                    className={`pick__option ${picked === i ? "is-picked" : ""}`}
                  >
                    {c.icon}
                    <span className="pick__text">{c.label}</span>
                    {c.detail && <span className="pick__detail">{c.detail}</span>}
                    {chosen && (
                      <span className="pick__mark">
                        <DrawnCheck />
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        </>
      )}
    </div>
  );
}
