from eval.run import found, grade

FINAL = {"sources": [{"n": 1}], "stats": {"invalid_citations": []}}


def test_yes_no_must_open_the_answer():
    assert found("**Oui.** Il te faut un VTA[1].", "oui")
    assert not found("Il faut d'abord regarder ton titre de séjour et ton billet avant de répondre oui.", "oui")
    assert not found("Bonjour[1].", "non")


def test_grade_answer_and_sourcing():
    q = {"expect": "answer", "must": [["oui"], ["vta", "visa de transit"]]}
    g = grade(q, "**Oui.** Il te faut un visa de transit aéroportuaire en France[1].", FINAL)
    assert g["correct"] and g["sourced"]
    g = grade(q, "**Oui.** " + "Une longue explication sans aucune source qui affirme des règles de visa de transit en France." * 2, FINAL)
    assert g["correct"] and not g["sourced"]


def test_grade_refusal_and_off_topic():
    assert grade({"expect": "refusal"}, "Je n'ai pas de source officielle pour répondre à ça.", None)["correct"]
    assert not grade({"expect": "refusal"}, "Ça coûte 60 €.", None)["correct"]
    assert grade({"expect": "off_topic"}, "Je ne traite que les questions de voyage.", {"sources": [], "stats": {"invalid_citations": []}})[
        "correct"
    ]
