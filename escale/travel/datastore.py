"""Accès en lecture aux jeux de données (chargés une seule fois en mémoire)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
RULES_DIR = APP_DIR / "rules"

# Territoires absents de la liste des pays (ONU) mais présents dans les données.
EXTRA_COUNTRY_NAMES = {
    "HK": "Hong Kong",
    "MO": "Macao",
    "PS": "Palestine",
    "TW": "Taïwan",
    "VA": "Vatican",
    "XK": "Kosovo",
    "KS": "Kosovo",
    "RE": "La Réunion",
    "YT": "Mayotte",
    "GP": "Guadeloupe",
    "MQ": "Martinique",
    "GF": "Guyane",
    "NC": "Nouvelle-Calédonie",
    "PF": "Polynésie française",
    "PM": "Saint-Pierre-et-Miquelon",
    "BL": "Saint-Barthélemy",
    "MF": "Saint-Martin",
    "WF": "Wallis-et-Futuna",
    "PR": "Porto Rico",
    "GU": "Guam",
    "VI": "Îles Vierges américaines",
    "AW": "Aruba",
    "CW": "Curaçao",
    "SX": "Sint Maarten",
    "BQ": "Pays-Bas caribéens",
    "GI": "Gibraltar",
    "GL": "Groenland",
    "FO": "Îles Féroé",
    "BM": "Bermudes",
    "KY": "Îles Caïmans",
    "TC": "Îles Turques-et-Caïques",
    "VG": "Îles Vierges britanniques",
    "AI": "Anguilla",
    "MS": "Montserrat",
    "FK": "Îles Malouines",
    "SH": "Sainte-Hélène",
    "IM": "Île de Man",
    "JE": "Jersey",
    "GG": "Guernesey",
    "EH": "Sahara occidental",
    "AS": "Samoa américaines",
    "MP": "Îles Mariannes du Nord",
    "CK": "Îles Cook",
    "NU": "Niue",
    "NF": "Île Norfolk",
    "CX": "Île Christmas",
    "CC": "Îles Cocos",
    "IO": "Territoire britannique de l'océan Indien",
    "UM": "Îles mineures éloignées des États-Unis",
    "AQ": "Antarctique",
}


# Noms de ville plus parlants que ceux du jeu de données pour quelques grands aéroports.
CITY_OVERRIDES = {
    "IST": "Istanbul",
    "SAW": "Istanbul",
    "CDG": "Paris",
    "ORY": "Paris",
    "DSS": "Dakar",
    "RUN": "Saint-Denis (La Réunion)",
    "ADD": "Addis-Abeba",
    "ATH": "Athènes",
    "GVA": "Genève",
    "TNR": "Antananarivo",
    "BRU": "Bruxelles",
    "FRA": "Francfort",
    "LHR": "Londres",
    "LGW": "Londres",
    "FCO": "Rome",
    "MXP": "Milan",
    "LIS": "Lisbonne",
    "BCN": "Barcelone",
    "CAI": "Le Caire",
    "MRU": "Maurice",
    "SEZ": "Mahé (Seychelles)",
    "NBO": "Nairobi",
    "DXB": "Dubaï",
    "DOH": "Doha",
    "AMS": "Amsterdam",
    "MAD": "Madrid",
}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def passports() -> dict[str, dict[str, str]]:
    return _load(DATA_DIR / "passports.json")


@lru_cache(maxsize=1)
def airports() -> dict[str, dict]:
    data = _load(DATA_DIR / "airports.json")
    for code, city in CITY_OVERRIDES.items():
        if code in data:
            data[code]["city"] = city
    return data


@lru_cache(maxsize=1)
def airlines() -> dict[str, str]:
    return _load(DATA_DIR / "airlines.json")


@lru_cache(maxsize=1)
def countries_fr() -> dict[str, str]:
    names = dict(EXTRA_COUNTRY_NAMES)
    names.update(_load(DATA_DIR / "countries_fr.json"))
    return names


@lru_cache(maxsize=1)
def transit_rules() -> dict:
    return _load(RULES_DIR / "transit_rules.json")


@lru_cache(maxsize=1)
def budget_presets() -> dict:
    return _load(RULES_DIR / "budget_presets.json")


def country_name(code: str | None) -> str:
    if not code:
        return "pays inconnu"
    return countries_fr().get(code.upper(), code.upper())


def airport(iata: str) -> dict | None:
    return airports().get((iata or "").upper())


def airport_country(iata: str) -> str | None:
    ap = airport(iata)
    return ap["country"] if ap else None


def airline_name(code: str | None) -> str | None:
    if not code:
        return None
    return airlines().get(code.upper(), code.upper())


@dataclass(frozen=True)
class EntryRequirement:
    """Exigence d'entrée normalisée pour un passeport donné vers un pays donné."""

    kind: str  # citizen | visa_free | visa_on_arrival | e_visa | eta | visa_required | no_admission | unknown
    days: int | None = None

    @property
    def label(self) -> str:
        return {
            "citizen": "Ton propre pays",
            "visa_free": f"Sans visa{f' (jusqu’à {self.days} jours)' if self.days else ''}",
            "visa_on_arrival": "Visa à l’arrivée",
            "e_visa": "e-Visa à demander en ligne",
            "eta": "Autorisation électronique (ETA) à demander",
            "visa_required": "Visa obligatoire avant le départ",
            "no_admission": "Entrée refusée aux détenteurs de ce passeport",
            "unknown": "Information indisponible",
        }[self.kind]


def entry_requirement(passport: str, destination: str) -> EntryRequirement:
    passport, destination = passport.upper(), destination.upper()
    if passport == destination:
        return EntryRequirement("citizen")
    raw = passports().get(passport, {}).get(destination)
    if raw is None:
        return EntryRequirement("unknown")
    raw = raw.strip().lower()
    if raw == "-1":
        return EntryRequirement("citizen")
    if raw.isdigit():
        return EntryRequirement("visa_free", int(raw))
    return EntryRequirement(
        {
            "visa free": "visa_free",
            "visa on arrival": "visa_on_arrival",
            "e-visa": "e_visa",
            "eta": "eta",
            "visa required": "visa_required",
            "no admission": "no_admission",
        }.get(raw, "unknown")
    )
