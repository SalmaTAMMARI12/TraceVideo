# TraceVideo

**Système de vérification multimodale de vidéos suspects**

TraceVideo détermine si une vidéo inconnue provient d'une source déjà archivée, puis liste automatiquement toutes les incohérences détectées — image, son, texte, contexte — pour aider une revue humaine. Le système ne conclut jamais seul : chaque alerte reste à l'état « à vérifier » jusqu'à une décision humaine.

---

## Table des matières

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Lancer l'application](#lancer-lapplication)
- [Utilisation](#utilisation)
- [Tests](#tests)
- [Structure du projet](#structure-du-projet)
- [Documentation](#documentation)
- [Contribuer](#contribuer)

---

## Fonctionnalités

- **Recherche par image** : compare les descripteurs visuels (HSV, LBP, HOG, pHash) de la vidéo suspecte contre l'archive via pgvector
- **Recherche par audio** : identification par empreintes sonores et vecteurs MFCC
- **Détection d'incohérences textuelles** : alertes sur les chiffres modifiés (`numeric`), les négations ajoutées ou supprimées (`negation`), les lieux (`location`) et les décalages temporels (`temporal`)
- **Vérification du contexte** : comparaison de la légende fournie avec les métadonnées de la source (lieu, date)
- **Revue humaine intégrée** : chaque anomalie est enregistrée en base avec son statut et peut être confirmée, rejetée ou marquée incertaine
- **Interface web** : deux lecteurs vidéo synchronisés sur le passage retrouvé, verdict coloré, cartes avant/après, import SRT
- **Tableau de bord** : statistiques en temps réel issues de vues SQL
- **Traçabilité complète** : chaque ingestion, indexation et contrôle qualité est horodaté en base

---

## Architecture

```
Vidéo suspecte (upload)
        │
        ▼
┌─────────────────────────┐
│      API FastAPI         │  port 8000
│  POST /api/analyses      │
└───────────┬─────────────┘
            │ tâche de fond
     ┌──────▼───────┐
     │ report.analyze│
     └──────┬────────┘
            │
  ┌─────────┼──────────────┐
  ▼         ▼              ▼
search()  verify.py   check_context()
image+son  texte/SRT   lieu/date/légende
  │
  ▼
PostgreSQL 16 + pgvector (Docker, port 5434)
  │
  ▼
Frontend React + Vite  port 5173
```

**Stack technique**

| Couche | Technologie |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn |
| Base de données | PostgreSQL 16 + pgvector (Docker) |
| Vision | OpenCV, scikit-image, Pillow, imagehash |
| Audio | librosa, soundfile, scipy |
| Transcription (optionnel) | faster-whisper |
| IA sémantique (optionnel) | sentence-transformers |
| Frontend | React 19, TypeScript, Vite |
| Tests | pytest, httpx, ruff |
| Gestionnaire de paquets Python | uv |

---

## Prérequis

Installe les outils suivants avant de commencer :

| Outil | Version minimale | Lien |
|---|---|---|
| Python | 3.12 | https://www.python.org/downloads/ |
| uv | dernière | https://docs.astral.sh/uv/ |
| Docker Desktop | dernière | https://www.docker.com/products/docker-desktop/ |
| Node.js | 18 | https://nodejs.org/ |
| ffmpeg + ffprobe | 6+ | https://ffmpeg.org/download.html |
| tesseract *(optionnel)* | 5+ | https://github.com/UB-Mannheim/tesseract/wiki |

> **Windows** : assure-toi que `ffmpeg` et `ffprobe` sont dans ton `PATH` système.  
> **Espace disque** : prévoir environ 4 Go pour la base, l'index et le modèle Whisper.

---

## Installation

### 1. Cloner le dépôt

```powershell
git clone https://github.com/SalmaTAMMARI12/TraceVideo.git
cd TraceVideo
```

### 2. Configurer l'environnement

```powershell
Copy-Item .env.example .env
```

Ouvre `.env` et ajuste si besoin (les valeurs par défaut fonctionnent en local) :

```env
POSTGRES_DB=tracevideo_db
POSTGRES_USER=tracevideo
POSTGRES_PASSWORD=replace_with_local_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5434
```

### 3. Lancer la base de données

```powershell
docker compose up -d --wait
```

Cette commande démarre PostgreSQL 16 avec l'extension pgvector sur `127.0.0.1:5434`. Le healthcheck attend que la base soit prête avant de rendre la main.

### 4. Installer les dépendances Python

```powershell
uv sync                    # dépendances de base
uv sync --extra ai         # optionnel : Whisper + sentence-transformers
```

### 5. Initialiser la base de données

```powershell
uv run python -m tracevideo.db          # applique les migrations 001 à 004
uv run python scripts/init_data.py     # crée l'arborescence data/
```

### 6. Installer les dépendances frontend

```powershell
cd frontend
npm install
cd ..
```

---

## Lancer l'application

Ouvre **deux terminaux** dans le dossier du projet :

**Terminal 1 — API backend**
```powershell
uv run uvicorn tracevideo.api:app --port 8000
```

**Terminal 2 — Interface web**
```powershell
cd frontend
npm run dev
```

Ouvre ensuite http://127.0.0.1:5173 dans ton navigateur.

| Service | URL |
|---|---|
| Interface web | http://127.0.0.1:5173 |
| API REST | http://127.0.0.1:8000 |
| Documentation API | http://127.0.0.1:8000/docs |
| Health check | http://127.0.0.1:8000/health |

---

## Utilisation

### Alimenter l'archive de référence

```powershell
# Télécharger des vidéos libres depuis Wikimedia Commons
uv run python scripts/collect_wikimedia.py flood --limit 6 --max-mb 30
uv run python scripts/merge_wikimedia.py

# Ajouter une vidéo personnelle
uv run python scripts/add_reference.py fichier.mp4 "Titre" source "licence"

# Ingérer et indexer
uv run python -m tracevideo.ingest data/metadata/manifest_wm.csv
uv run python -m tracevideo.index

# Transcription audio (nécessite uv sync --extra ai)
uv run python scripts/export_transcripts.py

# Corriger les durées (conteneurs webm)
uv run python scripts/fix_durations.py
```

### Vérifier une vidéo suspecte

1. Va sur la page **Vérifier** : http://127.0.0.1:5173
2. Glisse ta vidéo dans la zone d'upload
3. Ajoute une légende (optionnel) et un fichier SRT (optionnel)
4. Clique **Analyser**
5. Le verdict s'affiche : vert (source retrouvée, sans anomalie), orange (aucune source fiable), rouge (anomalies détectées)

### Pages disponibles

| Page | Description |
|---|---|
| **Vérifier** | Upload et analyse d'une vidéo suspecte |
| **Bibliothèque** | Liste des vidéos de référence indexées |
| **Tableau de bord** | Statistiques : volumes, états, anomalies, traitements |

---

## Tests

```powershell
# Tests unitaires et d'intégration
$env:POSTGRES_DB = "tracevideo_test"
uv run python -c "from tracevideo.db import migrate; migrate()"
uv run python -m pytest -q

# Linting
uv run ruff check .

# Build frontend
cd frontend
npm run build
```

### Cas de démonstration reproductibles

```powershell
uv run python scripts/build_cases.py   # génère data/requetes/ et cas.csv
uv run python scripts/run_cases.py     # produit resultats_cas.csv (attendu/obtenu/verdict)
```

---

## Structure du projet

```
TraceVideo/
├── src/tracevideo/          # Package Python principal
│   ├── api.py               # API FastAPI (endpoints REST)
│   ├── ingest.py            # Ingestion des vidéos de référence
│   ├── index.py             # Indexation multimodale (image, audio)
│   ├── search.py            # Recherche dans l'archive
│   ├── verify.py            # Détection des incohérences textuelles
│   ├── report.py            # Assemblage de la fiche de preuves
│   ├── visual.py            # Descripteurs visuels (HSV, LBP, HOG, pHash)
│   ├── audio.py             # Empreintes audio et MFCC
│   ├── align.py             # Alignement et fusion des scores
│   ├── orbcheck.py          # Vérification par points-clés ORB
│   ├── preprocess.py        # Extraction de frames et d'audio
│   ├── media.py             # Probe ffprobe
│   ├── subtitles.py         # Parsing SRT/VTT
│   ├── clip.py              # Descripteurs CLIP (optionnel)
│   ├── db.py                # Connexion et migrations PostgreSQL
│   └── sql/                 # Migrations SQL (001 à 004)
├── frontend/                # Interface React + TypeScript + Vite
│   └── src/
│       ├── Verify.tsx       # Page Vérifier
│       ├── Pages.tsx        # Pages Bibliothèque et Tableau de bord
│       ├── Players.tsx      # Lecteurs vidéo synchronisés
│       ├── Mascot.tsx       # Mascotte animée
│       └── api.ts           # Client API
├── scripts/                 # Scripts d'administration
├── tests/
│   ├── unit/                # Tests unitaires
│   └── integration/         # Tests d'intégration (nécessite la base)
├── docs/                    # Documentation technique
│   ├── schema.md            # Schéma complet de la base de données
│   ├── soutenance.md        # Architecture, résultats, limites
│   └── media-contract.md    # Contrat de données des médias
├── data/                    # Données locales (non versionnées)
│   ├── metadata/            # Manifestes CSV
│   ├── raw/                 # Vidéos de référence
│   ├── processed/           # Frames extraites
│   └── queries/             # Vidéos soumises à l'analyse
├── docker-compose.yml       # PostgreSQL + pgvector
├── pyproject.toml           # Configuration Python et dépendances
└── .env.example             # Variables d'environnement à copier
```

---

## Documentation

| Fichier | Contenu |
|---|---|
| `docs/schema.md` | Schéma complet de la base (14 tables, 5 vues) avec diagramme ER |
| `docs/soutenance.md` | But, architecture, résultats des cas de test, limites honnêtes, FAQ |
| `docs/media-contract.md` | Règles de validation des fichiers médias à l'ingestion |
| `http://127.0.0.1:8000/docs` | Documentation interactive de l'API (Swagger UI) |

---

## Contribuer

### Mettre en place l'environnement de développement

```powershell
git clone https://github.com/SalmaTAMMARI12/TraceVideo.git
cd TraceVideo
Copy-Item .env.example .env        # configure ton mot de passe local
docker compose up -d --wait
uv sync
uv run python -m tracevideo.db
uv run python scripts/init_data.py
cd frontend && npm install && cd ..
```

### Workflow Git

```powershell
# Créer une branche pour ta fonctionnalité
git checkout -b feat/ma-fonctionnalite

# Travailler, puis commiter
git add .
git commit -m "feat: description claire de ce qui change"

# Pousser et ouvrir une Pull Request
git push origin feat/ma-fonctionnalite
```

**Conventions de nommage des branches**

| Préfixe | Usage |
|---|---|
| `feat/` | Nouvelle fonctionnalité |
| `fix/` | Correction de bug |
| `chore/` | Maintenance, dépendances, configuration |
| `docs/` | Documentation uniquement |
| `test/` | Ajout ou correction de tests |

**Avant chaque Pull Request**

```powershell
uv run ruff check .                  # pas d'erreur de lint
uv run python -m pytest -q           # tous les tests passent
cd frontend && npm run build && cd .. # build frontend sans erreur
```

---

## Auteure

**Salma Tammari** — [salmatammari2004@gmail.com](mailto:salmatammari2004@gmail.com)  
Université Mohammed V · Faculté des Sciences — Rabat

---

*Les vidéos de référence ne sont pas versionnées. Le dossier `data/` est exclu du dépôt Git (.gitignore). Les sauvegardes de base (`outputs/*.sql`) sont également exclues.*
