"""L'anglais ne garde aucun mot français, et les deux langues appliquent les mêmes règles."""

import asyncio
import json
import re

import pytest
from fake_llm import FakeLLM, call, text
from fastapi.testclient import TestClient

from escale import agent, api, langue, tools
from escale.kb import store
from escale.travel import datastore as ds
from escale.travel.models import Profile

SN = Profile(passport="SN", residence="TR")
client = TestClient(api.app)
FRANCAIS = re.compile(
    r"\b(le|la|les|des|du|une|pour|dans|sur|jours?|sans|pays|escales?|visa de|requis|avec|ou|et|est|vol|vols|séjour|entrée)\b| [:;?!]|\b[ldnj]['’]\w",
    re.I,
)
GARDES = ["Ministerio de Asuntos Exteriores", "La Paz", "Le Mag Voyage"]


def en(f):
    """Joue `f` en anglais, puis rend la langue d'avant."""
    jeton = langue._langue.set("en")
    try:
        return f()
    finally:
        langue._langue.reset(jeton)


def textes(x) -> list[str]:
    if isinstance(x, dict):
        return [s for k, v in x.items() if k not in ("url", "id", "passages", "text", "section") for s in textes(v)]
    if isinstance(x, list | tuple):
        return [s for v in x for s in textes(v)]
    return [x] if isinstance(x, str) and not x.startswith("http") and not x.isupper() else []


def francais(x) -> list[str]:
    out = []
    for s in textes(x):
        propre = s
        for g in GARDES:
            propre = propre.replace(g, "")
        if FRANCAIS.search(propre):
            out.append(s)
    return out


PROFILS = [
    SN,
    Profile(passport="TR", residence="TR"),
    Profile(passport="RU"),
    Profile(passport="NG", residence="FR"),
    Profile(passport="SN", documents=["us_visa"]),
]
ESCALES = ["CDG", "AMS", "MAD", "FRA", "STR", "HAM", "LHR", "JFK", "YYZ", "SYD", "AKL", "RUN", "ADD", "ATH", "VIE", "IST"]


@pytest.mark.parametrize("profil", PROFILS)
def test_memes_regles_dans_les_deux_langues(profil):
    for escale in ESCALES:

        def verifier(e=escale):
            reg = tools.SourceRegistry()
            return tools.check_route(profil, reg, destination="TNR", escales=[e], origine="IST" if e != "IST" else "DSS"), reg.items

        fr, _ = verifier()
        anglais, sources = en(verifier)
        assert [x["status"] for x in fr["transits"]] == [x["status"] for x in anglais["transits"]], escale
        assert fr["_widget"]["data"]["tone"] == anglais["_widget"]["data"]["tone"]
        assert francais([anglais, sources]) == [], escale


def test_chaque_texte_des_regles_est_traduit():
    """Une règle ajoutée sans sa traduction fait échouer ce test."""
    traduits = json.loads((ds.RULES_DIR / "en.json").read_text(encoding="utf-8"))
    phrases = [
        s
        for nom in ("transit_rules.json", "budget_presets.json")
        for s in textes(json.loads((ds.RULES_DIR / nom).read_text(encoding="utf-8")))
        if " " in s
    ]
    assert phrases and [s for s in phrases if s not in traduits] == []
    assert ds.countries_fr().keys() == ds.countries_en().keys()


def test_vols_et_budget_en_anglais():
    async def tout():
        reg = tools.SourceRegistry()
        vols = await tools.search_flights(SN, reg, "TRY", "IST", "TNR", "2027-04-12")
        budget = await tools.estimate_budget(SN, reg, "TRY", "Madagascar", 7, prix_vol=vols["cheapest"]["price"], devise_vol="TRY")
        return vols, budget, reg.items

    vols, budget, sources = en(lambda: asyncio.run(tout()))
    assert francais([vols, budget, sources]) == []
    assert budget["lines"][0]["label"] == "One-way flight" and budget["lines"][2]["label"] == "On the ground (7 days × €23)"
    assert vols["cheapest_without_transit_visa"]["via"] == ["ADD"]
    # Les mêmes offres sont acceptées ou refusées qu'en français.
    fr = asyncio.run(tools.search_flights(SN, tools.SourceRegistry(), "TRY", "IST", "TNR", "2027-04-12"))
    assert [o["transit_ok"] for o in fr["offers"]] == [o["transit_ok"] for o in vols["offers"]]


@pytest.mark.parametrize(
    ("question", "document"),
    [
        ("Do I need a transit visa for a layover in Paris?", "fr-vta"),
        ("airport transit visa Senegal Amsterdam", "nl-vta"),
        ("How much does the e-visa for Madagascar cost?", "mg-evisa"),
        ("long layover hotel Addis Ababa Ethiopian Airlines", "et-addis"),
        ("German airports with a transit zone", "de-vta"),
        ("budget per day in Madagascar", "mg-budget"),
    ],
)
def test_une_question_anglaise_trouve_les_documents_francais(question, document):
    assert document in en(lambda: [p.source_id for p, _ in store.search(question)])
    assert en(lambda: store.search("ski prices in Tignes")) == []


def test_conversation_en_anglais(monkeypatch):
    prompts = []

    class Espion(FakeLLM):
        async def stream(self, contents, system):
            prompts.append(system)
            async for p in super().stream(contents, system):
                yield p

    tours = [
        [
            call("verifier_trajet", destination="TNR", escales=["CDG"]),
            call("chercher_documents", question="transit visa Paris"),
            call("exigences_entree", pays="Madagascar"),
            call("estimer_budget", pays="MG", nuits=7),
            call("chercher_vols", origine="IST", destination="TNR", date_aller="2027-04-12"),
        ],
        [text("**Yes.** You need an ATV [S1].")],
    ]
    monkeypatch.setattr(agent, "GeminiLLM", lambda: Espion(tours))
    api._hits.clear()
    corps = {"question": "Layover in Paris?", "profile": {"passport": "SN", "residence": "TR"}, "currency": "TRY"}
    r = client.post("/api/chat", params={"langue": "en"}, json=corps)
    evs = [json.loads(ligne[6:]) for ligne in r.text.splitlines() if ligne.startswith("data: ")]
    assert "Everything the user will read is in English" in prompts[0] and "Senegal (SN)" in prompts[0] and "Türkiye" in prompts[0]
    assert francais(evs) == []
    assert evs[-1]["sources"][0]["title"] == "France-Visas: the airport transit visa"
    assert {e.get("label") for e in evs if e["type"] == "step"} >= {"Entry conditions: Madagascar", "Budget: 7 days, Madagascar"}


def test_listes_en_anglais_puis_en_francais():
    for route in ("/api/options", "/api/sources", "/api/airports?q=london"):
        sep = "&" if "?" in route else "?"
        assert francais(client.get(f"{route}{sep}langue=en").json()) == [], route
    assert {"code": "TR", "iso3": "TUR", "name": "Turquie"} in client.get("/api/options").json()["countries"]
