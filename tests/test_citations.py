from escale.citations import CitationStream, strip_citations, unsourced_paragraphs


def test_renumbers_in_order_of_first_use():
    c = CitationStream()
    out = c.feed("Oui [S3]. Et aussi [S1, S3].")
    assert out == "Oui [1]. Et aussi [2][1]."
    assert c.order == ["S3", "S1"]


def test_marker_split_across_chunks():
    c = CitationStream()
    parts = [c.feed("Un VTA est exigé [S"), c.feed("2"), c.feed("] ici."), c.flush()]
    assert "".join(parts) == "Un VTA est exigé [1] ici."


def test_unknown_references_are_dropped_and_reported():
    c = CitationStream(known={"S1"})
    out = c.feed("Vrai [S1]. Inventé [S9].") + c.flush()
    assert out == "Vrai [1]. Inventé ."
    assert c.invalid == ["S9"]


def test_helpers():
    assert strip_citations("Oui[1][2].") == "Oui."
    long = "Ce paragraphe affirme quelque chose d'important sur les visas sans donner la moindre source, ce qui pose problème."
    assert unsourced_paragraphs(long) == [long]
    assert unsourced_paragraphs(long + "[1]") == []


def test_raw_numbers_and_handwritten_bibliography_are_removed():
    c = CitationStream(known={"S1"})
    c.feed("**Oui.** Il faut un VTA [S1]. Visa à l'arrivée [2].\n\n[1] France-Visas / Code des visas\n[2] Ministère malgache")
    c.flush()
    assert c.finalize() == "**Oui.** Il faut un VTA [1]. Visa à l'arrivée."
    assert c.invalid == ["[2]"]


def test_sources_heading_paragraph_is_dropped():
    c = CitationStream()
    c.feed("Réponse [S1].\n\n**Sources :**\n- [S1] France-Visas")
    c.flush()
    assert c.finalize() == "Réponse [1]."
