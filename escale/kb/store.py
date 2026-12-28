"""Base de connaissances : documents officiels découpés en passages, recherche BM25.

Chaque fichier `docs/<id>.md` contient des sections « ## Titre » ; une section = un passage.
Les métadonnées (titre, URL, date de lecture) sont dans `sources.json`.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..langue import courante

KB_DIR = Path(__file__).resolve().parent
DOCS_DIR = KB_DIR / "docs"

STOPWORDS = set(
    """a au aux avec ce ces dans de des du elle en et eux il je la le les leur lui ma mais me meme mes moi mon ne nos notre nous on ou
    par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous c d j l m n s t y est sont etre ai as avons
    faut il-faut quel quelle quels quelles comment est-ce dois doit peut peux veux ca cela si plus moins tres aussi bien
    the of to and for in on is are be do does i my with from at""".split()
)

# Mots qui veulent dire la même chose pour la recherche (forme repliée sans accents).
SYNONYMS = {
    "vta": ["visa", "transit", "aeroportuaire"],
    "atv": ["visa", "transit", "aeroportuaire"],
    "escale": ["transit", "correspondance"],
    "correspondance": ["transit", "escale"],
    "paris": ["france"],
    "cdg": ["france", "paris"],
    "orly": ["france", "paris"],
    "roissy": ["france", "paris"],
    "amsterdam": ["pays", "bas", "schiphol"],
    "schiphol": ["pays", "bas"],
    "francfort": ["allemagne"],
    "munich": ["allemagne"],
    "madrid": ["espagne"],
    "barcelone": ["espagne"],
    "addis": ["ethiopie", "ethiopian"],
    "senegalais": ["senegal"],
    "senegalaise": ["senegal"],
    "turc": ["turquie"],
    "malgache": ["madagascar"],
    "antananarivo": ["madagascar"],
    "tananarive": ["madagascar"],
    "prix": ["tarif", "cout"],
    "combien": ["tarif", "cout", "prix"],
    "coute": ["tarif", "cout"],
    "evisa": ["visa", "electronique", "e-visa"],
    "dispense": ["dispenses", "exempte"],
    "exemption": ["dispenses"],
}


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def tokenize(text: str, expand: bool = False) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", fold(text))
    out: list[str] = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
        if expand:
            out.extend(SYNONYMS.get(w, []))
    return out


@lru_cache(maxsize=1)
def _english() -> dict:
    return json.loads((KB_DIR / "sources.en.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    publisher: str
    country: str
    kind: str
    url: str
    read_on: str | None
    check: tuple[str, ...] = ()

    def public(self) -> dict:
        out = {
            "id": self.id,
            "title": self.title,
            "publisher": self.publisher,
            "country": self.country,
            "kind": self.kind,
            "url": self.url,
            "read_on": self.read_on,
        }
        if courante() == "en":
            en = _english()
            out |= {**en["documents"][self.id], "country": en["countries"][self.country], "kind": en["kinds"][self.kind]}
        return out


@dataclass(frozen=True)
class Passage:
    id: str
    source_id: str
    heading: str
    text: str


@lru_cache(maxsize=1)
def sources() -> dict[str, Source]:
    raw = json.loads((KB_DIR / "sources.json").read_text(encoding="utf-8"))["documents"]
    return {d["id"]: Source(**{**d, "check": tuple(d.get("check", []))}) for d in raw}


def source_for_url(url: str) -> Source | None:
    for s in sources().values():
        if s.url.rstrip("/") == url.rstrip("/"):
            return s
    return None


@lru_cache(maxsize=1)
def passages() -> list[Passage]:
    out: list[Passage] = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        sid = path.stem
        if sid not in sources():
            raise ValueError(f"{path.name} n'a pas d'entrée dans sources.json")
        parts = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)
        for k, part in enumerate(p for p in parts if p.strip()):
            heading, _, body = part.partition("\n")
            out.append(Passage(id=f"{sid}#{k + 1}", source_id=sid, heading=heading.strip(), text=" ".join(body.split())))
    return out


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.4, b: float = 0.7):
        self.docs = docs
        self.k1, self.b = k1, b
        self.avg = sum(map(len, docs)) / max(len(docs), 1)
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(d) for d in docs]

    def score(self, query: list[str], i: int) -> float:
        tf, length = self.tf[i], len(self.docs[i])
        s = 0.0
        for t in query:
            f = tf.get(t)
            if f:
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
        return s


@lru_cache(maxsize=1)
def _index() -> BM25:
    # Le titre du document et celui de la section comptent comme du texte du passage.
    return BM25([tokenize(f"{sources()[p.source_id].title} {sources()[p.source_id].country} {p.heading} {p.text}") for p in passages()])


def search(query: str, k: int = 4, min_score: float = 2.0) -> list[tuple[Passage, float]]:
    """Les k passages les plus pertinents. Sous `min_score`, on considère qu'aucun passage ne répond."""
    if courante() == "en":
        from .anglais import en_francais

        query = en_francais(query)
    words = tokenize(query)
    if not words:
        return []
    # Chaque terme cherché garde le mot de la question dont il vient (le mot lui-même ou un synonyme).
    origin: dict[str, str] = {}
    for w in words:
        for t in [w, *SYNONYMS.get(w, [])]:
            origin.setdefault(t, w)
    q = list(origin)
    idx = _index()
    # Un pays cité dans la question met en avant les documents de ce pays.
    qset = set(q)
    boosted = {sid for sid, s in sources().items() if set(tokenize(s.country)) and set(tokenize(s.country)) <= qset}

    def score(i: int) -> float:
        s = idx.score(q, i)
        return s * 1.6 if passages()[i].source_id in boosted else s

    def words_matched(i: int) -> int:
        tf = idx.tf[i]
        return len({origin[t] for t in q if t in tf})

    # Un passage ne répond que s'il partage au moins deux mots de la question (ou le seul mot posé).
    need = min(2, len(set(words)))
    scored = sorted(((score(i), i) for i in range(len(idx.docs))), reverse=True)
    return [(passages()[i], round(s, 2)) for s, i in scored if s >= min_score and words_matched(i) >= need][:k]
