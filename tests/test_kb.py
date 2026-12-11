import json

from escale.kb import store


def test_every_document_is_declared_and_has_passages():
    ids = {p.source_id for p in store.passages()}
    assert ids <= set(store.sources())
    assert {"fr-vta", "nl-vta", "de-vta", "es-vta", "mg-evisa", "eu-code-visas"} <= ids


def test_engine_sources_are_all_known():
    rules = json.loads((store.KB_DIR.parent / "travel" / "rules" / "transit_rules.json").read_text())
    urls = set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "source":
                    urls.add(v)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(rules)
    missing = [u for u in urls if store.source_for_url(u) is None]
    assert not missing


def top(q):
    hits = store.search(q)
    return hits[0][0].source_id if hits else None


def test_retrieval_finds_the_right_document():
    assert top("visa de transit pour une escale à Paris avec un passeport sénégalais") == "fr-vta"
    assert top("Combien coûte l'e-visa pour Madagascar ?") == "mg-evisa"
    assert top("correspondance à Amsterdam Schiphol") == "nl-vta"
    assert top("horaires de transit à Hambourg") == "de-vta"


def test_no_passage_for_unrelated_questions():
    assert store.search("météo à Tokyo demain") == []
    assert store.search("recette du thieboudienne") == []


def test_fold_and_tokenize():
    assert store.fold("Sénégal Éthiopie") == "senegal ethiopie"
    assert "visa" in store.tokenize("VTA", expand=True)
