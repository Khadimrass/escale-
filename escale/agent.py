"""Agent Escale : boucle Gemini avec appels d'outils, diffusée sous forme d'événements.

Événements produits (un dict par événement) :
  step     {id, label, status: running|done|error, summary?}
  widget   {kind: stamp|flight|budget|checklist|followups, data}
  text     {delta}                      morceau de réponse, citations déjà renumérotées
  final    {text, sources, stats}       réponse complète et sources citées, dans l'ordre
  error    {message}
"""

from __future__ import annotations

import asyncio
import os
import re
import time
from collections.abc import AsyncIterator
from datetime import date
from typing import Protocol

from google.genai import types

from . import tools
from .citations import CitationStream, strip_citations
from .langue import courante, t
from .travel import datastore as ds
from .travel.models import Profile

MAX_MODEL_TURNS = 7
TOOL_TIMEOUT = 100

SYSTEM_PROMPT = """Tu es Escale, un assistant de voyage qui vérifie les visas, les escales, les vols et le budget. Tu tutoies l'utilisateur et tu réponds en français, simplement.

Profil de l'utilisateur :
- Passeport : {passport_name} ({passport})
- Pays de résidence : {residence_name}
- Monnaie : {currency}
- Aéroport de départ habituel : {home}
- Date du jour : {today}

Règles :
1. N'affirme jamais une règle de visa, un prix ou un tarif de mémoire. Appelle d'abord les outils : verifier_trajet pour toute escale ou destination, chercher_documents pour lire les textes officiels, exigences_entree pour l'entrée dans un pays, chercher_vols pour les prix, estimer_budget pour le budget. N'écris rien avant d'avoir les résultats des outils.
2. Chaque phrase qui donne un fait se termine par la référence de sa source telle que les outils la donnent : la lettre S et un numéro entre crochets, par exemple [S1] ou [S1, S3]. N'écris jamais [1] ou [2], n'invente jamais de référence et n'écris pas de liste de sources à la fin : l'interface l'affiche elle-même.
3. Si aucun outil ni aucun document ne permet de répondre, dis-le franchement en commençant par « Je n'ai pas de source officielle pour répondre à ça. », puis indique qui peut répondre (ambassade, consulat, compagnie aérienne). Ne devine pas.
4. Si la question ne concerne pas le voyage (visa, transit, vols, budget, formalités), réponds en une phrase que tu ne traites que les questions de voyage.
5. Commence par la réponse directe : « **Oui.** » ou « **Non.** » seulement pour une question fermée, sinon le chiffre demandé ou la conclusion en une phrase. Explique ensuite en 2 à 4 courts paragraphes. Pas de titres. Les montants gardent leur devise. Ne recopie pas dans le texte le détail des cartes affichées par les outils (vol, budget, liste à cocher) : résume-les en une phrase.
6. Le profil (passeport, résidence) s'applique toujours, même s'il n'est pas répété dans la question. Une ville vaut son aéroport principal (Paris = CDG). Pour une question d'escale sans destination finale, appelle verifier_trajet avec l'escale et sans destination.
7. Pour préparer un voyage : cherche un aller-retour (date_retour = date_aller + la durée du séjour ; si aucune date n'est donnée, prends une semaine dans 4 à 6 semaines ; une seule recherche), vérifie l'entrée dans le pays, calcule le budget avec le prix du vol le moins cher sans visa de transit, puis appelle liste_avant_depart.
8. Quand un visa de transit est exigé, propose de vérifier d'autres escales avec proposer_suivis (2 ou 3 questions courtes, ex. « Vérifier une escale à Addis-Abeba »).
9. Un document d'un pays ne dit rien des autres pays : n'étends jamais une règle d'un pays à un autre.
10. N'ajoute aucune condition, aucun chiffre, aucune exception et aucun organisme qui ne figure pas dans les résultats d'outils. Lis tous les passages renvoyés par chercher_documents avant de conclure qu'aucune source ne répond."""

