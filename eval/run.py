"""Banc d'évaluation : pose à l'assistant des questions dont la bonne réponse est connue.

Trois mesures, affichées sur la page « Sources officielles » :
- réponses justes : la réponse contient les éléments attendus (questions auxquelles les documents répondent) ;
- réponses sourcées : au moins une citation, aucune référence inventée, aucun paragraphe de fond sans citation ;
- refus justifiés : quand aucun document ne répond, l'assistant le dit au lieu d'inventer.

Usage : GEMINI_API_KEY=… python -m eval.run [--only id1,id2] [--pause 12]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from escale import agent
from escale.citations import unsourced_paragraphs
from escale.kb.store import fold
from escale.travel.models import Profile

HERE = Path(__file__).resolve().parent
REFUSAL = "pas de source officielle"
YES_NO = {"oui", "non"}


def found(answer: str, variant: str) -> bool:
    a, v = fold(answer), fold(variant)
    if v in YES_NO:
        # Oui / non doivent ouvrir la réponse, en mot entier.
        return re.search(rf"\b{v}\b", a[:60]) is not None
    return v in a


def grade(q: dict, text: str, final: dict | None) -> dict:
    sources = final["sources"] if final else []
    invalid = final["stats"]["invalid_citations"] if final else []
    unsourced = unsourced_paragraphs(text)
    sourced = bool(sources) and not invalid and not unsourced
    out = {"sourced": sourced, "citations": len(sources), "invalid_citations": invalid, "unsourced_paragraphs": len(unsourced)}
    if q["expect"] == "answer":
        missing = [g for g in q["must"] if not any(found(text, v) for v in g)]
        out |= {"correct": not missing, "missing": missing}
    elif q["expect"] == "refusal":
        out |= {"correct": REFUSAL in fold(text)}
    else:
        out |= {"correct": "voyage" in fold(text) and not sources}
    return out


async def ask(q: dict) -> tuple[str, dict | None, list[dict], str | None, set[str]]:
    llm = agent.GeminiLLM()
    steps, final, error = [], None, None
    async for ev in agent.run(q["question"], Profile(**q["profile"]), "TRY", llm=llm):
        if ev["type"] == "step" and ev["status"] != "running":
            steps.append({"status": ev["status"], "summary": ev.get("summary", "")})
        elif ev["type"] == "final":
            final = ev
        elif ev["type"] == "error":
            error = ev["message"]
    return (final or {}).get("text", ""), final, steps, error, llm.used_models


def ratio(items: list[dict], key: str) -> dict:
    ok = sum(1 for i in items if i[key])
    return {"score": ok, "total": len(items), "percent": round(100 * ok / len(items)) if items else None}


async def main(only: set[str] | None, pause: float) -> int:
    try:
        llm = agent.GeminiLLM()
        print("Modèles Flash disponibles :", ", ".join(llm.models or await llm._discover()) or "aucun", flush=True)
    except agent.LLMError as e:
        print(e)
        return 2
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]
    if only:
        questions = [q for q in questions if q["id"] in only]
    details, models = [], set()
    for k, q in enumerate(questions):
        if k:
            time.sleep(pause)  # quota gratuit : quelques requêtes par minute
        t0 = time.monotonic()
        text, final, steps, error, used = await ask(q)
        models |= used
        g = grade(q, text, final)
        g |= {
            "id": q["id"],
            "expect": q["expect"],
            "question": q["question"],
            "answer": text,
            "steps": steps,
            "error": error,
            "seconds": round(time.monotonic() - t0, 1),
        }
        details.append(g)
        mark = "OK " if g["correct"] else "NON"
        print(f"[{mark}] {q['id']:<22} sourcée={g['sourced']!s:<5} {g['seconds']} s {error or ''}", flush=True)
        if only:
            for st in steps:
                print(f"    · {st['status']}: {st['summary']}")
            print("    " + text.replace("\n", "\n    "), flush=True)

    answers = [d for d in details if d["expect"] == "answer"]
    refusals = [d for d in details if d["expect"] in ("refusal", "off_topic")]
    result = {
        "run_on": datetime.now(UTC).strftime("%Y-%m-%d"),
        "models": sorted(models),
        "questions": len(details),
        "accuracy": ratio(answers, "correct"),
        "sourced": ratio(answers, "sourced"),
        "refusals": ratio(refusals, "correct"),
        "errors": sum(1 for d in details if d["error"]),
        "details": details,
    }
    if not only:
        (HERE / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("accuracy", "sourced", "refusals", "errors", "models")}, ensure_ascii=False))
    return 1 if result["errors"] == len(details) else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="identifiants séparés par des virgules")
    ap.add_argument("--pause", type=float, default=12)
    args = ap.parse_args()
    sys.exit(asyncio.run(main(set(args.only.split(",")) if args.only else None, args.pause)))
