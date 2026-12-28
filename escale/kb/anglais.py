"""Les documents sont en français : une question en anglais est traduite mot à mot avant la recherche."""

from __future__ import annotations

import re
from functools import lru_cache

from ..travel import datastore as ds

# Les expressions d'abord : « connecting flight » avant « flight ».
MOTS = {
    "airport transit visa": "visa de transit aeroportuaire",
    "transit visa": "visa de transit aeroportuaire",
    "atv": "vta",
    "connecting flight": "correspondance",
    "connection": "correspondance",
    "layover": "escale correspondance",
    "stopover": "escale correspondance",
    "international area": "zone internationale",
    "transit area": "zone transit",
    "transit zone": "zone transit",
    "residence permit": "titre sejour",
    "residence card": "titre sejour",
    "family member": "membre famille",
    "common list": "liste commune",
    "budget per day": "budget jour",
    "daily budget": "budget jour",
    "opening hours": "horaire",
    "hotel": "hotel",
    "airport": "aeroport",
    "airline": "compagnie",
    "passport": "passeport",
    "nationality": "nationalite",
    "nationalities": "nationalites",
    "exempt": "dispenses",
    "exempted": "dispenses",
    "exemption": "dispenses",
    "exemptions": "dispenses",
    "require": "exige",
    "requires": "exige",
    "required": "exige",
    "requirement": "exige",
    "price": "tarif",
    "prices": "tarif",
    "cost": "tarif",
    "costs": "tarif",
    "fee": "tarif",
    "fees": "tarif",
    "day": "jour",
    "days": "jours",
    "month": "mois",
    "night": "nuit",
    "overnight": "nuit",
    "hours": "heures",
    "terminal": "terminal",
    "apply": "demande",
    "application": "demande",
    "online": "ligne",
    "extension": "prolongation",
    "extend": "prolongation",
    "stay": "sejour",
    "tourist": "touristique",
    "list": "liste",
    "leave": "sortir",
    "exit": "sortir",
    "change": "changer",
    "ticket": "billet",
    "crew": "equipage",
    "seafarers": "marins",
    "double": "double",
    "multiple": "multiple",
    "single": "simple",
    "consulate": "consulat",
    "embassy": "ambassade",
    "schengen area": "espace schengen",
    "european": "europeenne",
    "german": "allemagne",
    "french": "france",
    "spanish": "espagne",
    "dutch": "pays-bas",
    "senegalese": "senegal",
    "malagasy": "madagascar",
    "ethiopian": "ethiopian",
    "turkish": "turquie",
    "turkey": "turquie",
    "uk": "royaume-uni",
    "eu": "union europeenne",
    "frankfurt": "francfort",
    "brussels": "bruxelles",
    "barcelona": "barcelone",
    "addis ababa": "addis-abeba",
}


@lru_cache(maxsize=1)
def _lexique() -> tuple[re.Pattern, dict[str, str]]:
    from .store import fold

    pays = {fold(en): fold(ds.countries_fr()[code]) for code, en in ds.countries_en().items() if code in ds.countries_fr()}
    mots = pays | MOTS
    motif = "|".join(re.escape(m) for m in sorted(mots, key=len, reverse=True))
    return re.compile(rf"\b(?:{motif})\b"), mots


def en_francais(question: str) -> str:
    from .store import fold

    motif, mots = _lexique()
    return motif.sub(lambda m: mots[m.group()], fold(question))
