// Drapeaux de flag-icons (licence MIT). Un fichier par pays : le navigateur ne charge que ceux de la page.
const FILES = import.meta.glob<string>("/node_modules/flag-icons/flags/4x3/??.svg", { eager: true, query: "?url&no-inline", import: "default" });

/** Petit drapeau devant un nom de pays. */
export function Flag({ code }: { code: string }) {
  const src = FILES[`/node_modules/flag-icons/flags/4x3/${code.toLowerCase()}.svg`];
  return src ? <img src={src} alt="" width={24} height={18} loading="lazy" className="pick__flag" /> : null;
}
