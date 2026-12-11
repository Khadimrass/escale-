/** localStorage peut être absent ou plein (navigation privée) : on ne plante jamais pour ça. */
export function load(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function save(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    /* stockage indisponible : la conversation reste en mémoire */
  }
}
