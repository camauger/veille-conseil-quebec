# Veille Conseil Québec

> Plateforme civique de suivi des décisions du conseil municipal de la Ville de Québec, à destination des journalistes, militants, chercheurs et organismes communautaires.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Statut: alpha](https://img.shields.io/badge/statut-alpha-orange.svg)]()

---

## Pourquoi ce projet

Le conseil municipal de Québec adopte chaque mois des dizaines de décisions sur le logement, le climat, la mobilité, la fiscalité et la gouvernance. Toutes ces décisions sont publiques, mais elles sont diffusées sous forme de PDF de plusieurs centaines de pages, sans recherche transverse, sans suivi par conseiller, sans alertes.

Concrètement, cela veut dire que :

- Un journaliste local ne peut pas lire chaque ordre du jour et chaque procès-verbal en entier.
- Un OBNL en logement ne peut pas être averti quand une motion touche son dossier.
- Un chercheur en science politique ne peut pas reconstituer le profil de vote d'un conseiller sur les enjeux climatiques.
- Une citoyenne organisée ne peut pas suivre un dossier précis (tramway, réfection de tel parc, règlement de zonage de tel quartier) au fil des séances.

Ce projet rend ces données accessibles, indexées, et notifiables.

## Pour qui

- **Journalistes** locaux et nationaux qui couvrent Québec.
- **Organismes communautaires** avec dossiers municipaux actifs (logement, transport actif, accessibilité, environnement, équité).
- **Chercheurs et chercheuses** en science politique, urbanisme, administration municipale.
- **Conseillers et conseillères municipales** d'opposition, et leurs équipes de recherche.
- **Citoyens et citoyennes engagées** sur un dossier précis.

Pas une application grand public — un outil de travail pour utilisateurs informés.

## Statut du projet

**Alpha — sprint 1 en cours.**

| Composante | Statut |
|---|---|
| Téléchargeur de sommaires décisionnels | 🟢 v0.1 (rate limit + retries) |
| Parseur PDF (sommaires) | 🟡 v0.1 heuristique GPD1101R |
| Stockage SQLite | 🟡 v0.1 (table `sommaire`, upsert) |
| Classification thématique | ⬜ Sprint 2 |
| API de recherche | ⬜ Sprint 2 |
| Frontend de consultation | ⬜ Sprint 2 |
| Parseur de procès-verbaux (votes) | ⬜ Sprint 3 |
| Alertes courriel et flux RSS | ⬜ Sprint 3 |

Voir [`docs/cadrage.md`](docs/cadrage.md) pour le plan détaillé.

## Stack technique

Choix dictés par la pérennité, la simplicité de maintenance solo, et l'absence de dépendance lourde :

- **Python 3.11+**, type hints stricts, `pathlib`, `dataclasses`, docstrings Google.
- **`httpx`** pour le téléchargement HTTP avec respect des règles de politesse (rate limiting, User-Agent identifiable).
- **`pdfplumber`** pour l'extraction du texte des sommaires décisionnels (PDF natifs structurés, aucun OCR requis).
- **`pydantic`** pour la validation des données extraites.
- **`sqlmodel`** pour la persistance — SQLite en phase 1 et 2, migration vers PostgreSQL si scaling.
- **`typer`** pour l'interface en ligne de commande.
- **`pytest`**, **`ruff`**, **`mypy`** pour les tests, le linting et la vérification de types.
- Pour le futur frontend : **HTML / CSS / JavaScript vanilla**. Aucun framework lourd.

## Source des données

| Source | URL | Fraîcheur | Format |
|---|---|---|---|
| Sommaires décisionnels GPD | `gpddocs.ville.quebec.qc.ca` | Quasi temps réel | PDF natif, gabarit `GPD1101R` |
| Procès-verbaux du conseil | Site Ville de Québec | ~2 semaines après séance | PDF |
| Ordres du jour | Site Ville de Québec | ~72 h avant séance | PDF |
| Districts électoraux | Données Québec | Annuelle | GeoJSON / Shapefile |

Les données restent la propriété de la Ville de Québec ; ce projet en fournit une représentation structurée et indexée à des fins de transparence démocratique.

## Considérations éthiques

Le portail de recherche `decisions.ville.quebec.qc.ca` interdit le crawling automatisé via `robots.txt`. **Cette plateforme respecte cette restriction.** Les PDFs eux-mêmes, sur `gpddocs.ville.quebec.qc.ca`, sont téléchargés avec une fréquence d'au plus une requête par seconde et un User-Agent qui identifie clairement le projet et un contact.

Trois principes sont non négociables :

1. **Identification transparente** des requêtes (User-Agent, courriel de contact).
2. **Politesse** dans le rythme des requêtes (rate limiting, retry exponentiel, pas de parallélisme agressif).
3. **Dialogue** avec le Service du greffe de la Ville (`SuiviConseils@ville.quebec.qc.ca`) avant tout déploiement à grande échelle.

Le projet vise une coexistence durable avec l'administration municipale, pas un bras de fer.

## Installation

### Prérequis

- Python 3.11 ou plus récent.
- Git.
- Environ 1 Go d'espace disque pour l'archive locale des PDFs (estimation pour les sommaires d'une année complète).

### Installation locale

```bash
git clone https://github.com/camauger/veille-conseil-quebec.git
cd veille-conseil-quebec

# Création de l'environnement virtuel
python3 -m venv .venv
source .venv/bin/activate    # Linux / macOS
# .venv\Scripts\activate     # Windows

# Installation en mode développement
pip install -e ".[dev]"
```

Pour un User-Agent conforme aux bonnes pratiques du projet, définir avant tout téléchargement HTTP réel :

`VEILLE_CONSEIL_CONTACT` — adresse courriel ou identifiant de contact inclus dans l’en-tête HTTP (voir `veille_conseil.downloader`). Modèle de variables : [`.env.example`](.env.example) ; vous pouvez copier vers `.env` et charger avec votre outil habituel (`export`, direnv, etc.). Si la variable est absente ou vide, un **avertissement** est émis à la création du téléchargeur.

## Utilisation

### Télécharger un sommaire identifié

```bash
veille-conseil download --service AP --annee 2024 --numero 245
# → archive_gpd/2024/AP/AP2024-245.pdf
```

### Parser un sommaire local en données structurées

```bash
veille-conseil parse archive_gpd/2024/AP/AP2024-245.pdf --output json
```

### Télécharger, parser et enregistrer en SQLite

```bash
veille-conseil ingest --service AP --annee 2024 --numero 245 --db data/veille.db
```

### Lancer la suite de tests

```bash
pytest
```

## Structure du projet

```
veille-conseil-quebec/
├── README.md
├── LICENSE                       # MIT pour le code
├── DATA-LICENSE                  # CC-BY 4.0 pour les données dérivées
├── pyproject.toml
├── .gitignore
├── .python-version
├── .env.example                  # Modèle VEILLE_CONSEIL_CONTACT
├── .github/workflows/ci.yml      # Intégration continue (Ruff, Mypy, Pytest)
├── docs/
│   ├── ROADMAP.md                # Feuille de route (phases 0–4)
│   ├── strategie-ingestion.md    # Stratégie des listes d'IDs (Phase 1.1)
│   ├── cadrage.md                # Plan stratégique en 3 sprints
│   ├── architecture.md           # Schéma technique détaillé
│   ├── codes-services.md         # Liste des codes (AP, GT, CE, etc.)
│   ├── ethique.md                # Position du projet sur robots.txt, etc.
│   └── greffe-outreach.md        # Checklist + modèle courriel greffe
├── src/
│   └── veille_conseil/
│       ├── __init__.py
│       ├── models.py             # Schémas Pydantic
│       ├── errors.py             # Exceptions métier (ex. ParseError)
│       ├── downloader.py         # Téléchargement des PDF
│       ├── parser.py             # Extraction des champs structurés
│       ├── parser_pv.py          # Parseur des procès-verbaux (sprint 3)
│       ├── storage.py            # Persistance SQLite
│       ├── classifier.py         # Classification thématique (sprint 2)
│       ├── api.py                # API FastAPI (sprint 2)
│       └── cli.py                # Interface en ligne de commande
├── tests/
│   ├── __init__.py
│   ├── fixtures/                 # PDFs d'exemple pour tests
│   ├── test_downloader.py
│   ├── test_parser.py
│   ├── test_storage.py
│   └── test_models.py
├── frontend/                     # Sprint 2 — HTML/CSS/JS vanilla
│   ├── index.html
│   ├── style.css
│   └── app.js
├── archive_gpd/                  # PDFs téléchargés (gitignored)
└── data/
    └── veille.db                 # Base SQLite locale (gitignored)
```

## Feuille de route

Feuille de route détaillée : [`docs/ROADMAP.md`](docs/ROADMAP.md).

### Sprint 1 — Ingestion et parsing (4 à 6 semaines)

La Phase 1 du dépôt est découpée en **étapes 1.1 à 1.5** dans [`docs/ROADMAP.md`](docs/ROADMAP.md) (objectifs, livrables et critères de sortie par étape). Les cases ci-dessous résument le **Sprint 1** par rapport à l’état actuel du code ; elles ne remplacent pas les cases détaillées du ROADMAP.

- [x] Validation que les sommaires PDF sont extractibles avec `pdfplumber` sans OCR.
- [x] Implémentation de `downloader.py` avec rate limiting, retries HTTP et archivage local.
- [ ] Inventaire **complet** des codes de service sur le portail GPD et validation sur corpus ([`docs/codes-services.md`](docs/codes-services.md), étape **1.1**).
- [x] Stratégie des listes d’IDs rédigée ([`docs/strategie-ingestion.md`](docs/strategie-ingestion.md), étape **1.1**).
- [x] Implémentation de `parser.py` v0.1 (heuristiques sections + champs IDENTIFICATION).
- [x] Schéma Pydantic stable (évoluera avec le terrain).
- [x] Stockage SQLite sans Alembic pour l’instant (`create_all`, upsert par `numero`) — migration prévue en **1.5** lorsque le modèle grossit.
- [ ] Manifeste d’ingestion et commandes CLI de synchro (étapes **1.2** et **1.3** du ROADMAP).
- [ ] Tests sur 30 PDF couvrant les 6 arrondissements (étape **1.4**).
- [ ] Montée en charge ~200 sommaires / critère d’erreur de parsing (étape **1.4**).
- [ ] Premier contact avec le Service du greffe ([`docs/greffe-outreach.md`](docs/greffe-outreach.md)) — action mainteneur ; reste aussi sous Phase 0 du ROADMAP.

### Sprint 2 — Classification et recherche (4 à 6 semaines)

- [ ] Référentiel de mots-clés par thème, validé manuellement.
- [ ] Classifieur V1 (mots-clés + règles).
- [ ] Index texte intégral (SQLite FTS5).
- [ ] API REST FastAPI (recherche, filtres, détail).
- [ ] Frontend de recherche (HTML/CSS/JS vanilla).
- [ ] (Optionnel) Classifieur V2 avec LLM local Ollama, comparé au V1.

### Sprint 3 — Alertes, votes et diffusion (4 à 6 semaines)

- [ ] Parseur des procès-verbaux et extraction des votes nominatifs.
- [ ] Jointure résolution ↔ sommaire ↔ vote.
- [ ] Dossiers thématiques (groupage manuel de sommaires).
- [ ] Flux RSS par thème, par dossier, par recherche sauvegardée.
- [ ] Alertes courriel hebdomadaires.
- [ ] Documentation publique et page « À propos ».

### Plus tard

- [ ] Extension à d'autres villes de la CMQ (Lévis, Saint-Augustin, etc.).
- [ ] API publique authentifiée pour journalistes.
- [ ] Suivi du profil de vote par conseiller.
- [ ] Croisement avec données d'évaluation foncière, contrats publics, financement politique.

## Licences

- **Code source** : licence MIT — voir [`LICENSE`](LICENSE).
- **Données dérivées** (la base de données extraite et normalisée des PDFs publics) : Creative Commons Attribution 4.0 International (CC-BY 4.0) — voir [`DATA-LICENSE`](DATA-LICENSE). Attribution requise vers la Ville de Québec comme source primaire et vers la plateforme comme structuration.

## Contribuer

Le projet est en alpha et les contributions externes ne sont pas activement sollicitées avant la fin du sprint 1. Toutefois :

- **Bugs et suggestions** : ouvrir une issue.
- **Partenariats journalistiques ou OBNL** : contact direct par courriel.
- **Apport de codes de service ou de PDFs anciens non couverts** : ouvrir une issue avec le détail.

## Crédits et sources

- Données primaires : **Ville de Québec** (sommaires décisionnels, procès-verbaux, ordres du jour).
- Données complémentaires : **Données Québec** (districts électoraux), **Élections Québec** (résultats municipaux), **Statistique Canada** (recensement).
- Inspirations : *NosDéputés.fr*, *Open North*, *ProPublica*.

## Contact

Christian Amauger — [@camauger sur GitHub](https://github.com/camauger).

Pour les questions de presse, partenariats ou usage institutionnel : ouvrir une [issue sur GitHub](https://github.com/camauger/veille-conseil-quebec/issues).