SYSTEM_PROMPT_EN = """You are Escale, a travel assistant that checks visas, layovers, flights and budget. You answer in plain British English, speaking to the user as "you".

User profile:
- Passport: {passport_name} ({passport})
- Country of residence: {residence_name}
- Currency: {currency}
- Usual departure airport: {home}
- Today's date: {today}

Rules:
1. Never state a visa rule, a price or a fee from memory. Call the tools first: verifier_trajet for any layover or destination, chercher_documents to read the official texts, exigences_entree for entry into a country, chercher_vols for prices, estimer_budget for the budget. Write nothing before you have the tool results.
2. Every sentence that gives a fact ends with the reference of its source exactly as the tools give it: the letter S and a number in square brackets, for example [S1] or [S1, S3]. Never write [1] or [2], never invent a reference and do not write a list of sources at the end: the interface shows it.
3. If no tool and no document can answer, say so plainly, starting with "I have no official source to answer that.", then say who can answer (embassy, consulate, airline). Do not guess.
4. If the question is not about travel (visa, transit, flights, budget, formalities), answer in one sentence that you only handle travel questions.
5. Start with the direct answer: "**Yes.**" or "**No.**" only for a yes/no question, otherwise the figure asked for or the conclusion in one sentence. Then explain in 2 to 4 short paragraphs. No headings. Amounts keep their currency. Do not copy the details of the cards shown by the tools (flight, budget, checklist) into the text: sum them up in one sentence.
6. The profile (passport, residence) always applies, even if the question does not repeat it. A city means its main airport (Paris = CDG). For a layover question without a final destination, call verifier_trajet with the layover and no destination.
7. To prepare a trip: search for a return flight (date_retour = date_aller + length of stay; if no date is given, take a week 4 to 6 weeks from now; a single search), check entry into the country, work out the budget with the price of the cheapest flight without a transit visa, then call liste_avant_depart.
8. When a transit visa is required, suggest checking other layovers with proposer_suivis (2 or 3 short questions, e.g. "Check a layover in Addis Ababa").
9. A document about one country says nothing about others: never extend a rule from one country to another.
10. Add no condition, figure, exception or organisation that is not in the tool results. Read every passage returned by chercher_documents before concluding that no source answers.
11. Everything the user will read is in English, including the questions of proposer_suivis, the steps of liste_avant_depart and the question of chercher_documents. The passages of the documents are in French: give their meaning in English, without quoting the French. The airport transit visa is written ATV, not VTA."""

FOLLOWUPS_DECLARATION = {
    "name": "proposer_suivis",
    "description": "Affiche 2 ou 3 questions de suivi que l'utilisateur peut poser en un clic.",
    "parameters": {
        "type": "object",
        "properties": {"questions": {"type": "array", "items": {"type": "string"}}},
        "required": ["questions"],
    },
}


class LLM(Protocol):
    def stream(self, contents: list[types.Content], system: str) -> AsyncIterator[types.Part]: ...


class LLMError(Exception):
    pass


def declarations() -> list[types.FunctionDeclaration]:
    return [
        types.FunctionDeclaration(name=d["name"], description=d["description"], parameters_json_schema=d["parameters"])
        for d in [*tools.DECLARATIONS, FOLLOWUPS_DECLARATION]
    ]


_DISCOVERED: list[str] | None = None
_EXCLUDED = ("image", "tts", "audio", "live", "embedding", "thinking", "exp", "robotics", "computer", "learnlm", "8b")


def rank_models(names: list[str]) -> list[str]:
    """Garde les modèles Flash texte et les classe : stables avant préversions, Flash-Lite d'abord, plus récent d'abord.

    Mesuré sur le banc d'évaluation : Flash-Lite répond en quelques secondes avec les mêmes réponses justes,
    alors que les modèles Flash complets, plus demandés, mettent souvent plus d'une minute avec l'offre gratuite.
    """
    import re

    def version(n: str) -> float:
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        return float(m.group(1)) if m else 0.0

    flash = [n for n in names if "flash" in n and n.startswith("gemini-") and not any(x in n for x in _EXCLUDED)]
    return sorted(set(flash), key=lambda n: ("preview" in n, "lite" not in n, "latest" in n, -version(n), len(n), n))


