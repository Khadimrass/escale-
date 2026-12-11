"""Faux modèle : rejoue des tours écrits à l'avance (texte et appels d'outils)."""

from google.genai import types


def call(name, **args):
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


def text(t):
    return types.Part.from_text(text=t)


class FakeLLM:
    def __init__(self, turns):
        self.turns = list(turns)
        self.seen = []  # contenus reçus à chaque tour

    async def stream(self, contents, system):
        self.seen.append(list(contents))
        for part in self.turns.pop(0):
            yield part
