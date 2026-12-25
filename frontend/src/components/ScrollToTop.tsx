import { useLayoutEffect } from "react";
import { useLocation, useNavigationType } from "react-router-dom";

/** Une nouvelle page s'ouvre en haut ; le bouton Retour garde la position du navigateur. */
export function ScrollToTop() {
  const { pathname } = useLocation();
  const type = useNavigationType();
  useLayoutEffect(() => {
    if (type !== "POP") window.scrollTo(0, 0);
  }, [pathname, type]);
  return null;
}
