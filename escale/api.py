"""API HTTP d'Escale : conversation en flux (SSE), sources, évaluation, et le site React."""

from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

from . import agent, langue, tools
from .kb import store
from .langue import t
from .travel import datastore as ds
from .travel.models import DOCUMENT_TAGS, DOCUMENT_TAGS_EN, Profile
from .travel.providers import get_provider

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = Path(os.environ.get("WEB_DIR", ROOT / "frontend" / "dist"))
STATUS_FILE = store.KB_DIR / "status.json"
EVAL_FILE = ROOT / "eval" / "results.json"
CURRENCIES = ["TRY", "EUR", "USD", "XOF", "MGA", "GBP", "MAD", "CHF"]

# Protège le quota gratuit de Gemini : questions par adresse IP sur une fenêtre glissante.
RATE_LIMIT = int(os.environ.get("CHAT_RATE_LIMIT", "15"))
RATE_WINDOW = 600

log = logging.getLogger("escale")
logging.basicConfig(level=logging.INFO, format="%(message)s")

app = FastAPI(title="Escale", version="1.0", dependencies=[Depends(langue.choisir)])
_hits: dict[str, deque] = defaultdict(deque)


class Message(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    text: str = Field(..., max_length=6000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1200)
    profile: Profile
    currency: str = "TRY"
    home: str | None = Field(None, min_length=3, max_length=3)
    history: list[Message] = Field(default_factory=list, max_length=20)

    @field_validator("currency")
    @classmethod
    def _currency(cls, v):
        v = v.upper()
        if v not in CURRENCIES:
            raise ValueError(t(f"Monnaie non prise en charge : {v}", f"Unsupported currency: {v}"))
        return v


class Feedback(BaseModel):
    verdict: str = Field(..., pattern="^(useful|error)$")
    question: str = Field(..., max_length=1200)
    answer: str = Field(..., max_length=8000)
    comment: str | None = Field(None, max_length=1000)


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def _check_rate(ip: str) -> None:
    now = time.time()
    q = _hits[ip]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        raise HTTPException(
            429,
            t("Trop de questions d'affilée. Réessaie dans quelques minutes.", "Too many questions in a row. Try again in a few minutes."),
        )
    q.append(now)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "assistant": bool(os.environ.get("GEMINI_API_KEY")),
        "live_flights": get_provider().live_prices,
        "rules_as_of": ds.transit_rules()["as_of"],
        "version": os.environ.get("RENDER_GIT_COMMIT", "")[:7] or None,
    }


@app.get("/api/options")
def options():
    iso3 = json.loads((ds.DATA_DIR / "iso3.json").read_text(encoding="utf-8"))
    countries = sorted(
        ({"code": c, "iso3": iso3.get(c, c), "name": n} for c, n in ds.countries().items()), key=lambda x: store.fold(x["name"])
    )
    return {"countries": countries, "currencies": CURRENCIES, "documents": t(DOCUMENT_TAGS, DOCUMENT_TAGS_EN)}


@app.get("/api/airports")
def airports(q: str = Query(..., min_length=2, max_length=40), limit: int = Query(8, le=20)):
    ql = store.fold(q)
    results = []
    for code, ap in ds.airports().items():
        if code in tools.WITHOUT_AIRLINES and code.lower() != ql:
            continue
        city, name = store.fold(ap["city"]), store.fold(ap["name"])
        score = 0 if code.lower() == ql else 1 if city.startswith(ql) else 2 if ql in name or ql in city else None
        if score is not None:
            main = code in tools.HOME_AIRPORTS.values() or code in tools.CITY_AIRPORTS.values()
            results.append((score, not main, not ("international" in name or city in name), ap["city"], code, ap))
    results.sort()
    return [
        {"code": code, "city": ap["city"], "name": ap["name"], "country": ds.country_name(ap["country"])}
        for *_, code, ap in results[:limit]
    ]


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    _check_rate(_client_ip(request))

    async def events():
        final = None
        async for ev in agent.run(req.question, req.profile, req.currency, req.home, [m.model_dump() for m in req.history]):
            if ev["type"] == "final":
                final = ev
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        if final:
            log.info(
                json.dumps(
                    {
                        "event": "answer",
                        "tools": final["stats"]["tool_calls"],
                        "sources": len(final["sources"]),
                        "s": final["stats"]["seconds"],
                    }
                )
            )

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/sources")
def sources():
    status = json.loads(STATUS_FILE.read_text(encoding="utf-8")) if STATUS_FILE.exists() else {"checked_on": None, "documents": {}}
    passages_by_doc: dict[str, int] = defaultdict(int)
    for p in store.passages():
        passages_by_doc[p.source_id] += 1
    docs = []
    for s in store.sources().values():
        st = status["documents"].get(s.id, {})
        docs.append(
            s.public()
            | {
                "passages": passages_by_doc.get(s.id, 0),
                "status": st.get("status", "unchecked" if s.check else "manual"),
                "checked_on": st.get("checked_on"),
            }
        )
    return {"checked_on": status.get("checked_on"), "rules_as_of": ds.transit_rules()["as_of"], "documents": docs}


@app.get("/api/eval")
def evaluation():
    if not EVAL_FILE.exists():
        return {"available": False}
    data = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    return {"available": True, **{k: v for k, v in data.items() if k != "details"}}


@app.post("/api/feedback", status_code=204)
def feedback(fb: Feedback):
    log.info(json.dumps({"event": "feedback", **fb.model_dump()}, ensure_ascii=False))


# --------------------------------------------------------------------------- site React


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    target = (WEB_DIR / path).resolve()
    if path and target.is_file() and WEB_DIR.resolve() in target.parents:
        return FileResponse(target)
    index = WEB_DIR / "index.html"
    if not index.exists():
        raise HTTPException(404, "Le site n'est pas compilé (npm run build dans frontend/).")
    # La page est revérifiée à chaque visite : une nouvelle version se voit tout de suite.
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
