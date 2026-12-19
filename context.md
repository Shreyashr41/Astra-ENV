# ASTRA — Project Context (`context.md`)

> Canonical source of truth for ASTRA architecture, approved stack, engineering rules, and verified host constraints. Keep this file stable; update only when architectural decisions or environment baselines change.

---

## 1. Identity & Scope

- **Project Name:** ASTRA (*Satellite Intelligence & Anomaly Detection*)
- **Problem Statement:** PS03 — Spacecraft Anomaly Intelligence: Predicting Satellite Abnormalities from Telemetry
- **Domain:** Space Technology, Artificial Intelligence, and Cognitive Systems
- **Objective:** Build an explainable multivariate time-series anomaly detection platform that ingests and validates satellite telemetry, models normal operational behaviour, scores anomalies with severity levels, explains per-channel contributions, and visualizes intervals/alerts interactively.
- **Scope Boundary:** Current scope is detecting and explaining **abnormal observed telemetry behaviour**. Do **not** claim future component failure prediction unless a separate predictive capability is implemented and experimentally validated.

---

## 2. Approved Technology Stack

- **Frontend:** Next.js (`16.5.3`, App Router), React (`19.3.1`), TypeScript (`^5`), Tailwind CSS (`4.3.3`), `shadcn/ui`, Zustand, TanStack Query, `axios`, `zod`, `lucide-react`
- **Visualisation:** D3.js (Scales, Zoom, Brush, Shapes for telemetry monitoring, anomaly intervals, and channel overlays) prioritized; Recharts only for simple auxiliary charts
- **Backend:** Python (`3.15.2`), FastAPI, Pydantic / `pydantic-settings`, SQLAlchemy, Uvicorn, WebSockets (simulated/live telemetry)
- **Data Engineering:** Pandas, NumPy, SciPy, PyArrow, Parquet, CSV ingestion
- **Machine Learning:** Scikit-learn (Isolation Forest, statistical baselines), PyTorch (LSTM Autoencoder); Transformers only after baseline experiments
- **Explainable AI (XAI):** Per-channel anomaly contribution, reconstruction error analysis, calibrated scoring/severity classification, selective SHAP only where model-appropriate
- **Storage & Infra:** PostgreSQL (metadata, alerts, models, anomaly records), Parquet (processed historical telemetry), Redis (optional later), Docker & Docker Compose, Pytest, Git & GitHub

---

## 3. Target Data Flow & Architecture

```text
Satellite Telemetry Dataset / Stream
  → Ingestion & Schema Validation (Pandas / PyArrow / Pydantic)
  → Cleaning, Resampling & Feature Engineering / Windowing (NumPy / SciPy) → Parquet
  → Anomaly Detection, Scoring & Explainability (Scikit-learn / PyTorch)
  → FastAPI (REST time-windowed + downsampled APIs, WebSockets) ↔ PostgreSQL
  → Next.js App Router Dashboard (TanStack Query + Zustand + D3.js)
```

Key architectural rules:
- ML engine remains independent of the frontend; training stays strictly offline and separate from stateless FastAPI inference.
- Never dump entire historical time series to the browser — paginate, query by time range, and downsample.
- Time-based train/validation/test splits only; zero data leakage.
- Never fabricate experimental results, metrics, or anomaly explanations.

---

## 4. Dataset Research Candidates (For M0 Discovery)

- **ESA Anomaly Dataset / ESA-ADB:** Zenodo `12528696`, `esa/anomaly-dataset`, `kplabs-pl/ESA-ADB`
- **OPS-SAT-AD:** Zenodo `12588359`, `kplabs-pl/OPS-SAT-AD`, `arXiv:2407.04730`
- **NASA SMAP/MSL Telemanom:** `khundman/telemanom`, `arXiv:1802.04431`

Do not assume identical schemas, sampling frequencies, or label formats across datasets. Inspect metadata and small samples before downloading full archives.

---

## 5. Verified Host Environment (Module 1 Audit)