class GeminiLLM:
    """Client Gemini ; bascule sur un modèle plus léger si le premier est saturé ou indisponible."""

    def __init__(self, api_key: str | None = None, models: list[str] | None = None):
        from google import genai

        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise LLMError(
                t(
                    "La clé Gemini n'est pas configurée sur le serveur (GEMINI_API_KEY).",
                    "The Gemini key is not set up on the server (GEMINI_API_KEY).",
                )
            )
        self.client = genai.Client(api_key=key)
        env_models = [m.strip() for m in os.environ.get("GEMINI_MODELS", "").split(",") if m.strip()]
        self.models = models or env_models or []
        self.config_tools = [types.Tool(function_declarations=declarations())]
        self.used_models: set[str] = set()

    async def _discover(self) -> list[str]:
        """Les modèles Flash disponibles pour cette clé, le plus adapté d'abord (liste gardée en mémoire)."""
        global _DISCOVERED
        if _DISCOVERED is None:
            names = []
            async for m in await self.client.aio.models.list():
                actions = m.supported_actions or []
                if "generateContent" in actions and m.name:
                    names.append(m.name.removeprefix("models/"))
            _DISCOVERED = rank_models(names)
        return _DISCOVERED

    def _promote(self, model: str) -> None:
        """Le modèle qui vient de répondre passe en tête, ici et pour les questions suivantes (quota épuisé ou saturation des autres)."""
        global _DISCOVERED
        if self.models and self.models[0] != model and model in self.models:
            self.models.remove(model)
            self.models.insert(0, model)
            if _DISCOVERED and model in _DISCOVERED:
                _DISCOVERED = [model] + [m for m in _DISCOVERED if m != model]

    async def stream(self, contents, system):
        from google.genai import errors

        if not self.models:
            try:
                self.models = (await self._discover())[:6]
            except errors.APIError as e:
                raise LLMError(
                    t(f"Impossible de lister les modèles Gemini ({e.code}).", f"The Gemini models could not be listed ({e.code}).")
                ) from e
            if not self.models:
                raise LLMError(
                    t("Aucun modèle Gemini Flash n'est disponible pour cette clé.", "No Gemini Flash model is available for this key.")
                )
        last_error: Exception | None = None
        attempts = [m for m in self.models for _ in range(2)]  # chaque modèle : un essai puis un nouvel essai après une pause
        for i, model in enumerate(attempts):
            if not model:
                continue
            if i and attempts[i - 1] == model:
                await asyncio.sleep(4)
            # Réflexion réduite : les outils font le travail de vérification, la latence compte dans une conversation.
            thinking = types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW) if model.startswith("gemini-3") else None
            config = types.GenerateContentConfig(
                system_instruction=system,
                tools=self.config_tools,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                thinking_config=thinking,
            )
            yielded = False
            try:
                stream = await self.client.aio.models.generate_content_stream(model=model, contents=contents, config=config)
                async for chunk in stream:
                    for cand in chunk.candidates or []:
                        for part in (cand.content.parts if cand.content else None) or []:
                            yielded = True
                            self.used_models.add(model)
                            yield part
                self._promote(model)
                return
            except errors.APIError as e:
                last_error = e
                retryable = e.code in (404, 429, 500, 503)
                if yielded or not retryable or i == len(attempts) - 1:
                    break
                if e.code == 404 and i + 1 < len(attempts) and attempts[i + 1] == model:
                    attempts[i + 1] = ""  # modèle introuvable : inutile de réessayer

        if isinstance(last_error, errors.APIError) and last_error.code == 429:
            raise LLMError(
                t(
                    "Le quota gratuit de Gemini est atteint pour le moment. Réessaie dans une minute.",
                    "Gemini's free quota is used up for now. Try again in a minute.",
                )
            ) from last_error
        detail = getattr(last_error, "message", None) or str(last_error)
        if isinstance(last_error, errors.APIError) and last_error.code in (400, 401, 403) and "API key" in (detail or ""):
            raise LLMError(
                t(
                    "La clé Gemini configurée sur le serveur est refusée par Google.",
                    "The Gemini key set up on the server is refused by Google.",
                )
            ) from last_error
        code = getattr(last_error, "code", "?")
        raise LLMError(
            t(f"Gemini n'a pas pu répondre ({code} : {detail[:200]}).", f"Gemini could not answer ({code}: {detail[:200]}).")
        ) from last_error


