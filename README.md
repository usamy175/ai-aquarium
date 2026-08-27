# AI Aquarium

AI Aquarium is a persistent, browser-based 2D social simulation. The backend is the single source of truth: it owns world time, movement, events, and persistence. The Phaser client only renders snapshots and sends future UI commands.

The current build provides a small observable town with 10 autonomous residents, accelerated time, deterministic movement, persistent needs, autonomous recovery actions, fixed-price food purchases, daily employment and salary, seeded personality, explainable Utility AI, coordinated conversations, symmetric affinity, bounded social memories, structured events, SQLite persistence, and real-time WebSocket synchronization.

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
- `WS /ws`

The SQLite database is created at `backend/data/ai_aquarium.db` by default. Override settings with environment variables prefixed by `AQUARIUM_`; see `backend/.env.example`.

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

Residents use normalized Utility AI scores to choose among wandering, buying food, eating, resting, sleeping, working, and socializing with an eligible nearby resident. Social interactions reserve both participants, synchronize approach/conversation phases, update one symmetric affinity record, and create bounded memories. The selected-agent panel renders the authoritative explanation and social state. Formal friendship/enmity, romance, mood, gossip, groups, hiring, careers, and banking remain intentionally deferred. The boundaries are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
