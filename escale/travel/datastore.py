"""Accès en lecture aux jeux de données (chargés une seule fois en mémoire)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..langue import Langue, courante, t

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


EXTRA_COUNTRY_NAMES_EN = {
    "HK": "Hong Kong",
    "MO": "Macau",
    "PS": "Palestine",
    "TW": "Taiwan",
    "VA": "Vatican City",
    "XK": "Kosovo",
    "KS": "Kosovo",
    "RE": "Réunion",
    "YT": "Mayotte",
    "GP": "Guadeloupe",
    "MQ": "Martinique",
    "GF": "French Guiana",
    "NC": "New Caledonia",
    "PF": "French Polynesia",
    "PM": "Saint Pierre and Miquelon",
    "BL": "Saint Barthélemy",
    "MF": "Saint Martin",
    "WF": "Wallis and Futuna",
    "PR": "Puerto Rico",
    "GU": "Guam",
    "VI": "US Virgin Islands",
    "AW": "Aruba",
    "CW": "Curaçao",
    "SX": "Sint Maarten",
    "BQ": "Caribbean Netherlands",
    "GI": "Gibraltar",
    "GL": "Greenland",
    "FO": "Faroe Islands",
    "BM": "Bermuda",
    "KY": "Cayman Islands",
    "TC": "Turks and Caicos Islands",
    "VG": "British Virgin Islands",
    "AI": "Anguilla",
    "MS": "Montserrat",
    "FK": "Falkland Islands",
    "SH": "Saint Helena",
    "IM": "Isle of Man",
    "JE": "Jersey",
    "GG": "Guernsey",
    "EH": "Western Sahara",
    "AS": "American Samoa",
    "MP": "Northern Mariana Islands",
    "CK": "Cook Islands",
    "NU": "Niue",
    "NF": "Norfolk Island",
    "CX": "Christmas Island",
    "CC": "Cocos Islands",
    "IO": "British Indian Ocean Territory",
    "UM": "US Minor Outlying Islands",
    "AQ": "Antarctica",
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

# En anglais, le jeu de données convient, sauf quand il nomme le village de l'aéroport.
CITY_OVERRIDES_EN = {
    "IST": "Istanbul",
    "DSS": "Dakar",
    "RUN": "Saint-Denis (Réunion)",
    "FRA": "Frankfurt",
    "MRU": "Mauritius",
    "SEZ": "Mahé (Seychelles)",
}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def passports() -> dict[str, dict[str, str]]:
    return _load(DATA_DIR / "passports.json")


def airports() -> dict[str, dict]:
    return _airports(courante())


@lru_cache(maxsize=2)
def _airports(langue: Langue) -> dict[str, dict]:
    data = _load(DATA_DIR / "airports.json")
    for code, city in (CITY_OVERRIDES_EN if langue == "en" else CITY_OVERRIDES).items():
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
def countries_en() -> dict[str, str]:
    names = dict(EXTRA_COUNTRY_NAMES_EN)
    names.update(_load(DATA_DIR / "countries_en.json"))
    return names


def countries() -> dict[str, str]:
    return t(countries_fr, countries_en)()


def transit_rules() -> dict:
    return _rules("transit_rules.json", courante())


def budget_presets() -> dict:
    return _rules("budget_presets.json", courante())


@lru_cache(maxsize=4)
def _rules(name: str, langue: Langue) -> dict:
    """Les règles ne sont écrites qu'une fois : en anglais, seuls leurs textes sont remplacés (voir rules/en.json)."""
    rules = _load(RULES_DIR / name)
    return _translated(rules, _load(RULES_DIR / "en.json")) if langue == "en" else rules


def _translated(x, english: dict[str, str]):
    if isinstance(x, dict):
        return {k: _translated(v, english) for k, v in x.items()}
    if isinstance(x, list):
        return [_translated(v, english) for v in x]
    return english.get(x, x) if isinstance(x, str) else x


def country_name(code: str | None) -> str:
    if not code:
        return t("pays inconnu", "unknown country")
    return countries().get(code.upper(), code.upper())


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
        days = t(f" (jusqu’à {self.days} jours)", f" (up to {self.days} days)") if self.days else ""
        return {
            "citizen": t("Ton propre pays", "Your own country"),
            "visa_free": t("Sans visa", "Visa-free") + days,
            "visa_on_arrival": t("Visa à l’arrivée", "Visa on arrival"),
            "e_visa": t("e-Visa à demander en ligne", "E-visa to request online"),
            "eta": t("Autorisation électronique (ETA) à demander", "Electronic travel authorisation (ETA) to request"),
            "visa_required": t("Visa obligatoire avant le départ", "Visa required before you leave"),
            "no_admission": t("Entrée refusée aux détenteurs de ce passeport", "Entry refused to holders of this passport"),
            "unknown": t("Information indisponible", "Information not available"),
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
