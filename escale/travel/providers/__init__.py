"""Fournisseurs de vols : SerpApi (vrais prix Google Flights) si la clé est là, sinon des données de démonstration."""

from __future__ import annotations

import os

from .base import ProviderError


def get_provider():
    from .demo import DemoProvider
    from .serpapi import SerpApiProvider

    return SerpApiProvider() if os.environ.get("SERPAPI_API_KEY") else DemoProvider()


__all__ = ["ProviderError", "get_provider"]
