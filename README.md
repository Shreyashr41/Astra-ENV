# ASTRA — Satellite Intelligence & Anomaly Detection

Explainable multivariate satellite telemetry anomaly detection platform (**PS03: Spacecraft Anomaly Intelligence**).

## Project Structure

```text
ENV-ASTRA/
├── frontend/                  # Next.js (App Router, TypeScript, Tailwind CSS)
│   └── src/
│       ├── app/               # App Router layouts and routes
│       ├── components/        # UI primitives, telemetry charts, dashboard modules
│       ├── hooks/             # Data-fetching & streaming hooks
│       ├── stores/            # Client state stores
│       ├── lib/               # Typed API helpers and utilities
│       └── types/             # Shared TypeScript contracts
├── backend/                   # FastAPI Python service
│   ├── app/
│   │   ├── api/               # REST & WebSocket routers
│   │   ├── core/              # Configuration and app settings
│   │   ├── models/            # Persistence models (future modules)
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Service layer
│   │   ├── pipeline/          # Telemetry ingestion & preprocessing (future modules)
│   │   └── ml/                # Anomaly detection & explainability (future modules)
│   ├── tests/                 # Backend unit & API tests
│   ├── pyproject.toml         # Backend Python dependencies
│   └── .env.example           # Backend environment template
├── data/
│   ├── raw/                   # Raw telemetry datasets (git-ignored)
│   ├── processed/             # Cleaned Parquet telemetry datasets (git-ignored)
│   └── samples/               # Small curated sample fixtures
├── notebooks/                 # Exploratory analysis notebooks
├── docs/                      # Architecture and dataset research docs
├── scripts/                   # Local utility & setup scripts
└── tests/                     # Cross-service / integration tests
```

## Local Setup

### Prerequisites

- **Node.js** `>= 20.9` & **npm**
- **Python** `>= 3.11` (invoke via `py` on Windows if `python` is aliased to Microsoft Store)
- **Git**

### Backend (FastAPI)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the health endpoint at `http://127.0.0.1:8000/health` and run tests with:

```powershell
pytest
```

### Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:3000` in your browser.
