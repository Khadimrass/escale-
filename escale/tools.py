"""Outils que l'agent peut appeler. Chaque outil renvoie des données vérifiables et les sources qui les fondent.

Les sources sont référencées par des identifiants courts (S1, S2…) attribués par un `SourceRegistry`
propre à chaque question : le modèle cite ces identifiants, l'interface les renumérote [1], [2]…
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from .kb import store
from .langue import t
from .travel import datastore as ds
from .travel import engine
from .travel.budget import compute_budget
from .travel.models import BudgetRequest, Itinerary, Journey, Profile, SearchRequest, Segment, Status
from .travel.providers import ProviderError, get_provider
from .travel.rates import convert, eur_rates

STAMP_TONE = {
    Status.ok: "ok",
    Status.info: "ok",
    Status.action: "action",
    Status.check: "check",
    Status.likely: "visa",
    Status.required: "visa",
    Status.blocked: "visa",
}


class ToolError(Exception):
    """Erreur expliquée au modèle (et à l'utilisateur) sans interrompre la conversation."""


@dataclass
class SourceRegistry:
    refs: dict[str, str] = field(default_factory=dict)  # clé de source -> S1
    flight_prices: dict[float, bool] = field(default_factory=dict)  # prix trouvés -> aller-retour ?
    items: dict[str, dict] = field(default_factory=dict)  # S1 -> métadonnées

    def ref(self, key: str) -> str:
        """`key` est un identifiant de document de la base ou une URL."""
        src = store.sources().get(key) or store.source_for_url(key)
        canonical = src.id if src else key
        if canonical not in self.refs:
            r = f"S{len(self.refs) + 1}"
            self.refs[canonical] = r
            if src:
                meta = src.public()
            else:
                host = key.split("//")[-1].split("/")[0].removeprefix("www.")
                meta = {
                    "id": key,
                    "title": host,
                    "publisher": host,
                    "country": "",
                    "kind": t("Page web", "Web page"),
                    "url": key,
                    "read_on": None,
                }
            self.items[r] = meta
        return self.refs[canonical]

    def refs_for(self, keys) -> list[str]:
        out: list[str] = []
        for k in keys:
            r = self.ref(k)
            if r not in out:
                out.append(r)
        return out

    def listing(self, refs) -> list[dict]:
        return [{"ref": r, "title": self.items[r]["title"], "url": self.items[r]["url"]} for r in refs]


# --------------------------------------------------------------------------- résolution des lieux

# Aéroport principal des villes ambiguës ou dont le nom français diffère du jeu de données.
CITY_AIRPORTS = {
    "istanbul": "IST",
    "paris": "CDG",
    "londres": "LHR",
    "london": "LHR",
    "new york": "JFK",
    "dubai": "DXB",
    "dubaï": "DXB",
    "dakar": "DSS",
    "addis-abeba": "ADD",
    "addis abeba": "ADD",
    "addis": "ADD",
    "antananarivo": "TNR",
    "tananarive": "TNR",
    "amsterdam": "AMS",
    "francfort": "FRA",
    "munich": "MUC",
    "madrid": "MAD",
    "bruxelles": "BRU",
    "rome": "FCO",
    "milan": "MXP",
    "doha": "DOH",
    "nairobi": "NBO",
    "casablanca": "CMN",
    "le caire": "CAI",
    "johannesburg": "JNB",
    "maurice": "MRU",
    "athenes": "ATH",
    "geneve": "GVA",
    "zurich": "ZRH",
    "lisbonne": "LIS",
    "barcelone": "BCN",
    "ankara": "ESB",
    "izmir": "ADB",
    "abidjan": "ABJ",
}
# Aéroports fermés ou sans vols de ligne, encore présents dans le jeu de données : un billet n'y mène pas.
WITHOUT_AIRLINES = {"ISL", "DKR", "TXL", "THF", "SXF", "PNH", "LBG"}
HOME_AIRPORTS = {
    "US": "JFK",
    "GB": "LHR",
    "CA": "YUL",
    "IT": "FCO",
    "ES": "MAD",
    "PT": "LIS",
    "CH": "GVA",
    "SE": "ARN",
    "NO": "OSL",
    "DK": "CPH",
    "AT": "VIE",
    "ML": "BKO",
    "GN": "CKY",
    "MR": "NKC",
    "GM": "BJL",
    "BF": "OUA",
    "NE": "NIM",
    "TG": "LFW",
    "BJ": "COO",
    "GH": "ACC",
    "NG": "LOS",
    "CM": "DLA",
    "GA": "LBV",
    "CG": "BZV",
    "CD": "FIH",
    "TD": "NDJ",
    "CV": "RAI",
    "GW": "OXB",
    "TN": "TUN",
    "DZ": "ALG",
    "EG": "CAI",
    "ET": "ADD",
    "KE": "NBO",
    "ZA": "JNB",
    "KM": "HAH",
    "DJ": "JIB",
    "AE": "DXB",
    "QA": "DOH",
    "SA": "JED",
    "IN": "DEL",
    "CN": "PEK",
    "JP": "NRT",
    "TR": "IST",
    "SN": "DSS",
    "FR": "CDG",
    "MG": "TNR",
    "MA": "CMN",
    "CI": "ABJ",
    "BE": "BRU",
    "DE": "FRA",
    "NL": "AMS",
}


def resolve_airport(value: str) -> str:
    """Code IATA à partir d'un code ou d'un nom de ville."""
    v = (value or "").strip()
    if len(v) == 3 and ds.airport(v.upper()):
        return v.upper()
    folded = store.fold(v)
    if folded in {store.fold(k) for k in CITY_AIRPORTS}:
        return next(code for k, code in CITY_AIRPORTS.items() if store.fold(k) == folded)
    best = None
    for code, ap in ds.airports().items():
        if code in WITHOUT_AIRLINES:
            continue
        city, name = store.fold(ap.get("city") or ""), store.fold(ap.get("name") or "")
        if folded and (city == folded or folded in name):
            # On préfère le grand aéroport international de la ville.
            score = (0 if "international" in name else 1, 0 if city == folded else 1)
            if best is None or score < best[0]:
                best = (score, code)
    if best:
        return best[1]
    raise ToolError(
        t(
            f"Aéroport introuvable : « {value} ». Donne un code IATA à 3 lettres (ex. CDG pour Paris).",
            f'Airport not found: "{value}". Give a 3-letter IATA code (e.g. CDG for Paris).',
        )
    )


def resolve_country(value: str) -> str:
    v = (value or "").strip()
    if len(v) == 2 and v.upper() in ds.countries_fr():
        return v.upper()
    folded = store.fold(v)
    for names in (ds.countries_fr(), ds.countries_en()):
        for code, name in names.items():
            if store.fold(name) == folded:
                return code
    if len(v) == 3 and ds.airport(v.upper()):
        return ds.airport(v.upper())["country"]
    raise ToolError(
        t(
            f"Pays introuvable : « {value} ». Donne un code ISO à 2 lettres (ex. MG pour Madagascar).",
            f'Country not found: "{value}". Give a 2-letter ISO code (e.g. MG for Madagascar).',
        )
    )


# --------------------------------------------------------------------------- outils


def home_airport(profile: Profile, preferred: str | None = None) -> str:
    if preferred and ds.airport(preferred):
        return preferred.upper()
    country = profile.residence or profile.passport
    return HOME_AIRPORTS.get(country) or next(
        (c for c, a in ds.airports().items() if a["country"] == country and c not in WITHOUT_AIRLINES and "nternational" in a["name"]),
        "IST",
    )


def check_route(
    profile: Profile,
    reg: SourceRegistry,
    destination: str | None = None,
    escales: list[str] | None = None,
    origine: str | None = None,
    home: str | None = None,
) -> dict:
    """Visas nécessaires pour chaque escale et pour la destination, selon le passeport."""
    stops = [resolve_airport(e) for e in (escales or [])]
    origin = resolve_airport(origine) if origine else home_airport(profile, home)
    if not destination and not stops:
        raise ToolError(t("Donne au moins une escale ou une destination.", "Give at least one layover or a destination."))
    # Sans destination finale, on vérifie l'escale seule : aller-retour depuis l'aéroport de départ, hors espace Schengen.
    only_transit = not destination
    dest = origin if only_transit else resolve_airport(destination)
    points = [origin, *stops, dest]
    segments = [Segment(origin=a, destination=b) for a, b in zip(points, points[1:], strict=False)]
    analysis = engine.analyze(profile, Itinerary(journeys=[Journey(segments=segments)]))

    transits = []
    for stop in analysis.journeys[0].transits:
        transits.append(
            {
                "airport": stop.airport,
                "label": stop.airport_label,
                "country": stop.country_label,
                "status": stop.status.value,
                "checks": [
                    {"title": c.title, "status": c.status_label, "detail": c.detail, "sources": reg.refs_for(c.sources)}
                    for c in stop.checks
                ],
            }
        )
    dest_check = analysis.destination
    result = {
        "passport": ds.country_name(profile.passport),
        "residence": ds.country_name(profile.residence) if profile.residence else None,
        "route": " → ".join(points),
        "note": t(
            "Destination finale non précisée : seule l'escale est vérifiée, pour un vol qui repart hors de l'espace Schengen.",
            "Final destination not given: only the layover is checked, for a flight that leaves the Schengen area again.",
        )
        if only_transit
        else None,
        "verdict": analysis.verdict,
        "status": analysis.status.value,
        "transits": transits,
        "destination": {
            "label": dest_check.where,
            "status": dest_check.status_label,
            "detail": dest_check.detail,
            "sources": reg.refs_for(dest_check.sources),
        }
        if dest_check and not only_transit
        else None,
        "rules_as_of": analysis.rules_as_of,
    }
    # Tampon affiché dans l'interface : l'escale la plus contraignante, sinon la destination.
    worst = max(analysis.journeys[0].transits, key=lambda stop: list(Status).index(stop.status), default=None)
    if only_transit and worst:
        result["verdict"] = (
            t(f"Escale : {worst.checks[0].title}", f"Layover: {worst.checks[0].title}") if worst.checks else result["verdict"]
        )
    if worst and list(Status).index(worst.status) >= list(Status).index(Status.check):
        stamp_status = worst.status
        head = {
            Status.check: t("VISA DE TRANSIT À VÉRIFIER", "TRANSIT VISA TO CHECK"),
            Status.likely: t("VISA DE TRANSIT PROBABLE", "TRANSIT VISA LIKELY"),
        }.get(worst.status, t("VISA DE TRANSIT EXIGÉ", "TRANSIT VISA REQUIRED"))
        sub = f"{ds.airport(worst.airport)['city'].upper()} {worst.airport} · {t('PASSEPORT', 'PASSPORT')} {profile.passport}"
    elif stops:
        stamp_status, head = Status.ok, t("PAS DE VISA DE TRANSIT", "NO TRANSIT VISA")
        sub = " · ".join(stops) + f" · {t('PASSEPORT', 'PASSPORT')} {profile.passport}"
    else:
        stamp_status = dest_check.status if dest_check else Status.ok
        head = (dest_check.status_label if dest_check else "OK").upper()
        sub = f"{ds.country_name(ds.airport_country(dest)).upper()} · {t('PASSEPORT', 'PASSPORT')} {profile.passport}"
    result["_widget"] = {"kind": "stamp", "data": {"text": head, "sub": sub, "tone": STAMP_TONE[stamp_status]}}
    return result


def entry_requirements(profile: Profile, reg: SourceRegistry, pays: str) -> dict:
    """Ce qu'il faut pour entrer dans un pays avec ce passeport."""
    country = resolve_country(pays)
    c = engine.entry_check(profile, country, ds.country_name(country), t("séjour", "stay"))
    out = {"country": ds.country_name(country), "status": c.status_label, "detail": c.detail, "sources": reg.refs_for(c.sources)}
    preset = ds.budget_presets()["destinations"].get(country)
    if preset and preset.get("visa"):
        out["visa_fees"] = [{"label": v["label"], "eur": v["amount"]} for v in preset["visa"]]
        out["sources"] += [r for r in reg.refs_for(["mg-evisa"]) if r not in out["sources"]] if country == "MG" else []
    return out


def search_documents(reg: SourceRegistry, question: str) -> dict:
    """Passages des documents officiels qui répondent à la question."""
    hits = store.search(question, k=4)
    if not hits:
        return {
            "passages": [],
            "note": t("Aucun document de la base ne traite de cette question.", "No document in the base covers this question."),
        }
    return {
        "passages": [
            {
                "source": reg.ref(p.source_id),
                "document": store.sources()[p.source_id].public()["title"],
                "section": p.heading,
                "text": p.text,
                "score": s,
            }
            for p, s in hits
        ]
    }


# Garde-fou sur le quota SerpApi (250 recherches gratuites par mois) : cache et plafond quotidien.
_flight_cache: dict[str, tuple[float, Any]] = {}
_daily: dict[str, int] = {}
FLIGHT_CACHE_SECONDS = 6 * 3600
FLIGHT_DAILY_LIMIT = 8


async def search_flights(
    profile: Profile, reg: SourceRegistry, currency: str, origine: str, destination: str, date_aller: str, date_retour: str | None = None
) -> dict:
    """Vols les moins chers, chacun vérifié par le moteur de règles de transit."""
    origin, dest = resolve_airport(origine), resolve_airport(destination)
    for d in filter(None, [date_aller, date_retour]):
        try:
            if date.fromisoformat(d) < date.today():
                raise ToolError(t(f"La date {d} est passée.", f"The date {d} is in the past."))
        except ValueError as e:
            raise ToolError(t(f"Date invalide : {d} (format AAAA-MM-JJ).", f"Invalid date: {d} (format YYYY-MM-DD).")) from e
    req = SearchRequest(
        profile=profile, origin=origin, destination=dest, departure_date=date_aller, return_date=date_retour, currency=currency
    )
    provider = get_provider()
    key = f"{provider.name}:{origin}-{dest}-{date_aller}-{date_retour}-{currency}"
    cached = _flight_cache.get(key)
    if cached and time.time() - cached[0] < FLIGHT_CACHE_SECONDS:
        result = cached[1]
    else:
        today = date.today().isoformat()
        if provider.live_prices and _daily.get(today, 0) >= FLIGHT_DAILY_LIMIT:
            raise ToolError(
                t(
                    "Limite quotidienne de recherches de vols atteinte (quota gratuit). Réessaie demain.",
                    "Daily limit of flight searches reached (free quota). Try again tomorrow.",
                )
            )
        try:
            result = await provider.search(req)
        except ProviderError as e:
            raise ToolError(str(e)) from e
        _daily[today] = _daily.get(today, 0) + 1
        _flight_cache[key] = (time.time(), result)

    offers = []
    for it in result.itineraries[:12]:
        analysis = engine.analyze(profile, it)
        j = analysis.journeys[0]
        via = [stop.airport for stop in j.transits]
        serious = (Status.check, Status.likely, Status.required, Status.blocked)
        problems, warnings = [], []
        for stop in j.transits:
            for c in stop.checks:
                if c.status in serious:
                    is_visa = "visa" in c.title.lower() or t("zone de transit", "transit area") in c.title.lower()
                    (problems if is_visa else warnings).append(f"{stop.airport_label}{t(' : ', ': ')}{c.title} ({c.status_label.lower()})")
        offers.append(
            {
                "price": it.price,
                "currency": it.currency,
                "via": via,
                "carriers": sorted({ds.airline_name(s.carrier) or s.carrier for s in it.journeys[0].segments if s.carrier}),
                "departure": j.segments[0].departure.isoformat() if j.segments[0].departure else j.segments[0].date,
                "arrival": j.segments[-1].arrival.isoformat() if j.segments[-1].arrival else None,
                "transit_ok": not problems,
                "transit_problems": problems,
                "warnings": warnings,
                "transit_sources": reg.refs_for(s for stop in j.transits for c in stop.checks for s in c.sources),
            }
        )
    ok = [o for o in offers if o["transit_ok"]]
    for o in offers:
        reg.flight_prices[o["price"]] = bool(date_retour)
    flights_ref = reg.ref("google-flights")
    observed = None
    if provider.name == "demo":
        from .travel.providers.demo import DATA

        seen = DATA["routes"][f"{origin}-{dest}"]
        observed = t(
            f"Exemple réel relevé sur Google Flights le {DATA['observed_on']} ({seen['search']}) : sans clé SerpApi, les dates demandées ne sont pas interrogées.",
            f"Real example noted on Google Flights on {DATA['observed_on']} ({seen['search_en']}): without a SerpApi key, the requested dates are not searched.",
        )
    out = {
        "route": f"{origin} → {dest}",
        "dates": {"aller": date_aller, "retour": date_retour},
        "live": provider.live_prices,
        "note": observed,
        "cheapest": offers[0] if offers else None,
        "cheapest_without_transit_visa": ok[0] if ok else None,
        "offers": offers[:5],
        "sources": [flights_ref],
    }
    best = ok[0] if ok else (offers[0] if offers else None)
    if best:
        out["_widget"] = {
            "kind": "flight",
            "data": {
                "origin": origin,
                "origin_city": ds.airport(origin)["city"],
                "destination": dest,
                "destination_city": ds.airport(dest)["city"],
                "via": [{"code": v, "city": ds.airport(v)["city"]} for v in best["via"]],
                "carriers": best["carriers"],
                "price": best["price"],
                "currency": best["currency"],
                "dates": out["dates"],
                "transit_ok": best["transit_ok"],
                "transit_problems": best["transit_problems"],
                "warnings": best["warnings"],
                "live": provider.live_prices,
                "note": observed,
                "source": flights_ref,
            },
        }
    return out


async def estimate_budget(
    profile: Profile,
    reg: SourceRegistry,
    currency: str,
    pays: str,
    nuits: int,
    prix_vol: float = 0,
    devise_vol: str = "EUR",
    style: str = "petit_budget",
    budget_quotidien_eur: float | None = None,
    question: str = "",
) -> dict:
    """Budget total (vol, visa, vie sur place, marge) dans la monnaie de l'utilisateur."""
    country = resolve_country(pays)
    if style not in ("petit_budget", "confort"):
        style = "petit_budget"
    # Un budget quotidien ne compte que si l'utilisateur l'a donné : sinon, le repère sourcé du pays.
    if budget_quotidien_eur and ds.budget_presets()["destinations"].get(country) and f"{budget_quotidien_eur:g}" not in question:
        budget_quotidien_eur = None
    rates = await eur_rates()
    try:
        b = compute_budget(
            BudgetRequest(
                destination=country,
                nights=nuits,
                flight_price=prix_vol,
                flight_currency=devise_vol.upper(),
                style=style,
                daily_budget=budget_quotidien_eur,
                target_currency=currency,
            ),
            rates,
        )
    except ValueError as e:
        name = ds.country_name(country)
        raise ToolError(
            f"{e} " + t(f"Pour {name}, je n'ai pas de repère de budget sourcé.", f"I have no sourced budget reference for {name}.")
        ) from e
    if reg.flight_prices.get(prix_vol) is False:
        b["lines"][0]["label"] = t("Vol aller simple", "One-way flight")
    b.pop("notes", None)  # remarques sans source précise : le modèle ne doit pas les citer
    refs = reg.refs_for(b["sources"]) + [reg.ref("taux-bce")]
    b["sources"] = refs
    b["_widget"] = {
        "kind": "budget",
        "data": {k: b[k] for k in ("currency", "lines", "total_eur", "total_target", "rates_date", "rates_live")} | {"sources": refs},
    }
    return b


async def convert_currency(reg: SourceRegistry, montant: float, de: str, vers: str) -> dict:
    rates = await eur_rates()
    try:
        value = convert(montant, de.upper(), vers.upper(), rates)
    except KeyError as e:
        raise ToolError(t(f"Devise inconnue : {e}", f"Unknown currency: {e}")) from e
    return {
        "amount": montant,
        "from": de.upper(),
        "to": vers.upper(),
        "result": round(value, 2),
        "rates_date": rates["date"],
        "live": rates["live"],
        "sources": [reg.ref("taux-bce")],
    }


def make_checklist(etapes: list[str]) -> dict:
    items = [re.sub(r"\s*\[\s*S?\d+(?:\s*[,;]\s*S?\d+)*\s*\]", "", e).strip() for e in etapes if e and e.strip()][:8]
    return {"items": items, "_widget": {"kind": "checklist", "data": {"items": items}}}


# --------------------------------------------------------------------------- déclarations pour le modèle

DECLARATIONS: list[dict] = [
    {
        "name": "verifier_trajet",
        "description": "Vérifie, pour le passeport et le titre de séjour de l'utilisateur, s'il faut un visa de transit à chaque escale et ce qu'il faut pour entrer dans le pays de destination. À utiliser pour toute question de visa de transit ou d'escale.",
        "parameters": {
            "type": "object",
            "properties": {
                "destination": {
                    "type": "string",
                    "description": "Destination finale : code IATA (TNR) ou ville. Laisse vide si l'utilisateur ne la donne pas ; ne mets jamais l'escale comme destination.",
                },
                "escales": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Aéroports d'escale dans l'ordre (codes IATA ou villes). Vide pour un vol direct.",
                },
                "origine": {"type": "string", "description": "Aéroport de départ. Par défaut : le pays de résidence de l'utilisateur."},
            },
        },
    },
    {
        "name": "exigences_entree",
        "description": "Ce qu'il faut pour entrer dans un pays (sans visa, e-visa, visa à l'arrivée, visa requis) avec le passeport de l'utilisateur, et les frais de visa connus.",
        "parameters": {
            "type": "object",
            "properties": {"pays": {"type": "string", "description": "Pays : code ISO à 2 lettres (MG) ou nom en français ou en anglais."}},
            "required": ["pays"],
        },
    },
    {
        "name": "chercher_documents",
        "description": "Cherche dans les documents officiels (Code des visas, France-Visas, Pays-Bas, Allemagne, Espagne, e-visa de Madagascar, Ethiopian Airlines…) les passages qui répondent à une question. Toujours l'utiliser avant d'affirmer une règle.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]},
    },
    {
        "name": "chercher_vols",
        "description": "Cherche les vols les moins chers sur Google Flights et indique pour chacun si une escale exige un visa de transit pour l'utilisateur.",
        "parameters": {
            "type": "object",
            "properties": {
                "origine": {"type": "string", "description": "Aéroport de départ (code IATA ou ville)."},
                "destination": {"type": "string", "description": "Aéroport d'arrivée (code IATA ou ville)."},
                "date_aller": {"type": "string", "description": "AAAA-MM-JJ"},
                "date_retour": {"type": "string", "description": "AAAA-MM-JJ, vide pour un aller simple."},
            },
            "required": ["origine", "destination", "date_aller"],
        },
    },
    {
        "name": "estimer_budget",
        "description": "Calcule le budget total d'un voyage (vol, visa, vie sur place, marge de 10 %) dans la monnaie de l'utilisateur, au taux du jour.",
        "parameters": {
            "type": "object",
            "properties": {
                "pays": {"type": "string", "description": "Pays de destination (ISO à 2 lettres ou nom)."},
                "nuits": {"type": "integer", "description": "Nombre de jours sur place."},
                "prix_vol": {"type": "number", "description": "Prix du vol aller-retour, 0 si inconnu."},
                "devise_vol": {"type": "string", "description": "Devise du prix du vol (TRY, EUR…)."},
                "style": {"type": "string", "enum": ["petit_budget", "confort"]},
                "budget_quotidien_eur": {
                    "type": "number",
                    "description": "Budget par jour sur place en euros, seulement si l'utilisateur le donne.",
                },
            },
            "required": ["pays", "nuits"],
        },
    },
    {
        "name": "convertir_devise",
        "description": "Convertit un montant d'une devise à une autre au taux de référence de la BCE.",
        "parameters": {
            "type": "object",
            "properties": {"montant": {"type": "number"}, "de": {"type": "string"}, "vers": {"type": "string"}},
            "required": ["montant", "de", "vers"],
        },
    },
    {
        "name": "liste_avant_depart",
        "description": "Affiche une liste de tâches à cocher avant le départ (3 à 6 étapes concrètes tirées de la réponse).",
        "parameters": {"type": "object", "properties": {"etapes": {"type": "array", "items": {"type": "string"}}}, "required": ["etapes"]},
    },
]


