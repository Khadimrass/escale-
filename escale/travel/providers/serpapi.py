"""Fournisseur SerpApi : vrais résultats Google Flights (prix, escales, horaires) et indicateurs de prix.

Offre gratuite : 250 recherches par mois. Clé à placer dans SERPAPI_API_KEY.
Documentation : https://serpapi.com/google-flights-api
"""

from __future__ import annotations

import os
from datetime import datetime

import httpx

from ...langue import t
from ..models import Itinerary, Journey, SearchRequest, Segment
from .base import PriceInsights, ProviderError, ProviderResult

API_URL = "https://serpapi.com/search.json"
MAX_RESULTS = 25


def _dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _flight_number(raw: str | None) -> tuple[str | None, str | None]:
    """'ET 720' -> ('ET', '720')."""
    if not raw:
        return None, None
    parts = raw.split()
    if len(parts) >= 2 and len(parts[0]) == 2:
        return parts[0].upper(), "".join(parts[1:])
    return None, raw


def option_to_itinerary(option: dict, currency: str) -> Itinerary | None:
    segments = []
    for f in option.get("flights", []):
        dep, arr = f.get("departure_airport") or {}, f.get("arrival_airport") or {}
        if not dep.get("id") or not arr.get("id"):
            return None
        carrier, number = _flight_number(f.get("flight_number"))
        segments.append(
            Segment(
                origin=dep["id"],
                destination=arr["id"],
                departure=_dt(dep.get("time")),
                arrival=_dt(arr.get("time")),
                carrier=carrier,
                flight_number=number,
            )
        )
    price = option.get("price")
    if not segments or price is None:
        return None
    note = None
    if option.get("type", "").lower().startswith("round"):
        note = "Prix aller-retour ; seul l'aller est détaillé (Google Flights)."
    return Itinerary(journeys=[Journey(segments=segments)], price=float(price), currency=currency, source="google_flights", note=note)


def parse_insights(data: dict, currency: str) -> PriceInsights | None:
    pi = data.get("price_insights")
    if not pi:
        return None
    rng = pi.get("typical_price_range") or [None, None]
    history = []
    for point in pi.get("price_history") or []:
        if isinstance(point, list | tuple) and len(point) == 2 and point[1] is not None:
            history.append((int(point[0]), float(point[1])))
    return PriceInsights(
        currency=currency,
        lowest_price=pi.get("lowest_price"),
        price_level=pi.get("price_level"),
        typical_low=rng[0] if len(rng) > 0 else None,
        typical_high=rng[1] if len(rng) > 1 else None,
        history=history,
    )


def parse_response(data: dict, currency: str) -> ProviderResult:
    if data.get("error"):
        raise ProviderError(f"SerpApi: {data['error']}")
    options = (data.get("best_flights") or []) + (data.get("other_flights") or [])
    itineraries = [it for it in (option_to_itinerary(o, currency) for o in options) if it is not None]
    itineraries.sort(key=lambda it: it.price or 0)
    return ProviderResult(itineraries=itineraries[:MAX_RESULTS], insights=parse_insights(data, currency))


class SerpApiProvider:
    name = "google_flights"
    live_prices = True

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("SERPAPI_API_KEY")
        if not self.api_key:
            raise ProviderError(t("SERPAPI_API_KEY manquant", "SERPAPI_API_KEY missing"))

    async def search(self, req: SearchRequest) -> ProviderResult:
        currency = req.currency.upper()
        params = {
            "engine": "google_flights",
            "departure_id": req.origin,
            "arrival_id": req.destination,
            "outbound_date": req.departure_date,
            "type": "1" if req.return_date else "2",
            "currency": currency,
            "hl": "fr",
            "api_key": self.api_key,
        }
        if req.return_date:
            params["return_date"] = req.return_date
        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.get(API_URL, params=params)
        if resp.status_code == 401:
            raise ProviderError(t("Clé SerpApi invalide", "Invalid SerpApi key"))
        if resp.status_code == 429:
            raise ProviderError(t("Quota SerpApi épuisé pour ce mois", "SerpApi quota used up for this month"))
        if resp.status_code >= 400:
            raise ProviderError(t(f"SerpApi a répondu {resp.status_code}", f"SerpApi answered {resp.status_code}"))
        return parse_response(resp.json(), currency)