def system_prompt(profile: Profile, currency: str, home: str) -> str:
    return t(SYSTEM_PROMPT, SYSTEM_PROMPT_EN).format(
        passport_name=ds.country_name(profile.passport),
        passport=profile.passport,
        residence_name=ds.country_name(profile.residence) if profile.residence else t("non indiqué", "not given"),
        currency=currency,
        home=f"{ds.airport(home)['city']} ({home})" if ds.airport(home) else home,
        today=date.today().isoformat(),
    )


def history_contents(history: list[dict]) -> list[types.Content]:
    """Messages précédents (texte seul, sans les anciennes citations), limités aux 6 derniers."""
    out = []
    for m in history[-6:]:
        text = strip_citations(m.get("text", "")).strip()
        if text:
            out.append(types.Content(role="user" if m.get("role") == "user" else "model", parts=[types.Part.from_text(text=text)]))
    return out


def _amount(value: float, currency: str) -> str:
    n = f"{value:,.0f}"
    return f"{n if courante() == 'en' else n.replace(',', ' ')} {currency}"


def _summary(name: str, result: dict) -> str:
    if name == "verifier_trajet":
        return result.get("verdict", "")
    if name == "chercher_documents":
        n = len(result.get("passages", []))
        s = "s" if n > 1 else ""
        return (
            t(f"{n} passage{s} trouvé{s}", f"{n} passage{s} found")
            if n
            else t("Aucun document ne traite de ce point", "No document covers this point")
        )
    if name == "chercher_vols":
        c = result.get("cheapest_without_transit_visa") or result.get("cheapest")
        return t("Le moins cher : ", "Cheapest: ") + _amount(c["price"], c["currency"]) if c else t("Aucun vol trouvé", "No flight found")
    if name == "estimer_budget":
        return t("Total : ", "Total: ") + _amount(result["total_target"], result["currency"])
    if name == "exigences_entree":
        return result.get("detail", "")
    if name == "liste_avant_depart":
        return f"{len(result.get('items', []))} " + t("étapes", "steps")
    return ""


def drop_trailing_list(text: str) -> str:
    """La liste à cocher est déjà affichée en carte : on retire sa copie en fin de réponse."""
    paras = text.split("\n\n")
    while len(paras) > 1 and all(re.match(r"^\s*(?:[-*•]|\d+[.)])\s+", ln) for ln in paras[-1].splitlines() if ln.strip()):
        paras.pop()
    return "\n\n".join(paras).strip()


