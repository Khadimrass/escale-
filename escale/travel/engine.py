"""Moteur de règles : décide, pour un passeport donné, ce que chaque escale et la destination exigent.

Principe : chaque point de passage produit des « checks » avec un statut gradué
(ok < info < action < check < likely < required < blocked). Le statut le plus grave
devient le verdict de l'escale, du trajet puis de l'itinéraire complet.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..langue import t
from . import datastore as ds
from .models import (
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
    status_label,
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

# Ce que prouve le fait d'habiter dans un pays : un titre de séjour ou, à défaut, un visa de long séjour de ce pays.
RESIDENCE_DOCS = {
    "US": {"us_residence"},
    "CA": {"ca_residence"},
    "GB": {"uk_residence"},
    "JP": {"jp_residence"},
    "AU": {"au_visa"},
    "NZ": {"nz_visa"},
}


def _check(status: Status, title: str, detail: str, where: str | None = None, sources=None) -> Check:
    return Check(
        status=status,
        status_label=status_label(status),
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


def held_documents(profile: Profile) -> set[str]:
    """Les documents déclarés, plus le titre de séjour que suppose le pays de résidence.

    Habiter en France, c'est avoir un titre Schengen : il dispense de visa de transit aux Pays-Bas et permet d'aller en Allemagne.
    """
    docs = set(profile.documents)
    home = profile.residence
    if home and home != profile.passport:
        if home in _schengen():
            docs |= {"schengen_residence", "eu_residence"}
        elif home in _rules()["eu_outside_schengen"]:
            docs.add("eu_residence")
        else:
            docs |= RESIDENCE_DOCS.get(home, set())
    return docs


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
        return _check(
            Status.ok,
            t(f"Entrée — {name}", f"Entry: {name}"),
            t(
                "C'est ton pays de résidence : ton titre de séjour suffit.",
                "This is your country of residence: your residence permit is enough.",
            ),
            where,
        )
    docs = held_documents(profile)
    zone = "SCHENGEN" if country in _schengen() else country
    if docs & ENTRY_DOCS.get(zone, set()):
        return _check(
            Status.ok,
            t(f"Entrée — {name}", f"Entry: {name}"),
            t("Couvert par un visa ou un titre de séjour que tu as déclaré.", "Covered by a visa or residence permit you have declared."),
            where,
        )

    req = ds.entry_requirement(profile.passport, country)
    status = ENTRY_STATUS[req.kind]
    detail = t(
        f"{req.label} pour un passeport {ds.country_name(profile.passport)} ({purpose}).",
        f"{req.label} for a passport from {ds.country_name(profile.passport)} ({purpose}).",
    )
    if zone == "SCHENGEN" and req.kind == "visa_required":
        detail += t(" Un visa Schengen de court séjour (type C) est nécessaire.", " A short-stay Schengen visa (type C) is needed.")
    if country in _fr_overseas():
        detail += t(
            " Outre-mer français : un visa valable pour ce territoire est nécessaire, le visa Schengen ne suffit pas toujours.",
            " French overseas territory: a visa valid for this territory is needed, a Schengen visa is not always enough.",
        )
    return _check(status, t(f"Entrée — {name}", f"Entry: {name}"), detail, where, [PASSPORT_INDEX_SOURCE])


# --------------------------------------------------------------------------- transit côté piste


def _schengen_airside(profile: Profile, state: str, iata: str, prev_country: str | None, where: str) -> list[Check]:
    rules = _rules()["schengen"]
    name = ds.country_name(state)
    passport = profile.passport
    docs = held_documents(profile)

    req = ds.entry_requirement(passport, state)
    if req.kind in ("citizen", "visa_free"):
        return [
            _check(
                Status.ok,
                t(f"Transit — {name}", f"Transit: {name}"),
                t(
                    "Ta nationalité n'a pas besoin de visa Schengen : pas de visa de transit.",
                    "Your nationality does not need a Schengen visa: no transit visa.",
                ),
                where,
            )
        ]

    # Aéroports allemands sans zone de transit internationale.
    special = rules["airside_transit_airports"].get(state)
    if special and iata not in special["airports"]:
        return [
            _check(
                Status.required,
                t(f"Pas de zone de transit — {iata}", f"No transit area: {iata}"),
                t(
                    "Cet aéroport n'a pas de zone de transit internationale : il faut entrer dans l'espace Schengen, donc un visa Schengen (type C).",
                    "This airport has no international transit area: you have to enter the Schengen area, so you need a Schengen visa (type C).",
                ),
                where,
                [special["source"]],
            )
        ]
    checks: list[Check] = []
    if special and iata in special.get("notes", {}):
        checks.append(
            _check(
                Status.info,
                t(f"Horaires de transit — {iata}", f"Transit hours: {iata}"),
                special["notes"][iata],
                where,
                [special["source"]],
            )
        )

    national = rules["national_atv"].get(state)
    exempting = set(rules["exempting_documents"]) | set((national or {}).get("extra_exempting_documents", []))
    if docs & exempting:
        checks.append(
            _check(
                Status.ok,
                t(f"Transit — {name}", f"Transit: {name}"),
                t(
                    "Dispensé de visa de transit grâce à un visa ou titre de séjour déclaré. ",
                    "Exempt from the transit visa thanks to a visa or residence permit you declared. ",
                )
                + rules["exempting_note"],
                where,
            )
        )
        return checks

    common = rules["common_atv"]
    if passport in common["list"]:
        checks.append(
            _check(
                Status.required,
                t(f"Visa de transit (VTA) requis — {name}", f"Transit visa (ATV) required: {name}"),
                t(
                    f"{ds.country_name(passport)} figure sur la {common['label']} : un VTA (visa Schengen de type A) est obligatoire, même sans sortir de l'aéroport.",
                    f"{ds.country_name(passport)} is on the {common['label']}: an ATV (type A Schengen visa) is mandatory, even without leaving the airport.",
                ),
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
                    t(
                        f"Visa de transit (VTA) {'requis' if official else 'probablement requis'} — {name}",
                        f"Transit visa (ATV) {'required' if official else 'probably required'}: {name}",
                    ),
                    t(
                        f"{name} impose un VTA aux détenteurs d'un passeport {ds.country_name(passport)}, même en restant dans la zone internationale.",
                        f"{name} requires an ATV from holders of a passport from {ds.country_name(passport)}, even if they stay in the international area.",
                    )
                    + (f" {note}" if note else "")
                    + (
                        ""
                        if official or uncertain
                        else t(
                            " (Source secondaire : à confirmer auprès de l'ambassade.)", " (Secondary source: confirm with the embassy.)"
                        )
                    ),
                    where,
                    [national["source"], national["uncertain_source"]] if uncertain else [national["source"]],
                )
            )
            return checks
        if national["complete"]:
            checks.append(
                _check(
                    Status.ok,
                    t(f"Transit — {name}", f"Transit: {name}"),
                    t(
                        f"Pas de VTA exigé par {name} pour ta nationalité, à condition de rester dans la zone internationale (billet unique, bagages enregistrés jusqu'à la destination).",
                        f"{name} does not require an ATV for your nationality, as long as you stay in the international area (single ticket, bags checked through to the destination).",
                    ),
                    where,
                    [national["source"], common["source"]],
                )
            )
            return checks

    checks.append(
        _check(
            Status.check,
            t(f"Visa de transit à vérifier — {name}", f"Transit visa to check: {name}"),
            t(
                f"Tu as besoin d'un visa pour entrer dans l'espace Schengen, et {name} peut imposer un visa de transit aéroportuaire à ta nationalité "
                "(liste nationale). Notre base ne couvre pas toute la liste de ce pays : vérifie auprès de l'ambassade ou de la compagnie avant d'acheter.",
                f"You need a visa to enter the Schengen area, and {name} may require an airport transit visa for your nationality "
                "(national list). Our data does not cover this country's full list: check with the embassy or the airline before you buy.",
            ),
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
        checks.append(_check(Status.info, t(f"Escale — {name}", f"Layover: {name}"), overseas["note"], where, [overseas["source"]]))
        return checks

    if country == rules["uk"]["country"]:
        uk = rules["uk"]
        req = ds.entry_requirement(profile.passport, "GB")
        if req.kind != "visa_required":
            return [
                _check(
                    Status.ok,
                    t("Transit — Royaume-Uni", "Transit: United Kingdom"),
                    t("Pas de visa de transit côté piste pour ta nationalité.", "No airside transit visa for your nationality."),
                    where,
                    [uk["source"]],
                )
            ]
        if held_documents(profile) & set(uk["exempting_documents"]):
            return [
                _check(
                    Status.ok,
                    t("Transit — Royaume-Uni", "Transit: United Kingdom"),
                    t(
                        "Dispensé de visa de transit grâce à un document déclaré. ",
                        "Exempt from the transit visa thanks to a document you declared. ",
                    )
                    + uk["note"],
                    where,
                    [uk["source"]],
                )
            ]
        return [
            _check(
                Status.likely,
                t("Visa de transit (DATV) probablement requis — Royaume-Uni", "Transit visa (DATV) probably required: United Kingdom"),
                uk["note"],
                where,
                [uk["source"]],
            )
        ]

    if country in rules["no_airside_transit"]:
        c = entry_check(profile, country, where, "transit")
        c.title = t(f"Transit — {name} (passage par l'immigration)", f"Transit: {name} (through immigration)")
        c.detail = rules["no_airside_transit"][country] + " " + c.detail
        return [c]

    listed = rules["listed_transit"].get(country)
    if listed and profile.passport in listed["list"]:
        return [
            _check(
                Status.likely,
                t(f"Visa de transit probablement requis — {name}", f"Transit visa probably required: {name}"),
                listed["note"],
                where,
                [listed["source"]],
            )
        ]

    if country in rules["check_transit"] and ds.entry_requirement(profile.passport, country).kind not in ("citizen", "visa_free"):
        rule = rules["check_transit"][country]
        return [
            _check(
                Status.check,
                t(f"Transit — {name}", f"Transit: {name}"),
                rule["note"],
                where,
                [rule["source"]] if rule.get("source") else [],
            )
        ]

    return [
        _check(
            Status.ok,
            t(f"Transit — {name}", f"Transit: {name}"),
            t(
                "Transit côté piste généralement possible sans visa (billet unique, même aéroport, bagages enregistrés jusqu'au bout, moins de 24 h). Confirme avec la compagnie si l'escale est longue.",
                "Airside transit is generally possible without a visa (single ticket, same airport, bags checked through, under 24 hours). Confirm with the airline if the layover is long.",
            ),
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
        checks.append(
            _check(
                Status.check,
                t(f"Aéroport {iata} inconnu", f"Unknown airport {iata}"),
                t("Impossible de déterminer le pays de cette escale.", "The country of this layover could not be determined."),
                where,
            )
        )
        return TransitView(
            airport=iata,
            airport_label=where,
            country=None,
            country_label=ds.country_name(None),
            layover_minutes=layover,
            change_airport=change_airport,
            status=Status.check,
            checks=checks,
        )

    name = ds.country_name(country)
    reasons_landside = []
    if change_airport:
        reasons_landside.append(
            t(
                f"changement d'aéroport ({arriving.destination} → {leaving.origin})",
                f"change of airport ({arriving.destination} → {leaving.origin})",
            )
        )
    if not journey.single_ticket:
        reasons_landside.append(
            t(
                "billets séparés : il faut récupérer les bagages et se réenregistrer",
                "separate tickets: you have to collect your bags and check in again",
            )
        )
    if layover is not None and layover > lay["max_airside_hours"] * 60:
        reasons_landside.append(t("escale de plus de 24 h", "layover of more than 24 hours"))

    schengen = _schengen()
    if country in (profile.passport, profile.residence):
        checks.append(
            _check(
                Status.ok,
                t(f"Escale — {name}", f"Layover: {name}"),
                t(
                    "Pays dont tu es citoyen ou résident : aucun visa nécessaire.",
                    "You are a citizen or resident of this country: no visa needed.",
                ),
                where,
            )
        )
    elif country in schengen and prev_country in schengen:
        checks.append(
            _check(
                Status.info,
                t(f"Escale — {name}", f"Layover: {name}"),
                t(
                    "Tu es déjà dans l'espace Schengen à ce stade (contrôle fait à l'escale précédente).",
                    "You are already in the Schengen area at this point (checked at the previous layover).",
                ),
                where,
            )
        )
    elif country in schengen and next_country in schengen:
        c = entry_check(
            profile,
            country,
            where,
            t("entrée dans l'espace Schengen pour un vol intra-Schengen", "entering the Schengen area for a flight within it"),
        )
        c.title = t(f"Entrée dans l'espace Schengen — {name}", f"Entering the Schengen area: {name}")
        c.detail = (
            t(
                "Le vol suivant reste dans l'espace Schengen : tu passes l'immigration ici. ",
                "The next flight stays in the Schengen area: you go through immigration here. ",
            )
            + c.detail
        )
        checks.append(c)
    elif reasons_landside:
        c = entry_check(profile, country, where, t("sortie de la zone de transit", "leaving the transit area"))
        c.detail = (
            t("Tu dois sortir de la zone internationale (", "You have to leave the international area (")
            + "; ".join(reasons_landside)
            + "). "
            + c.detail
        )
        checks.append(c)
    else:
        checks.extend(_airside_check(profile, country, iata, prev_country, where))

    if layover is None:
        if (arriving.arrival is None) != (leaving.departure is None):
            checks.append(
                _check(
                    Status.info,
                    t("Durée d'escale inconnue", "Unknown layover time"),
                    t(
                        "Un des horaires manque : vérifie la durée de l'escale.",
                        "One of the times is missing: check how long the layover is.",
                    ),
                    where,
                )
            )
    elif layover < 0:
        checks.append(
            _check(
                Status.check,
                t("Horaires incohérents", "Inconsistent times"),
                t("Le vol suivant part avant l'arrivée du précédent.", "The next flight leaves before the previous one arrives."),
                where,
            )
        )
    else:
        if layover < 60:
            checks.append(
                _check(
                    Status.check,
                    t(f"Correspondance courte ({_fmt_duration(layover)})", f"Short connection ({_fmt_duration(layover)})"),
                    t(
                        "Moins d'une heure pour changer d'avion : risque de rater le vol suivant.",
                        "Less than an hour to change planes: you may miss the next flight.",
                    ),
                    where,
                )
            )
        elif layover >= lay["very_long_hours"] * 60:
            leave = entry_check(profile, country, where, t("si tu veux sortir de l'aéroport", "if you want to leave the airport"))
            checks.append(
                _check(
                    Status.check,
                    t(f"Escale très longue ({_fmt_duration(layover)})", f"Very long layover ({_fmt_duration(layover)})"),
                    t(
                        "Demande à la compagnie si un hôtel de transit est inclus. Pour sortir de l'aéroport : ",
                        "Ask the airline if a transit hotel is included. To leave the airport: ",
                    )
                    + leave.detail,
                    where,
                    leave.sources,
                )
            )
        elif layover >= lay["long_hours"] * 60:
            checks.append(
                _check(
                    Status.info,
                    t(f"Escale longue ({_fmt_duration(layover)})", f"Long layover ({_fmt_duration(layover)})"),
                    t(
                        "Prévois de quoi patienter ; reste en zone internationale si tu n'as pas de visa.",
                        "Bring something to pass the time; stay in the international area if you have no visa.",
                    ),
                    where,
                )
            )
        if arriving.arrival and leaving.departure and arriving.arrival.date() != leaving.departure.date() and layover >= 240:
            checks.append(
                _check(
                    Status.info,
                    t("Escale de nuit", "Overnight layover"),
                    t(
                        "Certains terminaux ferment la nuit : vérifie que tu peux rester en zone de transit.",
                        "Some terminals close at night: check that you can stay in the transit area.",
                    ),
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


VERDICTS_EN = {
    Status.ok: "No visa problem found on this itinerary.",
    Status.info: "No visa problem found. A few points to note.",
    Status.action: "Possible, with paperwork to do before you leave.",
    Status.check: "Check before you buy: at least one point is not certain.",
    Status.likely: "Risky: a transit visa is probably required.",
    Status.required: "A visa is needed on this itinerary (layover or destination).",
    Status.blocked: "Itinerary impossible with this passport.",
}


def analyze(profile: Profile, itinerary: Itinerary) -> Analysis:
    for code in filter(None, [profile.passport, profile.residence]):
        if code not in ds.passports() and code not in ds.countries_fr():
            raise ValueError(t(f"Pays inconnu : {code}", f"Unknown country: {code}"))
    for j in itinerary.journeys:
        for s in j.segments:
            for code in (s.origin, s.destination):
                if ds.airport(code) is None:
                    raise ValueError(t(f"Code aéroport inconnu : {code}", f"Unknown airport code: {code}"))

    journey_views: list[JourneyView] = []
    all_checks: list[Check] = []
    n = len(itinerary.journeys)
    for idx, journey in enumerate(itinerary.journeys):
        label = (
            t("Aller", "Outbound")
            if idx == 0
            else t("Retour", "Return")
            if idx == n - 1 and n == 2
            else t(f"Trajet {idx + 1}", f"Leg {idx + 1}")
        )
        transits = [analyze_transit(profile, journey, i) for i in range(len(journey.segments) - 1)]
        for stop in transits:
            all_checks.extend(stop.checks)
        journey_views.append(
            JourneyView(
                label=label,
                segments=[_segment_view(s) for s in journey.segments],
                transits=transits,
                status=worst(stop.status for stop in transits),
            )
        )

    # Destination finale du premier trajet.
    dest_iata = itinerary.journeys[0].segments[-1].destination
    dest_country = ds.airport_country(dest_iata)
    destination = (
        entry_check(profile, dest_country, _airport_label(dest_iata), t("séjour à destination", "stay at destination"))
        if dest_country
        else None
    )
    if destination:
        all_checks.append(destination)

    # Retour : arrivée finale hors du pays de nationalité / résidence.
    if n > 1:
        back_iata = itinerary.journeys[-1].segments[-1].destination
        back_country = ds.airport_country(back_iata)
        if back_country and back_country not in (profile.passport, profile.residence, dest_country):
            c = entry_check(profile, back_country, _airport_label(back_iata), t("retour", "return"))
            all_checks.append(c)

    overall = worst([c.status for c in all_checks])
    rules = ds.transit_rules()
    return Analysis(
        status=overall,
        status_label=status_label(overall),
        verdict=t(VERDICTS, VERDICTS_EN)[overall],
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
