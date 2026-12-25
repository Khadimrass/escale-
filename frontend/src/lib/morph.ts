let tagged: HTMLElement | null = null;
let latest: ViewTransition | null = null;

/** Un seul élément à la fois porte le nom suivi par l'animation. */
function tag(el: HTMLElement | null) {
  if (tagged) tagged.style.viewTransitionName = "";
  tagged = el;
  if (el) el.style.viewTransitionName = "grow";
}

/** Attend un élément de la page suivante, un quart de seconde au plus. */
async function appears(selector: string): Promise<HTMLElement | null> {
  for (let i = 0; i < 12; i++) {
    const el = document.querySelector<HTMLElement>(selector);
    if (el) return el;
    await new Promise((next) => setTimeout(next, 20));
  }
  return null;
}

/**
 * Change de page en faisant grandir `from` jusqu'à l'élément `to` de la page suivante : on voit que c'est le même objet.
 * Sans prise en charge par le navigateur, ou si les animations sont réduites, la page change simplement.
 */
export function morph(from: HTMLElement | null, update: () => void, to: string): void {
  if (!from || !document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) return update();
  tag(from);
  const transition = document.startViewTransition(async () => {
    tag(null);
    update();
    tag(await appears(to));
  });
  latest = transition;
  transition.ready.catch(() => {}); // animation sautée : sans gravité
  transition.finished
    .catch(() => {})
    .then(() => {
      if (latest === transition) tag(null);
    });
}
