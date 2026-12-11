"""Relit chaque document officiel et vérifie que les phrases clés y figurent toujours.

Résultat dans escale/kb/status.json, affiché sur la page « Sources officielles » :
  ok          toutes les phrases clés sont encore là
  changed     une phrase clé a disparu : le texte a peut-être changé, à relire
  unreachable la page n'a pas pu être lue (site indisponible ou robot bloqué)

Usage : python scripts/check_sources.py   (lancé chaque semaine par GitHub Actions)
"""

from __future__ import annotations

import html
import io
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from escale.kb import store  # noqa: E402

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; EscaleSourceCheck/1.0; +https://github.com/Khadimrass/escale)"}


def page_text(resp: httpx.Response) -> str:
    if "pdf" in resp.headers.get("content-type", "") or resp.url.path.endswith(".pdf"):
        from pypdf import PdfReader

        return " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(resp.content)).pages)
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", resp.text)
    return html.unescape(re.sub(r"<[^>]+>", " ", raw))


def check(src: store.Source, client: httpx.Client) -> dict:
    try:
        resp = client.get(src.url)
        resp.raise_for_status()
        text = " ".join(store.fold(page_text(resp)).split())
    except Exception as e:  # noqa: BLE001 - toute erreur réseau ou d'analyse = page illisible
        return {"status": "unreachable", "detail": type(e).__name__}
    missing = [p for p in src.check if " ".join(store.fold(p).split()) not in text]
    return {"status": "changed", "missing": missing} if missing else {"status": "ok"}


def main() -> int:
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    docs = {}
    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        for src in store.sources().values():
            if not src.check:
                continue
            res = check(src, client) | {"checked_on": today}
            docs[src.id] = res
            print(f"{res['status']:<12} {src.id}  {res.get('missing') or res.get('detail') or ''}")
    path = store.KB_DIR / "status.json"
    path.write_text(json.dumps({"checked_on": today, "documents": docs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
