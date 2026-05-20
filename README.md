# 🦜 IBIS Wildlife Species Identifier

[![CI](https://github.com/karn0501/IBIS-Species-Detector/actions/workflows/ci.yml/badge.svg)](https://github.com/karn0501/IBIS-Species-Detector/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

AI-powered wildlife species detection and classification for the **Indian subcontinent**. Upload an image and instantly identify multiple species across **6 taxonomic groups** — Mammals, Birds, Reptiles, Insects, Amphibians, and Arachnids.

Built with **FastAPI** + **Ollama** (local AI) for **unlimited, free** species detection with zero rate limits.

---

## ✨ Features

- **Multi-Species Detection** — Identifies all species visible in a single image
- **6 Taxonomic Groups** — Mammals, Birds, Reptiles, Insects, Amphibians, Arachnids
- **IBIS Portal Status** — Checks if species is recorded in the Indian Biodiversity Information System
- **Local AI (Ollama)** — Runs entirely on your machine, no API limits, completely free
- **Cloud AI (Gemini)** — Optional Google Gemini backend for cloud-based analysis
- **Drag & Drop Upload** — Intuitive image upload with preview
- **Batch Upload** — Analyze multiple images at once
- **Premium Dark UI** — Glassmorphism design with gradient effects and smooth animations
- **Detailed Results** — Scientific name, habitat, conservation status (IUCN), and description for each species
- **Confidence Filter** — Adjust minimum confidence threshold on detection results
- **Export Results** — Download detections as JSON or CSV
- **Species Comparison** — Side-by-side comparison of two detected species
- **Image Lightbox** — Double-click to zoom into previewed and gallery images
- **Detection History** — Browse past detections with image gallery
- **Offline Species DB** — Search 6,887+ species with paginated, indexed search

---

## 🏗️ Architecture

```mermaid
graph TB
    subgraph Frontend
        UI[HTML/CSS/JS<br>Jinja2 Templates]
    end

    subgraph FastAPI Server
        MW[CORS · Error Handler]
        R1["/api/species/detect"]
        R2["/api/history"]
        R3["/api/species/database"]
        R4["/api/species/export"]
        CACHE[Response Cache<br>SHA-256 Dedup]
    end

    subgraph AI Backends
        OL[Ollama<br>LLaVA Vision Model<br>Local · Free · Unlimited]
        GM[Google Gemini<br>Cloud API<br>Rate Limited]
    end

    subgraph Data Layer
        DB[(SQLite<br>Detection History)]
        JSON[(species_db.json<br>6,887 Species)]
        UP[Uploads Directory]
    end

    UI -->|Upload Image| MW
    MW --> R1 & R2 & R3 & R4
    R1 -->|Hash Check| CACHE
    R1 -->|Resize + Analyze| OL
    R1 -->|Resize + Analyze| GM
    R1 -->|Save Result| DB
    R1 -->|Save Image| UP
    R2 --> DB
    R3 --> JSON
    R4 --> DB

    style OL fill:#22c55e,color:#000
    style GM fill:#3b82f6,color:#fff
    style CACHE fill:#f59e0b,color:#000
```

---

## 🖥️ Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python, FastAPI, Uvicorn |
| AI (Local) | Ollama + LLaVA vision model |
| AI (Cloud) | Google Gemini 2.0 Flash (optional) |
| Frontend | Vanilla HTML/CSS/JS, Jinja2 templates |
| Styling | Glassmorphism, CSS animations, Inter font |
| Database | SQLite (WAL mode) |
| Testing | pytest, GitHub Actions CI |

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.10+**
- **Ollama** — Download from [ollama.com](https://ollama.com)

### 1. Clone & Install

```bash
git clone https://github.com/karn0501/IBIS-Species-Detector.git
cd IBIS-Species-Detector/python-app

pip install -r requirements.txt
```

### 2. Pull the Vision Model

```bash
ollama pull llava
```

### 3. Setup Environment

```bash
# Copy the example env file
cp .env.example .env
```

The default `.env` is pre-configured for Ollama (local, free, unlimited). No changes needed.

### 4. Run

```bash
python main.py
```

Open **http://localhost:8080** in your browser and upload a wildlife image!

---

## ⚙️ Configuration

All settings are in the `.env` file:

```env
# Environment: dev (debug, hot reload) or prod (restricted)
APP_ENV=dev

# AI Backend: "ollama" (free, local) or "gemini" (cloud, rate-limited)
AI_BACKEND=ollama

# Ollama settings
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llava

# Gemini settings (only if AI_BACKEND=gemini)
# GEMINI_API_KEY=your_key_here

# Server
PORT=8080
LOG_LEVEL=info

# Security
# CORS_ORIGINS=http://localhost:3000,https://yourdomain.com
RATE_LIMIT_RPM=30
```

### Switching to Gemini (Cloud AI)

If you prefer Google's cloud AI:

1. Get a free API key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. Update `.env`:
   ```env
   AI_BACKEND=gemini
   GEMINI_API_KEY=your_key_here
   ```

> ⚠️ Gemini free tier has a **15 requests/minute** limit. Ollama has **no limits**.

---

## 📂 Project Structure

```
python-app/
├── main.py                  # FastAPI application entry point
├── config.py                # Environment configuration
├── pyproject.toml           # Pytest, ruff, mypy configuration
├── requirements.txt         # Python dependencies
├── .env                     # Environment variables (create from .env.example)
├── .env.example             # Environment template
├── api/
│   ├── models/
│   │   └── species.py       # Pydantic data models
│   └── routes/
│       ├── health.py        # GET /api/healthz
│       ├── species.py       # POST /api/species/detect + export
│       ├── history.py       # Detection history CRUD
│       └── species_db.py    # Offline species database (paginated)
├── services/
│   ├── prompts.py           # Shared AI system prompt
│   ├── ollama_service.py    # Local AI via Ollama (free, unlimited)
│   ├── gemini_service.py    # Cloud AI via Google Gemini
│   ├── database_service.py  # SQLite history storage
│   └── species_db_service.py # Offline species lookups (indexed)
├── templates/
│   └── index.html           # Main page (Jinja2 template)
├── static/
│   ├── css/style.css        # Premium dark theme with glassmorphism
│   └── js/app.js            # Frontend logic
└── tests/
    ├── test_health.py       # Health endpoint tests
    ├── test_models.py       # Pydantic model tests
    ├── test_species.py      # Upload validation tests
    ├── test_species_db.py   # Species DB endpoint tests
    ├── test_parse_response.py # AI parsing logic tests (4 paths)
    ├── test_database.py     # Database service tests
    └── test_integration.py  # Full pipeline integration tests
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Frontend web UI |
| `GET` | `/api/healthz` | Health check → `{"status": "ok"}` |
| `GET` | `/api/config` | Current AI backend configuration |
| `POST` | `/api/species/detect` | Upload image for species detection |
| `POST` | `/api/species/export` | Export results as JSON or CSV |
| `GET` | `/api/history` | Detection history (paginated) |
| `DELETE` | `/api/history` | Clear all history |
| `GET` | `/api/gallery` | Species gallery with images |
| `GET` | `/api/species/database` | Offline species DB (paginated) |
| `GET` | `/api/species/database/search` | Search species DB |

### POST `/api/species/detect`

**Request:** `multipart/form-data` with an `image` field (JPEG, PNG, WebP, up to 20MB)

**Response:**
```json
{
  "detections": [
    {
      "commonName": "Indian Peafowl",
      "scientificName": "Pavo cristatus",
      "taxonomicGroup": "Bird",
      "confidence": 0.95,
      "ibisStatus": "found",
      "description": "A large, brightly colored bird known for its iridescent tail feathers.",
      "habitat": "Dry deciduous forests, scrublands, and agricultural areas across India",
      "conservationStatus": "LC"
    }
  ],
  "totalDetected": 1,
  "imageAnalysisSummary": "The image contains an Indian Peafowl displaying its tail feathers.",
  "processingTime": 3200.5
}
```

---

## 🧠 Supported Vision Models (Ollama)

You can change the model in `.env` via `OLLAMA_MODEL`:

| Model | Size | Speed | Quality |
|-------|------|-------|---------|
| `llava` | 4.7 GB | ⚡ Fast | Good |
| `llava:13b` | 8 GB | Medium | Better |
| `llama3.2-vision` | 7.9 GB | Medium | Great |
| `moondream` | 1.7 GB | ⚡⚡ Fastest | Basic |

---

## 📋 Taxonomic Groups

The system classifies detected species into these IBIS-recognized groups:

| Group | Color Badge |
|-------|------------|
| 🐅 Mammal | Amber |
| 🐦 Bird | Sky Blue |
| 🦎 Reptile | Emerald |
| 🦗 Insect | Lime |
| 🐸 Amphibian | Teal |
| 🕷️ Arachnid | Purple |
| 👤 Human | Gray |
| ❓ Unknown | Red |

---

## 🧪 Testing

```bash
cd python-app

# Run all tests
python -m pytest tests/ -v

# Run specific test suite
python -m pytest tests/test_parse_response.py -v

# Run with coverage
pip install pytest-cov
python -m pytest tests/ --cov=. --cov-report=term-missing
```

---

## 📄 License

MIT License — use freely for personal and commercial projects.