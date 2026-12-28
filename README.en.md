# Escale: an AI travel assistant

[Français](README.md) | **English**

Escale answers the travel questions of a "difficult" passport: do I need a transit visa for this layover, how much is the visa for my destination, what is the cheapest flight **without** a transit visa, how much will the trip cost. Every answer cites its official sources. Without a source, the assistant says so instead of making something up.

The project comes from a real case: a Senegalese passport, a Turkish residence permit, and a trip from Istanbul to Antananarivo. A layover in Paris or Amsterdam requires a transit visa. A layover in Addis Ababa does not.

**Online, in English and in French: https://escale-yyz2.onrender.com/?lang=en** (Render free plan: the first load can take a minute.)

![A week in Madagascar: a flight without a transit visa, the budget and a checklist](docs/plan.png)

The screenshots show the French version, with real answers from the live site (Gemini 3.5 Flash-Lite, Google Flights prices of 11 December 2026).

## What the assistant does

- **A Gemini agent with tool calls.** The model does not answer from memory. It calls tools, reads their results and cites the references they return.
- **A transit rules engine**, taken from [PassportSafe](https://github.com/Khadimrass/passportsafe). It covers the EU common list, the national lists (France, Netherlands, Germany, Spain, Belgium…), the exemptions (Schengen visa, residence permits…) and the German airports without a transit area.
- **RAG on official documents.** The texts are cut into passages and searched with BM25, with synonyms and a boost for the country mentioned: EU Visa Code, France-Visas, NetherlandsWorldwide, Auswärtiges Amt, Spanish Ministry of Foreign Affairs, Madagascar e-visa fees, Ethiopian Airlines.
- **Real flights.** Prices come from Google Flights through SerpApi. Each offer goes through the rules engine, then the assistant suggests the cheapest one whose layovers require no transit visa.
- **Budget.** It adds up the flight, the visa, the days on the ground and a margin, and converts the total to the user's currency at the ECB rate of the day.
- **Checked citations.** The model cites `[S3]` and the server renumbers as `[1]`, `[2]`… in order of appearance. An invented reference is removed and counted as a mistake.
- **Automatic evaluation.** Questions whose right answer is known measure right answers, sourced answers and justified refusals.
- **Watched sources.** Every week, a workflow rereads the official pages. If a key sentence disappears, the document is marked "To reread".

## Two languages

- Each text is written in French and in English side by side, in the code that uses it (`t("français", "English")`), on the site as on the server. The API answers in English with `?langue=en`.
- Transit rules are written only once: in English, only their texts are replaced (`rules/en.json`). Tests check that both languages give the same decisions.
- The official passages stay in French. A question in English is translated word by word before the search (`kb/anglais.py`), then Gemini answers in English.
- The automatic evaluation asks its questions in French: it does not measure the English answers yet.

## Architecture

```mermaid
flowchart LR
    UI[React · TypeScript<br/>streamed conversation] -- POST /api/chat --> API[FastAPI<br/>SSE stream]
    API --> AG[Agent<br/>Gemini loop]
    AG <--> G[(Gemini<br/>tool calls)]
    AG --> T1[verifier_trajet<br/>rules engine]
    AG --> T2[chercher_documents<br/>BM25 RAG]
    AG --> T3[chercher_vols<br/>SerpApi]
    AG --> T4[estimer_budget<br/>ECB rates]
    T2 --> KB[(kb/docs<br/>official passages)]
    T1 --> R[(rules<br/>transit visa lists)]
```

## Run it locally

```bash
# API (Python 3.12)
pip install -e ".[dev]"
export GEMINI_API_KEY=...        # free key: https://aistudio.google.com/apikey
export SERPAPI_API_KEY=...       # optional: without a key, a real example of flights Istanbul → Antananarivo
uvicorn escale.api:app --reload

# Site (Node 22)
cd frontend && npm install && npm run dev
```

## Tests and evaluation

```bash
pytest -q && ruff check .                                  # tools, RAG, citations, agent (simulated model), routes, both languages
cd frontend && npm run lint && npm run typecheck && npm test
GEMINI_API_KEY=... python -m eval.run                      # asks the real model the questions of eval/questions.json
```

The agent's tests do not call Gemini. A fake model replays turns written in advance (tool calls, then text), which checks the loop, tool errors and citations.

## Limits

Escale helps you prepare a trip. It replaces neither the embassy nor the airline. Rules change: the reading date of each source is shown, and the engine says "to check" or "probably required" when sources contradict each other. This is the case for the Spanish list.
