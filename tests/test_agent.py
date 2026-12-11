import asyncio

from fake_llm import FakeLLM, call, text

from escale import agent
from escale.travel.models import Profile

SN = Profile(passport="SN", residence="TR")


def run(llm, question="Escale à Paris, il me faut un visa ?", **kw):
    async def collect():
        return [ev async for ev in agent.run(question, SN, "TRY", llm=llm, **kw)]

    return asyncio.run(collect())


def test_tool_call_then_cited_answer():
    llm = FakeLLM(
        [
            [call("verifier_trajet", destination="TNR", escales=["CDG"])],
            [text("**Oui.** Il te faut un visa de transit à Paris [S"), text("1]. "), text("Inventé [S7].")],
        ]
    )
    events = run(llm)
    kinds = [e["type"] for e in events]
    assert kinds[:3] == ["step", "widget", "step"]
    assert events[1]["kind"] == "stamp" and events[1]["data"]["tone"] == "visa"
    final = events[-1]
    assert final["type"] == "final"
    assert final["text"] == "**Oui.** Il te faut un visa de transit à Paris [1]. Inventé ."
    assert final["sources"][0]["id"] == "fr-vta" and final["sources"][0]["n"] == 1
    assert final["stats"]["invalid_citations"] == ["S7"]
    # Le résultat de l'outil a bien été renvoyé au modèle.
    response = llm.seen[1][-1].parts[0].function_response
    assert response.name == "verifier_trajet" and response.response["result"]["transits"][0]["status"] == "required"


def test_tool_error_is_reported_to_model_and_user():
    llm = FakeLLM([[call("verifier_trajet", destination="Atlantide")], [text("Je n'ai pas trouvé cet aéroport.")]])
    events = run(llm)
    err = [e for e in events if e["type"] == "step" and e["status"] == "error"]
    assert err and "introuvable" in err[0]["summary"]
    assert "error" in llm.seen[1][-1].parts[0].function_response.response


def test_followups_widget_and_history():
    llm = FakeLLM([[call("proposer_suivis", questions=["Vérifier Addis-Abeba", "Vérifier Doha"])], [text("Voilà.")]])
    events = run(llm, history=[{"role": "user", "text": "Bonjour"}, {"role": "assistant", "text": "Salut[1]"}])
    assert {"type": "widget", "kind": "followups", "data": {"questions": ["Vérifier Addis-Abeba", "Vérifier Doha"]}} in events
    first_turn = llm.seen[0]
    assert first_turn[1].parts[0].text == "Salut"  # anciennes citations retirées
    assert first_turn[-1].parts[0].text.startswith("Escale à Paris")


def test_missing_key_gives_clear_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    events = run(None)
    assert events == [{"type": "error", "message": "La clé Gemini n'est pas configurée sur le serveur (GEMINI_API_KEY)."}]


def test_system_prompt_contains_profile():
    s = agent.system_prompt(SN, "TRY", "IST")
    assert "Sénégal (SN)" in s and "Turquie" in s and "Istanbul (IST)" in s


def test_rank_models_prefers_stable_flash():
    names = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-3.1-flash-preview",
        "gemini-3.0-flash",
        "gemini-2.5-flash-image",
        "gemini-2.5-pro",
        "gemini-embedding-001",
        "gemini-flash-latest",
    ]
    assert agent.rank_models(names)[:3] == ["gemini-2.5-flash-lite", "gemini-3.0-flash", "gemini-2.5-flash"]
    assert "gemini-2.5-flash-image" not in agent.rank_models(names)


class FlakyLLM:
    """Échoue au premier appel, puis répond."""

    def __init__(self):
        self.calls = 0

    async def stream(self, contents, system):
        self.calls += 1
        if self.calls == 1:
            raise agent.LLMError("503")
        yield text("Réponse après nouvel essai.")


def test_turn_is_retried_once_when_gemini_fails_before_writing(monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr(agent.asyncio, "sleep", no_sleep)
    events = run(FlakyLLM())
    assert events[-1]["type"] == "final" and events[-1]["text"] == "Réponse après nouvel essai."


def test_trailing_list_is_dropped_when_checklist_card_is_shown():
    assert agent.drop_trailing_list("Budget : 66 620 TRY [1].\n\n* Réserver\n* Demander le visa") == "Budget : 66 620 TRY [1]."
    assert agent.drop_trailing_list("- seul paragraphe") == "- seul paragraphe"
