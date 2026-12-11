import json

from fake_llm import FakeLLM, call, text
from fastapi.testclient import TestClient

from escale import agent, api

client = TestClient(api.app)
BODY = {"question": "Escale à Paris ?", "profile": {"passport": "SN", "residence": "TR"}, "currency": "TRY"}


def events(resp):
    return [json.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]


def test_chat_streams_events(monkeypatch):
    fake = FakeLLM([[call("verifier_trajet", destination="TNR", escales=["CDG"])], [text("**Oui.** VTA exigé [S1].")]])
    monkeypatch.setattr(agent, "GeminiLLM", lambda: fake)
    api._hits.clear()
    r = client.post("/api/chat", json=BODY)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    evs = events(r)
    assert evs[-1]["type"] == "final" and evs[-1]["sources"][0]["id"] == "fr-vta"


def test_chat_validates_input():
    assert client.post("/api/chat", json={**BODY, "currency": "BTC"}).status_code == 422
    assert client.post("/api/chat", json={**BODY, "profile": {"passport": "SEN"}}).status_code == 422


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(api, "RATE_LIMIT", 2)
    monkeypatch.setattr(agent, "GeminiLLM", lambda: FakeLLM([[text("ok")]] * 3))
    api._hits.clear()
    codes = [client.post("/api/chat", json=BODY).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_sources_eval_airports_health():
    s = client.get("/api/sources").json()
    fr = next(d for d in s["documents"] if d["id"] == "fr-vta")
    assert fr["passages"] >= 5 and fr["url"].startswith("https://france-visas.gouv.fr")
    assert client.get("/api/eval").status_code == 200
    assert client.get("/api/airports", params={"q": "addis"}).json()[0]["code"] == "ADD"
    h = client.get("/api/health").json()
    assert h["ok"] and h["live_flights"] is False
    assert any(c["code"] == "SN" for c in client.get("/api/options").json()["countries"])


def test_feedback():
    assert client.post("/api/feedback", json={"verdict": "error", "question": "q", "answer": "a"}).status_code == 204