- **OS:** Windows 11 Pro (`10.0.26300`, `win32 x64`)
- **Workspace:** `D:\Projects\ENV-ASTRA` (`origin`: `https://github.com/Shreyashr41/Astra-ENV.git`, branch `main`)
- **Node / npm:** `v26.13.0` / `npm 12.2.2`
- **Python:** `3.15.2` (`py` launcher; bare `python` resolves to Windows Store stub — always use `py` or `backend\.venv\Scripts\python.exe`)
- **Docker:** CLI `29.9.3`, Compose `v5.7.0`, Linux engine running (`WSL2 Ubuntu`)
- **Hardware:** AMD Ryzen 5 7235HS (`4C/8T`), `11.69 GiB` RAM (`~2.23 GiB` free at audit), `232.86 GiB` free on `D:`, `66.23 GiB` free on `C:`, NVIDIA GeForce RTX 3050 A Laptop GPU (`4094 MiB` VRAM, driver `621.24`, CUDA UMD `13.5`, no `nvcc`)
- **Databases:** No local PostgreSQL/Redis running; Docker PostgreSQL deferred until needed.

---

## 6. Workspace Layout

```text
ENV-ASTRA/
├── frontend/                  # Next.js App Router + TS + Tailwind
├── backend/                   # FastAPI + isolated .venv + pyproject.toml
├── data/
│   ├── raw/                   # Raw datasets (git-ignored)
│   ├── processed/             # Processed Parquet files (git-ignored)
│   └── samples/               # Small curated sample fixtures
├── notebooks/
├── docs/
├── scripts/
├── tests/
├── context.md                 # Stable project context
├── session.md                 # Current working state & open decisions
├── log.md                     # Chronological progress log
├── .gitignore
└── README.md
```

---

## 7. Multi-Agent Orchestration Protocol (Active)

- **Central Orchestrator:** Current thread (`T3 Code` running on Antigravity `gemini-4-hydrogen`, orchestrating via `delegate_task`).
- **Agent 1 — ANTIGRAVITY (`antigravity`):** Lead Architect, Researcher, and Technical Reviewer (Phase 1 Analysis, Phase 5 Independent Review, complex debugging). Use `thinking_level: "high"` for architecture, research, debugging, and reviews.
- **Agent 2 — GITHUB COPILOT (`acpRegistry_github_copilot`):** Lead Developer and Implementation Engineer (Phase 3 Implementation, Phase 4 Validation, Phase 6 Fixes; replaces OpenCode). Target config: `model: "auto"`, `options: [{"id": "reasoning_effort", "value": "medium"}]` (with `mode` set appropriately for execution, e.g., agent/autopilot as needed).
- **7-Phase Module Workflow:**
  1. Phase 1 — Analysis (Antigravity)
  2. Phase 2 — Plan Review (Orchestrator against `context.md` & stack)
  3. Phase 3 — Implementation (GitHub Copilot)
  4. Phase 4 — Validation (GitHub Copilot)
  5. Phase 5 — Independent Review (Antigravity)
  6. Phase 6 — Correction (GitHub Copilot ↔ Antigravity)
  7. Phase 7 — Module Completion (Orchestrator report → wait for user approval)
- **Safety:** Always include the 8-part handoff format, share the same `D:\Projects\ENV-ASTRA` workspace without simultaneous conflicting edits, enforce scope/stack boundaries, never skip verification, never commit/push without explicit approval, and never start the next module automatically.

---

## 8. Mandatory Overall Quality Gate (Active)

Mandatory after every module (following Antigravity review and GitHub Copilot corrections):
1. **Independent Verification:** Orchestrator directly inspects changed files/configs, runs tests/validation commands, verifies functionality, checks terminal output, compares against requirements, and checks for unintended modifications.
2. **Cross-Agent Review:** Final high-reasoning audit from Antigravity (`thinking_level: "high"`) + final summary/test results/files/limitations from GitHub Copilot; reconcile any conflicts.
3. **8-Category Scorecard (`PASS` / `CONDITIONAL PASS` / `FAIL`, no arbitrary numerical scores):** Requirement completeness, Architectural compliance, Implementation correctness, Code quality & maintainability, Test coverage & validation, Security & data integrity, Documentation, Scope compliance.
4. **Defect Handling & Approval Rules:** Any critical/major defect blocks approval (`FAIL`). Minor documented limitations require explicit user approval (`CONDITIONAL PASS`). Never auto-advance to the next module.
5. **Persistent Records:** Update `docs/DEVELOPMENT_LOG.md` and store one report per module under `docs/QUALITY_REPORTS/` (alongside `context.md`, `session.md`, `log.md`).


