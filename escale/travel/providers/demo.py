"""Fournisseur de démonstration : offres réelles relevées à la main, sans clé d'API.

Seuls l'heure de départ, l'heure d'arrivée, les escales et (parfois) la durée d'escale ont été relevés.
Quand toutes les durées d'escale sont connues, les horaires intermédiaires sont estimés en répartissant
le temps de vol au prorata des distances ; sinon, seuls le départ et l'arrivée finale sont renseignés.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from ...langue import t
from .. import datastore as ds
from ..models import Itinerary, Journey, SearchRequest, Segment
from .base import ProviderError, ProviderResult

DATA = json.loads((Path(__file__).with_name("demo_data.json")).read_text(encoding="utf-8"))


def _distance_km(a: str, b: str) -> float:
    pa, pb = ds.airport(a), ds.airport(b)
    lat1, lon1, lat2, lon2 = map(math.radians, (pa["lat"], pa["lon"], pb["lat"], pb["lon"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _utc(local: datetime, iata: str) -> datetime:
    return local.replace(tzinfo=ZoneInfo(ds.airport(iata)["tz"]))


def _local(utc_dt: datetime, iata: str) -> datetime:
    return utc_dt.astimezone(ZoneInfo(ds.airport(iata)["tz"])).replace(tzinfo=None)


def build_journey(origin: str, destination: str, offer: dict) -> Journey:
    points = [origin, *offer["via"], destination]
    dep = datetime.fromisoformat(offer["dep"])
    arr = datetime.fromisoformat(offer["arr"])
    legs = list(zip(points, points[1:], strict=False))
    carriers = offer["carriers"]

    if all(lay is not None for lay in offer["layovers"]):
        total = (_utc(arr, destination) - _utc(dep, origin)).total_seconds() / 60
        flying = total - sum(offer["layovers"])
        dists = [_distance_km(a, b) for a, b in legs]
        now = _utc(dep, origin)
        segments = []
        for k, (a, b) in enumerate(legs):
            dur = timedelta(minutes=round(flying * dists[k] / sum(dists)))
            seg_arr = now + dur
            segments.append(Segment(origin=a, destination=b, departure=_local(now, a), arrival=_local(seg_arr, b), carrier=carriers[k]))
            if k < len(offer["layovers"]):
                now = seg_arr + timedelta(minutes=offer["layovers"][k])
        return Journey(segments=segments)

    segments = []
    for k, (a, b) in enumerate(legs):
        segments.append(
            Segment(
                origin=a,
                destination=b,
                departure=dep if k == 0 else None,
                arrival=arr if k == len(legs) - 1 else None,
                carrier=carriers[k],
                date=dep.date().isoformat() if k == 0 else None,
            )
        )
    return Journey(segments=segments)


class DemoProvider:
    name = "demo"
    live_prices = False

    async def search(self, req: SearchRequest) -> ProviderResult:
        route = DATA["routes"].get(f"{req.origin}-{req.destination}")
        if route is None:
            raise ProviderError(
                t(
                    "Sans clé SerpApi, seule la route d’exemple Istanbul → Antananarivo est disponible.",
                    "Without a SerpApi key, only the example route Istanbul → Antananarivo is available.",
                )
            )
        out = []
        for offer in route["offers"]:
            out.append(
                Itinerary(
                    journeys=[build_journey(req.origin, req.destination, offer)],
                    price=offer["price"],
                    currency=route["currency"],
                    source="demo",
                    note=f"Exemple relevé le {DATA['observed_on']} ({route['search']}). Prix aller-retour ; seul l'aller est détaillé, horaires d'escale estimés.",
                )
            )
        return ProviderResult(itineraries=out)
