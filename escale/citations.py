"""Citations : le modèle cite [S3] ; l'interface affiche [1], [2]… dans l'ordre d'apparition.

Le texte arrive par morceaux : un marqueur peut être coupé en deux (« [S » puis « 3] »).
`CitationStream` retient la fin du texte tant qu'un crochet n'est pas refermé.
"""

from __future__ import annotations

import re

MARKER = re.compile(r"\[\s*(S\d+(?:\s*[,;]\s*S\d+)*)\s*\]")
REF = re.compile(r"S\d+")
# Numéros écrits directement par le modèle ([1], [2, 3]) : ils ne renvoient à aucune source connue.
RAW = re.compile(r"[ \t]?\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]")


# Ligne de bibliographie écrite par le modèle : « [1] France-Visas… », « - [S2] … », « Source : … ».
SOURCE_LINE = re.compile(r"^\s*(?:[-*]\s*)?(?:\[\s*S?\d+\s*\]\s+\S|sources?\s*:\s*\S)", re.I)


class CitationStream:
    def __init__(self, known: set[str] | None = None):
        self.known = known  # références valides ; None = tout accepter (rempli au fil de l'eau)
        self.order: list[str] = []  # S3, S1… dans l'ordre de première citation
        self.invalid: list[str] = []
        self._buffer = ""
        self.raw = ""  # texte reçu du modèle, tel quel
        self.text = ""  # texte affiché, renuméroté

    def _replace(self, m: re.Match) -> str:
        out = []
        for ref in REF.findall(m.group(1)):
            if self.known is not None and ref not in self.known:
                if ref not in self.invalid:
                    self.invalid.append(ref)
                continue
            if ref not in self.order:
                self.order.append(ref)
            n = self.order.index(ref) + 1
            marker = f"[{n}]"
            if marker not in out:
                out.append(marker)
        return "".join(out)

    def feed(self, delta: str) -> str:
        """Ajoute un morceau et renvoie la partie qui peut déjà être affichée."""
        self.raw += delta
        self._buffer += delta
        cut = len(self._buffer)
        last_open = self._buffer.rfind("[")
        if last_open != -1 and "]" not in self._buffer[last_open:] and len(self._buffer) - last_open < 40:
            cut = last_open
        ready, self._buffer = self._buffer[:cut], self._buffer[cut:]
        out = self._process(ready)
        self.text += out
        return out

    def flush(self) -> str:
        rest, self._buffer = self._buffer, ""
        out = self._process(rest)
        self.text += out
        return out

    def _process(self, raw: str) -> str:
        for m in RAW.findall(raw):
            self.invalid.append(m.strip())
        return MARKER.sub(self._replace, RAW.sub("", raw))

    def finalize(self) -> str:
        """Retraite tout le texte sans la liste de sources que le modèle aurait écrite lui-même (l'interface l'affiche)."""
        kept = []
        for p in paragraphs(self.raw):
            lines = [ln for ln in p.splitlines() if not SOURCE_LINE.match(ln)]
            if lines and re.fullmatch(r"\**\s*sources?\s*:?\s*\**", lines[0].strip(), flags=re.I):
                lines = lines[1:]
            if lines:
                kept.append("\n".join(lines))
        self.order, self.invalid, self.text = [], [], ""
        self.text = self._process("\n\n".join(kept)).strip()
        return self.text


def strip_citations(text: str) -> str:
    """Retire les [1], [2]… d'une réponse précédente avant de la renvoyer au modèle."""
    return re.sub(r"\[\d+\]", "", text)


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def unsourced_paragraphs(text: str, min_len: int = 90) -> list[str]:
    """Paragraphes substantiels sans aucune citation (les questions de relance sont ignorées)."""
    out = []
    for p in paragraphs(text):
        if len(p) < min_len or p.rstrip().endswith("?"):
            continue
        if not re.search(r"\[\d+\]", p):
            out.append(p)
    return out
