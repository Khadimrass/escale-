"""Taux de change (BCE via l'API gratuite Frankfurter), avec cache et valeurs de secours."""

from __future__ import annotations

import time

import httpx

from ..langue import t

FRANKFURTER_URL = "https://api.frankfurter.app/latest"
CACHE_SECONDS = 6 * 3600

# Monnaies à parité fixe avec l'euro (franc CFA BCEAO / BEAC).
PEGGED_TO_EUR = {"XOF": 655.957, "XAF": 655.957, "KMF": 491.96775}

# Valeurs de secours approximatives (EUR -> devise) si l'API est injoignable.
FALLBACK = {"date": "2026-12-09", "rates": {"EUR": 1.0, "TRY": 54.0, "USD": 1.15, "GBP": 0.86, "MGA": 5100.0, "MAD": 10.8, "CHF": 0.93}}

_cache: dict = {"at": 0.0, "data": None}


async def eur_rates() -> dict:
    """{'base': 'EUR', 'date': ..., 'rates': {...}, 'live': bool}"""
    if _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
            resp = await client.get(FRANKFURTER_URL, params={"from": "EUR"})
            resp.raise_for_status()
            payload = resp.json()
        rates = {"EUR": 1.0, **payload["rates"]}
        for code, value in FALLBACK["rates"].items():
            rates.setdefault(code, value)
        data = {"base": "EUR", "date": payload.get("date"), "rates": rates, "live": True}
    except (httpx.HTTPError, KeyError, ValueError):
        data = {"base": "EUR", "date": FALLBACK["date"], "rates": dict(FALLBACK["rates"]), "live": False}
    data["rates"].update(PEGGED_TO_EUR)
    _cache.update(at=time.time(), data=data)
    return data


def convert(amount: float, src: str, dst: str, rates: dict) -> float:
    src, dst = src.upper(), dst.upper()
    table = rates["rates"]
    if src not in table or dst not in table:
        missing = src if src not in table else dst
        raise ValueError(t(f"Devise non prise en charge : {missing}", f"Unsupported currency: {missing}"))
    return amount / table[src] * table[dst]
