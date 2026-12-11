"""Moteur de règles : décide, pour un passeport donné, ce que chaque escale et la destination exigent.

Principe : chaque point de passage produit des « checks » avec un statut gradué
(ok < info < action < check < likely < required < blocked). Le statut le plus grave
devient le verdict de l'escale, du trajet puis de l'itinéraire complet.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import datastore as ds
from .models import (
    STATUS_LABEL,
    Analysis,
    Check,
    Itinerary,
    Journey,
    JourneyView,
    Profile,
    Segment,
    SegmentView,
    Status,
    TransitView,
    worst,
)

PASSPORT_INDEX_SOURCE = "https://github.com/ilyankou/passport-index-dataset"

ENTRY_STATUS = {
    "citizen": Status.ok,
    "visa_free": Status.ok,
    "visa_on_arrival": Status.info,
    "e_visa": Status.action,
    "eta": Status.action,
    "visa_required": Status.required,
    "no_admission": Status.blocked,
    "unknown": Status.check,
}

# Documents qui permettent d'entrer dans le pays sans autre visa.
ENTRY_DOCS = {
    "SCHENGEN": {"schengen_visa", "schengen_residence"},
    "US": {"us_visa", "us_residence"},
    "CA": {"ca_visa", "ca_residence"},
    "GB": {"uk_visa", "uk_residence"},
    "JP": {"jp_visa", "jp_residence"},
    "AU": {"au_visa"},
    "NZ": {"nz_visa"},
}


def _check(status: Status, title: str, detail: str, where: str | None = None, sources=None) -> Check:
    return Check(
        status=status,
        status_label=STATUS_LABEL[status],
        title=title,
        detail=detail,
        where=where,
        sources=list(sources or []),
    )


def _rules() -> dict:
    return ds.transit_rules()


def _schengen() -> set[str]:
    return set(_rules()["schengen"]["members"])


def _fr_overseas() -> set[str]:
    return set(_rules()["fr_overseas"]["territories"])


def _airport_label(iata: str) -> str:
    ap = ds.airport(iata)
    if not ap:
        return iata
    city = ap.get("city") or ap.get("name")
    return f"{city} ({iata})"


def _tz(iata: str):
    ap = ds.airport(iata)
    try:
        return ZoneInfo(ap["tz"]) if ap and ap.get("tz") else None
    except ZoneInfoNotFoundError:
        return None


def _minutes_between(a: datetime | None, a_airport: str, b: datetime | None, b_airport: str) -> int | None:
    """Durée réelle entre deux heures locales de deux aéroports (fuseaux pris en compte)."""
    if a is None or b is None:
        return None
    tza, tzb = _tz(a_airport), _tz(b_airport)
    if tza and tzb:
        a, b = a.replace(tzinfo=tza), b.replace(tzinfo=tzb)
    return int((b - a).total_seconds() // 60)


def _fmt_duration(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h} h {m:02d}" if m else f"{h} h"


# --------------------------------------------------------------------------- entrée dans un pays


def entry_check(profile: Profile, country: str, where: str, purpose: str) -> Check:
    """Que faut-il pour entrer (passer l'immigration) dans `country` ?"""
    name = ds.country_name(country)
    if profile.residence and country == profile.residence:
        return _check(Status.ok, f"Entrée — {name}", "C'est ton pays de résidence : ton titre de séjour suffit.", where)
    docs = set(profile.documents)
    zone = "SCHENGEN" if country in _schengen() else country
    if docs & ENTRY_DOCS.get(zone, set()):
        return _check(Status.ok, f"Entrée — {name}", "Couvert par un visa ou un titre de séjour que tu as déclaré.", where)

    req = ds.entry_requirement(profile.passport, country)
    status = ENTRY_STATUS[req.kind]
    detail = f"{req.label} pour un passeport {ds.country_name(profile.passport)} ({purpose})."
    if zone == "SCHENGEN" and req.kind == "visa_required":
        detail += " Un visa Schengen de court séjour (type C) est nécessaire."
    if country in _fr_overseas():
        detail += " Outre-mer français : un visa valable pour ce territoire est nécessaire, le visa Schengen ne suffit pas toujours."
    return _check(status, f"Entrée — {name}", detail, where, [PASSPORT_INDEX_SOURCE])


# --------------------------------------------------------------------------- transit côté piste


def _schengen_airside(profile: Profile, state: str, iata: str, prev_country: str | None, where: str) -> list[Check]:
    rules = _rules()["schengen"]
    name = ds.country_name(state)
    passport = profile.passport
    docs = set(profile.documents)

    req = ds.entry_requirement(passport, state)
    if req.kind in ("citizen", "visa_free"):
        return [_check(Status.ok, f"Transit — {name}", "Ta nationalité n'a pas besoin de visa Schengen : pas de visa de transit.", where)]

    # Aéroports allemands sans zone de transit internationale.
    special = rules["airside_transit_airports"].get(state)
    if special and iata not in special["airports"]:
        return [
            _check(
                Status.required,
                f"Pas de zone de transit — {iata}",
                "Cet aéroport n'a pas de zone de transit internationale : il faut entrer dans l'espace Schengen, donc un visa Schengen (type C).",
                where,
                [special["source"]],
            )
        ]
    checks: list[Check] = []
    if special and iata in special.get("notes", {}):
        checks.append(_check(Status.info, f"Horaires de transit — {iata}", special["notes"][iata], where, [special["source"]]))

    national = rules["national_atv"].get(state)
    exempting = set(rules["exempting_documents"]) | set((national or {}).get("extra_exempting_documents", []))
    if docs & exempting:
        checks.append(
            _check(
                Status.ok,
                f"Transit — {name}",
                "Dispensé de visa de transit grâce à un visa ou titre de séjour déclaré. " + rules["exempting_note"],
                where,
            )
        )
        return checks

    common = rules["common_atv"]
    if passport in common["list"]:
        checks.append(
            _check(
                Status.required,
                f"Visa de transit (VTA) requis — {name}",
                f"{ds.country_name(passport)} figure sur la {common['label']} : un VTA (visa Schengen de type A) est obligatoire, même sans sortir de l'aéroport.",
                where,
                [common["source"]],
            )
        )
        return checks

    if national:
        conditional = national.get("conditional_origin", {}).get(passport)
        applies = passport in national["list"] and (conditional is None or (prev_country in conditional))
        note = national.get("notes", {}).get(passport)
        if applies:
            uncertain = passport in national.get("uncertain", [])
            official = national["confidence"] == "official" and not uncertain
            if uncertain:
                note = " ".join(x for x in (note, national.get("uncertain_note")) if x)
            checks.append(
                _check(
                    Status.required if official else Status.likely,
                    f"Visa de transit (VTA) {'requis' if official else 'probablement requis'} — {name}",
                    f"{name} impose un VTA aux détenteurs d'un passeport {ds.country_name(passport)}, même en restant dans la zone internationale."
                    + (f" {note}" if note else "")
                    + ("" if official or uncertain else " (Source secondaire : à confirmer auprès de l'ambassade.)"),
                    where,
                    [national["source"]],
                )
            )
            return checks
        if national["complete"]:
            checks.append(
                _check(
                    Status.ok,
                    f"Transit — {name}",
                    f"Pas de VTA exigé par {name} pour ta nationalité, à condition de rester dans la zone internationale (billet unique, bagages enregistrés jusqu'à la destination).",
                    where,
                    [national["source"], common["source"]],
                )
            )
            return checks

    checks.append(
        _check(
            Status.check,
            f"Visa de transit à vérifier — {name}",
            f"Tu as besoin d'un visa pour entrer dans l'espace Schengen, et {name} peut imposer un visa de transit aéroportuaire à ta nationalité "
            "(liste nationale). Notre base ne couvre pas toute la liste de ce pays : vérifie auprès de l'ambassade ou de la compagnie avant d'acheter.",
            where,
            [national["source"]] if national else [common["source"]],
        )
    )
    return checks


def _airside_check(profile: Profile, country: str, iata: str, prev_country: str | None, where: str) -> list[Check]:
    rules = _rules()
    name = ds.country_name(country)

    if country in _schengen():
        return _schengen_airside(profile, country, iata, prev_country, where)

    if country in _fr_overseas():
        overseas = rules["fr_overseas"]
        checks = _schengen_airside(profile, "FR", iata, prev_country, where)
        for c in checks:
            c.title = c.title.replace(ds.country_name("FR"), name)
        checks.append(_check(Status.info, f"Escale — {name}", overseas["note"], where, [overseas["source"]]))
        return checks

    if country == rules["uk"]["country"]:
        uk = rules["uk"]
        req = ds.entry_requirement(profile.passport, "GB")
        if req.kind != "visa_required":
            return [
                _check(Status.ok, "Transit — Royaume-Uni", "Pas de visa de transit côté piste pour ta nationalité.", where, [uk["source"]])
            ]
        if set(profile.documents) & set(uk["exempting_documents"]):
            return [
                _check(
                    Status.ok,
                    "Transit — Royaume-Uni",
                    "Dispensé de visa de transit grâce à un document déclaré. " + uk["note"],
                    where,
                    [uk["source"]],
                )
            ]
        return [_check(Status.likely, "Visa de transit (DATV) probablement requis — Royaume-Uni", uk["note"], where, [uk["source"]])]

    if country in rules["no_airside_transit"]:
        c = entry_check(profile, country, where, "transit")
        c.title = f"Transit — {name} (passage par l'immigration)"
        c.detail = rules["no_airside_transit"][country] + " " + c.detail
        return [c]

    if country in rules["check_transit"]:
        return [_check(Status.check, f"Transit — {name}", rules["check_transit"][country], where)]

    return [
        _check(
            Status.ok,
            f"Transit — {name}",
            "Transit côté piste généralement possible sans visa (billet unique, même aéroport, bagages enregistrés jusqu'au bout, moins de 24 h). Confirme avec la compagnie si l'escale est longue.",
            where,
        )
    ]


# --------------------------------------------------------------------------- analyse d'une escale


def analyze_transit(profile: Profile, journey: Journey, i: int) -> TransitView:
    arriving: Segment = journey.segments[i]
    leaving: Segment = journey.segments[i + 1]
    iata = arriving.destination
    country = ds.airport_country(iata)
    where = _airport_label(iata)
    lay = _rules()["layover"]
    checks: list[Check] = []

    change_airport = arriving.destination != leaving.origin
    layover = _minutes_between(arriving.arrival, arriving.destination, leaving.departure, leaving.origin)
    prev_country = ds.airport_country(arriving.origin)
    next_country = ds.airport_country(leaving.destination)

    if country is None:
        checks.append(_check(Status.check, f"Aéroport {iata} inconnu", "Impossible de déterminer le pays de cette escale.", where))
        return TransitView(
            airport=iata,
            airport_label=where,
            country=None,
            country_label="pays inconnu",
            layover_minutes=layover,
            change_airport=change_airport,
            status=Status.check,
            checks=checks,
        )

    name = ds.country_name(country)
    reasons_landside = []
    if change_airport:
        reasons_landside.append(f"changement d'aéroport ({arriving.destination} → {leaving.origin})")
    if not journey.single_ticket:
        reasons_landside.append("billets séparés : il faut récupérer les bagages et se réenregistrer")
    if layover is not None and layover > lay["max_airside_hours"] * 60:
        reasons_landside.append("escale de plus de 24 h")

    schengen = _schengen()
    if country in (profile.passport, profile.residence):
        checks.append(_check(Status.ok, f"Escale — {name}", "Pays dont tu es citoyen ou résident : aucun visa nécessaire.", where))
    elif country in schengen and prev_country in schengen:
        checks.append(
            _check(
                Status.info,
                f"Escale — {name}",
                "Tu es déjà dans l'espace Schengen à ce stade (contrôle fait à l'escale précédente).",
                where,
            )
        )
    elif country in schengen and next_country in schengen:
        c = entry_check(profile, country, where, "entrée dans l'espace Schengen pour un vol intra-Schengen")
        c.title = f"Entrée dans l'espace Schengen — {name}"
        c.detail = "Le vol suivant reste dans l'espace Schengen : tu passes l'immigration ici. " + c.detail
        checks.append(c)
    elif reasons_landside:
        c = entry_check(profile, country, where, "sortie de la zone de transit")
        c.detail = "Tu dois sortir de la zone internationale (" + "; ".join(reasons_landside) + "). " + c.detail
        checks.append(c)
    else:
        checks.extend(_airside_check(profile, country, iata, prev_country, where))

    if layover is None:
        if (arriving.arrival is None) != (leaving.departure is None):
            checks.append(_check(Status.info, "Durée d'escale inconnue", "Un des horaires manque : vérifie la durée de l'escale.", where))
    elif layover < 0:
        checks.append(_check(Status.check, "Horaires incohérents", "Le vol suivant part avant l'arrivée du précédent.", where))
    else:
        if layover < 60:
            checks.append(
                _check(
                    Status.check,
                    f"Correspondance courte ({_fmt_duration(layover)})",
                    "Moins d'une heure pour changer d'avion : risque de rater le vol suivant.",
                    where,
                )
            )
        elif layover >= lay["very_long_hours"] * 60:
            leave = entry_check(profile, country, where, "si tu veux sortir de l'aéroport")
            checks.append(
                _check(
                    Status.check,
                    f"Escale très longue ({_fmt_duration(layover)})",
                    "Demande à la compagnie si un hôtel de transit est inclus. Pour sortir de l'aéroport : " + leave.detail,
                    where,
                    leave.sources,
                )
            )
        elif layover >= lay["long_hours"] * 60:
            checks.append(
                _check(
                    Status.info,
                    f"Escale longue ({_fmt_duration(layover)})",
                    "Prévois de quoi patienter ; reste en zone internationale si tu n'as pas de visa.",
                    where,
                )
            )
        if arriving.arrival and leaving.departure and arriving.arrival.date() != leaving.departure.date() and layover >= 240:
            checks.append(
                _check(
                    Status.info,
                    "Escale de nuit",
                    "Certains terminaux ferment la nuit : vérifie que tu peux rester en zone de transit.",
                    where,
                )
            )

    return TransitView(
        airport=iata,
        airport_label=where,
        country=country,
        country_label=name,
        layover_minutes=layover,
        change_airport=change_airport,
        status=worst(c.status for c in checks),
        checks=checks,
    )


# --------------------------------------------------------------------------- analyse complète


def _segment_view(s: Segment) -> SegmentView:
    return SegmentView(
        origin=s.origin,
        origin_label=_airport_label(s.origin),
        destination=s.destination,
        destination_label=_airport_label(s.destination),
        departure=s.departure,
        arrival=s.arrival,
        date=s.date or (s.departure.date().isoformat() if s.departure else None),
        carrier=s.carrier,
        carrier_name=ds.airline_name(s.carrier),
        flight_number=s.flight_number,
        duration_minutes=_minutes_between(s.departure, s.origin, s.arrival, s.destination),
    )


VERDICTS = {
    Status.ok: "Aucun problème de visa détecté sur cet itinéraire.",
    Status.info: "Aucun problème de visa détecté. Quelques points à noter.",
    Status.action: "Faisable, avec des démarches à faire avant le départ.",
    Status.check: "À vérifier avant d'acheter : au moins un point n'est pas certain.",
    Status.likely: "Risqué : un visa de transit est probablement exigé.",
    Status.required: "Un visa est nécessaire sur cet itinéraire (escale ou destination).",
    Status.blocked: "Itinéraire impossible avec ce passeport.",
}


def analyze(profile: Profile, itinerary: Itinerary) -> Analysis:
    for code in filter(None, [profile.passport, profile.residence]):
        if code not in ds.passports() and code not in ds.countries_fr():
            raise ValueError(f"Pays inconnu : {code}")
    for j in itinerary.journeys:
        for s in j.segments:
            for code in (s.origin, s.destination):
                if ds.airport(code) is None:
                    raise ValueError(f"Code aéroport inconnu : {code}")

    journey_views: list[JourneyView] = []
    all_checks: list[Check] = []
    n = len(itinerary.journeys)
    for idx, journey in enumerate(itinerary.journeys):
        label = "Aller" if idx == 0 else "Retour" if idx == n - 1 and n == 2 else f"Trajet {idx + 1}"
        transits = [analyze_transit(profile, journey, i) for i in range(len(journey.segments) - 1)]
        for t in transits:
            all_checks.extend(t.checks)
        journey_views.append(
            JourneyView(
                label=label,
                segments=[_segment_view(s) for s in journey.segments],
                transits=transits,
                status=worst(t.status for t in transits),
            )
        )

    # Destination finale du premier trajet.
    dest_iata = itinerary.journeys[0].segments[-1].destination
    dest_country = ds.airport_country(dest_iata)
    destination = entry_check(profile, dest_country, _airport_label(dest_iata), "séjour à destination") if dest_country else None
    if destination:
        all_checks.append(destination)

    # Retour : arrivée finale hors du pays de nationalité / résidence.
    if n > 1:
        back_iata = itinerary.journeys[-1].segments[-1].destination
        back_country = ds.airport_country(back_iata)
        if back_country and back_country not in (profile.passport, profile.residence, dest_country):
            c = entry_check(profile, back_country, _airport_label(back_iata), "retour")
            all_checks.append(c)

    overall = worst([c.status for c in all_checks])
    rules = ds.transit_rules()
    return Analysis(
        status=overall,
        status_label=STATUS_LABEL[overall],
        verdict=VERDICTS[overall],
        journeys=journey_views,
        destination=destination,
        destination_country=dest_country,
        checks=sorted(all_checks, key=lambda c: -list(Status).index(c.status)),
        price=itinerary.price,
        currency=itinerary.currency,
        source=itinerary.source,
        note=itinerary.note,
        rules_as_of=rules["as_of"],
        disclaimer=rules["disclaimer"],
    )
