# AI Aquarium

AI Aquarium is a persistent, browser-based 2D social simulation. The backend is the single source of truth: it owns world time, movement, events, and persistence. The Phaser client only renders snapshots and sends future UI commands.

The current build provides a small observable town with 10 autonomous residents, deterministic needs/economy/social/romantic behavior, event scoring and story threads, an automatic spectator Director, SQLite persistence, and real-time WebSocket synchronization. An explicit local Capture switch can retain a bounded Phaser-canvas pre-roll and save eligible Director moments as raw WebM + JSON pairs.

## Requirements

- Python 3.12+
- Node.js 22+
- npm 11+

## Start locally

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".\backend[dev]"
python -m uvicorn ai_aquarium.api:app --reload --app-dir backend/src
```

The API runs at `http://127.0.0.1:8000`. Useful endpoints:

- `GET /api/health`
- `GET /api/world`
- `GET /api/events`
- `POST /api/captures/raw` (specific validated WebM ingestion; used by the local frontend)
- `WS /ws`

The SQLite database is created at `backend/data/ai_aquarium.db` by default. Raw captures are written outside SQLite under `captures/raw/`. Override settings with environment variables prefixed by `AQUARIUM_`; see `backend/.env.example`.

### Frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

## Quality checks

```powershell
python -m pytest backend/tests
python -m ruff check backend/src backend/tests
python -m mypy backend/src

cd frontend
npm run lint
npm run typecheck
npm run build
```

## Current scope

The backend remains authoritative for every behavior. Event Scoring observes immutable events, the frontend Director selects attention, and Milestone 5B observes only the actual Phaser canvas. Capture is OFF by default; when enabled in Debug it automatically saves FOCUS/HIGHLIGHT sessions with bounded pre/post-roll. DOM overlays, editing, vertical crop, captions, narration, LLMs, publishing, and Short Factory remain intentionally deferred. The boundaries are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