async def run(
    question: str,
    profile: Profile,
    currency: str = "TRY",
    home: str | None = None,
    history: list[dict] | None = None,
    llm: LLM | None = None,
) -> AsyncIterator[dict]:
    started = time.monotonic()
    reg = tools.SourceRegistry()
    home = tools.home_airport(profile, home)
    system = system_prompt(profile, currency, home)
    contents = history_contents(history or []) + [types.Content(role="user", parts=[types.Part.from_text(text=question)])]
    cites = CitationStream()
    tool_calls = 0
    step_no = 0
    checklist_shown = False

    try:
        llm = llm or GeminiLLM()
        for _ in range(MAX_MODEL_TURNS):
            # Si Gemini échoue en cours de route avant d'avoir écrit quoi que ce soit, on refait le tour une fois.
            for attempt in range(2):
                model_parts: list[types.Part] = []
                calls: list[types.FunctionCall] = []
                emitted = False
                try:
                    async for part in llm.stream(contents, system):
                        model_parts.append(part)
                        if part.function_call:
                            calls.append(part.function_call)
                        elif part.text and not part.thought:
                            cites.known = set(reg.items)
                            delta = cites.feed(part.text)
                            if delta:
                                emitted = True
                                yield {"type": "text", "delta": delta}
                    break
                except LLMError:
                    if emitted or attempt == 1:
                        raise
                    await asyncio.sleep(3)
            if not model_parts:
                break
            contents.append(types.Content(role="model", parts=model_parts))
            if not calls:
                break

            responses = []
            for call in calls:
                step_no += 1
                tool_calls += 1
                sid = f"t{step_no}"
                args = dict(call.args or {})
                if call.name == "proposer_suivis":
                    questions = [q for q in args.get("questions", []) if isinstance(q, str) and q.strip()][:3]
                    yield {"type": "widget", "kind": "followups", "data": {"questions": questions}}
                    responses.append(types.Part.from_function_response(name=call.name, response={"result": t("affiché", "shown")}))
                    continue
                yield {"type": "step", "id": sid, "label": tools.step_label(call.name, args, profile), "status": "running"}
                try:
                    result = await asyncio.wait_for(
                        tools.run_tool(
                            call.name,
                            {k: v for k, v in args.items() if k != "question" or call.name != "estimer_budget"},
                            profile,
                            currency,
                            reg,
                            question,
                        ),
                        TOOL_TIMEOUT,
                    )
                    widget = result.pop("_widget", None)
                    checklist_shown = checklist_shown or bool(widget and widget["kind"] == "checklist")
                    if widget:
                        yield {"type": "widget", **widget}
                    yield {"type": "step", "id": sid, "status": "done", "summary": _summary(call.name, result)}
                    payload = {"result": result}
                except (tools.ToolError, TypeError, ValueError) as e:
                    msg = (
                        str(e)
                        if isinstance(e, tools.ToolError)
                        else t(f"Paramètres invalides pour {call.name}.", f"Invalid parameters for {call.name}.")
                    )
                    yield {"type": "step", "id": sid, "status": "error", "summary": msg}
                    payload = {"error": msg}
                except TimeoutError:
                    msg = t("Le service n'a pas répondu à temps.", "The service did not answer in time.")
                    yield {"type": "step", "id": sid, "status": "error", "summary": msg}
                    payload = {"error": msg}
                responses.append(types.Part.from_function_response(name=call.name, response=payload))
            contents.append(types.Content(role="user", parts=responses))
        else:
            yield {
                "type": "text",
                "delta": cites.feed(
                    "\n\n"
                    + t(
                        "Je me suis arrêté là : la question demandait trop d'étapes.",
                        "I stopped there: the question needed too many steps.",
                    )
                ),
            }

        rest = cites.flush()
        if rest:
            yield {"type": "text", "delta": rest}
        cites.finalize()
        if checklist_shown:
            cites.text = drop_trailing_list(cites.text)
        if not cites.text.strip():
            empty = t(
                "Je n'ai pas pu formuler de réponse. Reformule ta question ou réessaie.",
                "I could not write an answer. Rephrase your question or try again.",
            )
            cites.text = empty
            yield {"type": "text", "delta": empty}
        sources = [{"n": i + 1, "ref": r, **reg.items[r]} for i, r in enumerate(cites.order)]
        yield {
            "type": "final",
            "text": cites.text.strip(),
            "sources": sources,
            "stats": {
                "tool_calls": tool_calls,
                "invalid_citations": cites.invalid,
                "available_sources": len(reg.items),
                "seconds": round(time.monotonic() - started, 1),
            },
        }
    except LLMError as e:
        yield {"type": "error", "message": str(e)}
