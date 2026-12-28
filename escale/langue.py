"""La langue de la réponse, choisie par `?langue=en` dans l'adresse. Le français par défaut."""

from contextvars import ContextVar
from typing import Literal

Langue = Literal["fr", "en"]
_langue: ContextVar[Langue] = ContextVar("langue", default="fr")


async def choisir(langue: Langue = "fr") -> None:
    """Dépendance de l'API. Asynchrone exprès : une version synchrone réglerait la langue dans un autre fil."""
    _langue.set(langue)


def courante() -> Langue:
    return _langue.get()


def t[T](fr: T, en: T) -> T:
    return en if _langue.get() == "en" else fr