# Libellés affichés dans « Ce que j'ai vérifié ».


def _country(value: str) -> str:
    """Le pays donné par le modèle (code, nom français ou anglais), écrit dans la langue du lecteur."""
    try:
        return ds.country_name(resolve_country(value))
    except ToolError:
        return value


def step_label(name: str, args: dict, profile: Profile) -> str:
    if name == "verifier_trajet":
        via = ", ".join(args.get("escales") or []) or t("vol direct", "direct flight")
        dest = args.get("destination")
        return t(
            f"Règles de transit (passeport {ds.country_name(profile.passport)}) : {via}",
            f"Transit rules (passport: {ds.country_name(profile.passport)}): {via}",
        ) + (f" → {dest}" if dest else "")
    if name == "exigences_entree":
        return t("Conditions d'entrée : ", "Entry conditions: ") + _country(args.get("pays") or "")
    if name == "chercher_documents":
        return t(f"Textes officiels : « {args.get('question', '')[:70]} »", f'Official texts: "{args.get("question", "")[:70]}"')
    if name == "chercher_vols":
        route = f"{args.get('origine')} → {args.get('destination')}"
        return t(f"Vols {route}, départ le {args.get('date_aller')}", f"Flights {route}, leaving {args.get('date_aller')}")
    if name == "estimer_budget":
        place = _country(args.get("pays") or "")
        return t(f"Budget : {args.get('nuits')} jours, {place}", f"Budget: {args.get('nuits')} days, {place}")
    if name == "convertir_devise":
        return t("Taux de change", "Exchange rate") + f" {args.get('de')} → {args.get('vers')}"
    if name == "liste_avant_depart":
        return t("Liste avant le départ", "List before you leave")
    return name


async def run_tool(name: str, args: dict, profile: Profile, currency: str, reg: SourceRegistry, question: str = "") -> dict:
    args = {k: v for k, v in (args or {}).items() if v not in (None, "")}
    if name == "verifier_trajet":
        return check_route(profile, reg, **args)
    if name == "exigences_entree":
        return entry_requirements(profile, reg, **args)
    if name == "chercher_documents":
        return search_documents(reg, **args)
    if name == "chercher_vols":
        return await search_flights(profile, reg, currency, **args)
    if name == "estimer_budget":
        return await estimate_budget(profile, reg, currency, **args, question=question)
    if name == "convertir_devise":
        return await convert_currency(reg, **args)
    if name == "liste_avant_depart":
        return make_checklist(**args)
    raise ToolError(t(f"Outil inconnu : {name}", f"Unknown tool: {name}"))
