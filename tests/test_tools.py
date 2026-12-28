import asyncio

import pytest

from escale import tools
from escale.travel.models import Profile

SN = Profile(passport="SN", residence="TR")


def test_paris_requires_transit_visa_for_senegal():
    reg = tools.SourceRegistry()
    r = tools.check_route(SN, reg, destination="TNR", escales=["Paris"])
    assert r["route"] == "IST → CDG → TNR"
    assert r["transits"][0]["status"] == "required"
    assert r["_widget"]["data"]["text"] == "VISA DE TRANSIT EXIGÉ"
    ref = r["transits"][0]["checks"][0]["sources"][0]
    assert reg.items[ref]["id"] == "fr-vta"


def test_addis_ababa_is_fine_and_germany_too():
    reg = tools.SourceRegistry()
    assert tools.check_route(SN, reg, destination="TNR", escales=["ADD"])["_widget"]["data"]["tone"] == "ok"
    assert tools.check_route(SN, reg, destination="TNR", escales=["FRA"])["transits"][0]["status"] == "ok"


def test_amsterdam_requires_visa_and_madrid_is_flagged_as_likely():
    reg = tools.SourceRegistry()
    assert tools.check_route(SN, reg, destination="TNR", escales=["AMS"])["transits"][0]["status"] == "required"
    madrid = tools.check_route(SN, reg, destination="TNR", escales=["Madrid"])["transits"][0]
    assert madrid["status"] == "likely"
    assert "consulat" in madrid["checks"][0]["detail"]


def test_schengen_visa_exempts():
    p = Profile(passport="SN", residence="TR", documents=["schengen_visa"])
    assert tools.check_route(p, tools.SourceRegistry(), destination="TNR", escales=["CDG"])["transits"][0]["status"] == "ok"


def test_registry_gives_stable_short_refs():
    reg = tools.SourceRegistry()
    assert reg.ref("fr-vta") == "S1"
    assert reg.ref("https://france-visas.gouv.fr/visa-de-transit-aeroportuaire") == "S1"
    assert reg.ref("mg-evisa") == "S2"


def test_resolve_places():
    assert tools.resolve_airport("Istanbul") == "IST"
    assert tools.resolve_airport("addis-abeba") == "ADD"
    assert tools.resolve_country("Madagascar") == "MG"
    with pytest.raises(tools.ToolError):
        tools.resolve_airport("Atlantide")


def test_search_documents_returns_refs():
    reg = tools.SourceRegistry()
    r = tools.search_documents(reg, "tarif e-visa Madagascar 15 jours")
    assert r["passages"][0]["source"] == "S1"
    assert reg.items["S1"]["id"] == "mg-evisa"
    assert tools.search_documents(reg, "prix du ski à Tignes")["passages"] == []


def test_flights_demo_prefers_route_without_transit_visa():
    reg = tools.SourceRegistry()
    r = asyncio.run(tools.search_flights(SN, reg, "TRY", "IST", "TNR", "2027-04-12", "2027-04-19"))
    assert r["live"] is False and "Exemple réel" in r["note"]
    best = r["cheapest_without_transit_visa"]
    assert best["via"] == ["ADD"] and best["transit_ok"]
    assert r["cheapest"]["price"] <= best["price"]
    assert r["_widget"]["data"]["via"][0]["city"] == "Addis-Abeba"


def test_flights_reject_past_dates():
    with pytest.raises(tools.ToolError):
        asyncio.run(tools.search_flights(SN, tools.SourceRegistry(), "TRY", "IST", "TNR", "2020-01-01"))


def test_budget_for_madagascar():
    reg = tools.SourceRegistry()
    b = asyncio.run(tools.estimate_budget(SN, reg, "TRY", "MG", 7, prix_vol=48730, devise_vol="TRY"))
    labels = [line["label"] for line in b["lines"]]
    assert "Sur place (7 jours × 23 €)" in labels
    assert b["currency"] == "TRY" and b["total_target"] > 48730
    assert any(reg.items[r]["id"] == "taux-bce" for r in b["sources"])


def test_budget_without_preset_needs_daily_amount():
    with pytest.raises(tools.ToolError):
        asyncio.run(tools.estimate_budget(SN, tools.SourceRegistry(), "TRY", "JP", 5))
    b = asyncio.run(tools.estimate_budget(SN, tools.SourceRegistry(), "EUR", "JP", 5, budget_quotidien_eur=60))
    assert b["total_eur"] > 300


def test_transit_only_question_without_destination():
    reg = tools.SourceRegistry()
    r = tools.check_route(SN, reg, escales=["Paris"])
    assert r["route"] == "IST → CDG → IST"
    assert r["transits"][0]["status"] == "required" and r["destination"] is None
    assert reg.items[r["transits"][0]["checks"][0]["sources"][0]]["id"] == "fr-vta"
    assert tools.check_route(SN, reg, escales=["ADD"])["_widget"]["data"]["text"] == "PAS DE VISA DE TRANSIT"
    with pytest.raises(tools.ToolError):
        tools.check_route(SN, reg)


def test_invented_daily_budget_is_ignored_but_stated_one_is_used():
    q = "Prépare une semaine à Madagascar, petit budget."
    b = asyncio.run(tools.estimate_budget(SN, tools.SourceRegistry(), "EUR", "MG", 7, budget_quotidien_eur=40, question=q))
    assert "Sur place (7 jours × 23 €)" in [line["label"] for line in b["lines"]] and "notes" not in b
    b = asyncio.run(
        tools.estimate_budget(SN, tools.SourceRegistry(), "EUR", "MG", 7, budget_quotidien_eur=40, question=q + " Avec 40 € par jour.")
    )
    assert "Sur place (7 jours × 40 €)" in [line["label"] for line in b["lines"]]


def test_checklist_drops_source_refs():
    assert tools.make_checklist(["Demander l'e-visa [S3].", "Réserver [S1, S2]"])["items"] == ["Demander l'e-visa.", "Réserver"]


def test_one_way_flight_is_labelled_as_such_in_budget():
    reg = tools.SourceRegistry()
    r = asyncio.run(tools.search_flights(SN, reg, "TRY", "IST", "TNR", "2027-04-12"))
    price = r["cheapest"]["price"]
    b = asyncio.run(tools.estimate_budget(SN, reg, "TRY", "MG", 7, prix_vol=price, devise_vol="TRY"))
    assert b["lines"][0]["label"] == "Vol aller simple"


def test_spanish_consulates_publish_different_lists():
    def madrid(passport):
        return tools.check_route(Profile(passport=passport), tools.SourceRegistry(), destination="TNR", escales=["MAD"])["transits"][0]

    for passport in ("SN", "EG", "NP", "RU", "IN"):  # sur une partie des listes seulement
        assert madrid(passport)["status"] == "likely", passport
        assert len(madrid(passport)["checks"][0]["sources"]) == 2
    assert madrid("CI")["status"] == "required"
    assert madrid("GA")["status"] == "ok"
