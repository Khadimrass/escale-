# Escale : assistant IA de voyage

**Français** | [English](README.en.md)

Escale répond aux questions de voyage d'un passeport « difficile » : faut-il un visa de transit pour cette escale, combien coûte le visa du pays d'arrivée, quel est le vol le moins cher **sans** visa de transit, combien coûtera le voyage. Chaque réponse cite ses sources officielles. Sans source, l'assistant le dit au lieu d'inventer.

Le projet est né d'un cas réel : un passeport sénégalais, un titre de séjour turc, et un voyage Istanbul → Antananarivo. L'escale à Paris ou à Amsterdam exige un visa de transit. L'escale à Addis-Abeba n'en exige pas.

**En ligne, en français et en anglais : https://escale-yyz2.onrender.com** (offre gratuite de Render : le premier chargement peut prendre une minute.)

![Une semaine à Madagascar : vol sans visa de transit, budget et liste avant le départ](docs/plan.png)

Les captures montrent de vraies réponses du site en ligne (Gemini 3.5 Flash-Lite, prix Google Flights du 11 décembre 2026).

| Escale à Paris | Sources et évaluation | Sur téléphone |
|---|---|---|
| ![Visa de transit exigé à Paris pour un passeport sénégalais](docs/conversation.png) | ![Documents officiels, leur état et les scores de l'évaluation](docs/sources.png) | ![Version mobile](docs/mobile.png) |

## Ce que fait l'assistant

- **Agent Gemini avec appels d'outils.** Le modèle ne répond pas de mémoire. Il appelle des outils, lit leurs résultats et cite les références qu'ils renvoient.
- **Moteur de règles de transit.** Il est repris de [PassportSafe](https://github.com/Khadimrass/passportsafe) et couvre :
  - la liste commune UE et les listes nationales (France, Pays-Bas, Allemagne, Espagne, Belgique…) ;
  - les dispenses (visa Schengen, titres de séjour…) et les aéroports allemands sans zone de transit.
- **RAG sur des documents officiels.** Les textes sont découpés en passages et la recherche se fait en BM25, avec synonymes et mise en avant du pays cité. On y trouve :
  - le Code des visas de l'UE ;
  - France-Visas ;
  - NetherlandsWorldwide ;
  - l'Auswärtiges Amt ;
  - le ministère espagnol des Affaires étrangères ;
  - les tarifs de l'e-visa malgache ;
  - Ethiopian Airlines.
- **Vols réels.** Les prix viennent de Google Flights via SerpApi. Chaque offre passe par le moteur de règles, puis l'assistant propose la moins chère dont aucune escale n'exige de visa de transit.
- **Budget.** Il additionne le vol, le visa, les jours sur place et une marge, et le convertit dans la monnaie de l'utilisateur au taux BCE du jour.
- **Citations vérifiées.** Le modèle cite `[S3]` et le serveur renumérote en `[1]`, `[2]`… dans l'ordre d'apparition. Une référence inventée est retirée et comptée comme une faute.
- **Évaluation automatique.** Des questions dont la bonne réponse est connue mesurent trois choses :
  - les réponses justes ;
  - les réponses sourcées ;
  - les refus justifiés.
- **Sources surveillées.** Chaque semaine, un workflow relit les pages officielles. Si une phrase clé disparaît, le document passe « à relire ».

## Deux langues

- Chaque texte est écrit en français et en anglais côte à côte, là où il sert (`t("français", "English")`), sur le site comme sur le serveur. L'API répond en anglais avec `?langue=en`.
- Les règles de transit ne sont écrites qu'une fois : en anglais, seuls leurs textes sont remplacés (`rules/en.json`). Les tests vérifient que les deux langues donnent les mêmes décisions.
- Les passages officiels restent en français. Une question en anglais est traduite mot à mot avant la recherche (`kb/anglais.py`), puis Gemini répond en anglais.
- L'évaluation automatique pose ses questions en français : elle ne mesure pas encore les réponses en anglais.

## Architecture

```mermaid
flowchart LR
    UI[React · TypeScript<br/>conversation en flux] -- POST /api/chat --> API[FastAPI<br/>flux SSE]
    API --> AG[Agent<br/>boucle Gemini]
    AG <--> G[(Gemini<br/>appels d'outils)]
    AG --> T1[verifier_trajet<br/>moteur de règles]
    AG --> T2[chercher_documents<br/>RAG BM25]
    AG --> T3[chercher_vols<br/>SerpApi]
    AG --> T4[estimer_budget<br/>taux BCE]
    T2 --> KB[(kb/docs<br/>passages officiels)]
    T1 --> R[(rules<br/>listes de VTA)]
```

Le flux envoie des événements au fil de l'eau :

| Événement | Contenu |
|---|---|
| `step` | une vérification en cours ou terminée, affichée dans « Ce que j'ai vérifié » |
| `widget` | un tampon de visa, une carte de vol, un budget, une liste à cocher ou des questions de suivi |
| `text` | un morceau de réponse, avec ses citations déjà renumérotées |
| `final` | la réponse complète et ses sources |

## Lancer en local

```bash
# API (Python 3.12)
pip install -e ".[dev]"
export GEMINI_API_KEY=...        # clé gratuite : https://aistudio.google.com/apikey
export SERPAPI_API_KEY=...       # facultatif : sans clé, un exemple réel de vols Istanbul → Antananarivo
uvicorn escale.api:app --reload

# Site (Node 22)
cd frontend && npm install && npm run dev
```

Variables utiles :

| Variable | Rôle |
|---|---|
| `GEMINI_MODELS` | modèles à essayer dans l'ordre ; par défaut, les modèles Flash disponibles pour la clé, Flash-Lite en premier (le plus rapide sur l'offre gratuite) |
| `CHAT_RATE_LIMIT` | questions par adresse IP et par tranche de 10 minutes (15 par défaut) |

## Tests et évaluation

```bash
pytest -q && ruff check .                                  # API : outils, RAG, citations, agent (modèle simulé), routes
cd frontend && npm run lint && npm run typecheck && npm test
GEMINI_API_KEY=... python -m eval.run                      # pose les questions de eval/questions.json au vrai modèle
```

Les tests de l'agent n'appellent pas Gemini. Un faux modèle rejoue des tours écrits à l'avance (appels d'outils puis texte), ce qui permet de vérifier la boucle, les erreurs d'outils et les citations.

Le workflow **Évaluation** lance le banc de questions avec le secret `GEMINI_API_KEY` du dépôt, puis publie `eval/results.json`. La page « Sources officielles » affiche ces scores.

## Ajouter une source

1. Ajouter le document dans `escale/kb/sources.json`, avec son URL, sa date de lecture et ses phrases clés à surveiller, et son titre anglais dans `sources.en.json`.
2. Écrire ses passages dans `escale/kb/docs/<id>.md`, une section `## …` par passage.
3. Si c'est une règle de transit, la reporter dans `escale/travel/rules/transit_rules.json`, et traduire son texte dans `en.json` (un test le vérifie).

## Déploiement

Le `Dockerfile` construit le site React, puis le sert avec l'API dans une seule image (Render, offre gratuite). Les clés `GEMINI_API_KEY` et `SERPAPI_API_KEY` se mettent dans les variables d'environnement du service, jamais dans le code.

## Limites

Escale aide à préparer un voyage. Il ne remplace ni l'ambassade ni la compagnie aérienne. Les règles changent : la date de lecture de chaque source est affichée, et le moteur signale « à vérifier » ou « probablement requis » quand les sources se contredisent. C'est le cas pour la liste espagnole.
