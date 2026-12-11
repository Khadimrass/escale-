import pytest

from escale.travel import rates

OFFLINE_RATES = {"base": "EUR", "date": "2026-12-09", "rates": {**rates.FALLBACK["rates"], **rates.PEGGED_TO_EUR}, "live": False}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Pas d'appel réseau dans les tests : taux de secours, pas de clé SerpApi."""

    async def fake_rates():
        return OFFLINE_RATES

    monkeypatch.setattr(rates, "eur_rates", fake_rates)
    monkeypatch.setattr("escale.tools.eur_rates", fake_rates)
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)
