"""Habiter dans un pays, c'est y avoir un titre de séjour : il compte aussi aux escales."""

import pytest

from escale.travel.engine import analyze
from escale.travel.models import Itinerary, Journey, Profile, Segment, Status


def trajet(passeport, residence, *aeroports):
    segments = [Segment(origin=a, destination=b) for a, b in zip(aeroports, aeroports[1:], strict=False)]
    return analyze(Profile(passport=passeport, residence=residence), Itinerary(journeys=[Journey(segments=segments)]))


@pytest.mark.parametrize("residence", ["FR", "DE", "CH", "IE", "US", "CA", "JP"])
def test_un_titre_de_sejour_dispense_du_visa_de_transit(residence):
    assert trajet("SN", residence, "DSS", "AMS", "NBO").journeys[0].transits[0].status == Status.ok


def test_sans_ce_titre_le_visa_de_transit_reste_exige():
    for residence in (None, "SN", "TR", "MA"):
        assert trajet("SN", residence, "DSS", "AMS", "NBO").journeys[0].transits[0].status == Status.required


def test_un_resident_schengen_circule_dans_la_zone():
    a = trajet("SN", "FR", "CMN", "FCO", "BER")
    assert a.status == Status.ok


def test_un_titre_irlandais_ne_fait_pas_entrer_en_france():
    assert trajet("SN", "IE", "DUB", "CDG").destination.status == Status.required


def test_un_titre_britannique_ne_vaut_que_la_ou_la_liste_le_dit():
    assert trajet("SN", "GB", "DSS", "CDG", "LHR").journeys[0].transits[0].status == Status.ok
    assert trajet("NG", "GB", "LOS", "FRA", "JFK").journeys[0].transits[0].status == Status.required


def test_dublin_est_a_verifier_sauf_sans_visa():
    assert trajet("SN", "TR", "IST", "DUB", "JFK").journeys[0].transits[0].status == Status.check
    assert trajet("US", "US", "IST", "DUB", "JFK").journeys[0].transits[0].status == Status.ok


def test_johannesburg_demande_un_visa_au_pakistan():
    assert trajet("PK", None, "DXB", "JNB", "TNR").journeys[0].transits[0].status == Status.likely
    assert trajet("SN", None, "DXB", "JNB", "TNR").journeys[0].transits[0].status == Status.ok


def test_les_aeroports_ou_l_on_vole():
    from fastapi.testclient import TestClient

    from escale import tools
    from escale.api import app

    def codes(q):
        return [a["code"] for a in TestClient(app).get("/api/airports", params={"q": q}).json()]

    assert codes("dakar") == ["DSS"]
    assert codes("istanbul") == ["IST", "SAW"]
    assert codes("paris")[:2] == ["CDG", "ORY"]
    assert tools.resolve_airport("Berlin") == "BER"
    assert tools.home_airport(Profile(passport="ML", residence="ML")) == "BKO"
