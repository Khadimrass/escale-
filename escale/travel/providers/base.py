"""Interface commune des fournisseurs de vols."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from ..models import Itinerary, SearchRequest


class ProviderError(RuntimeError):
    pass


@dataclass
class PriceInsights:
    """Indicateurs de prix de Google Flights pour une recherche (route + dates)."""

    currency: str
    lowest_price: float | None = None
    price_level: str | None = None  # low | typical | high
    typical_low: float | None = None
    typical_high: float | None = None
    history: list[tuple[int, float]] = field(default_factory=list)  # (timestamp UNIX, prix)

    def as_dict(self) -> dict:
        return {
            "currency": self.currency,
            "lowest_price": self.lowest_price,
            "price_level": self.price_level,
            "typical_low": self.typical_low,
            "typical_high": self.typical_high,
            "history": [[ts, price] for ts, price in self.history],
        }


@dataclass
class ProviderResult:
    itineraries: list[Itinerary]
    insights: PriceInsights | None = None


class FlightProvider(Protocol):
    name: str
    live_prices: bool

    async def search(self, req: SearchRequest) -> ProviderResult:
        """Retourne des itinéraires (le prix est exprimé dans `itinerary.currency`)."""
        ...
