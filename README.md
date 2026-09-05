# AI Aquarium

AI Aquarium is a persistent, browser-based 2D social simulation. The backend is the single source of truth: it owns world time, movement, events, and persistence. The Phaser client only renders snapshots and sends future UI commands.

The current build provides a small observable town with 10 autonomous residents, deterministic needs/economy/social/romantic behavior, event scoring and story threads, an automatic spectator Director, SQLite persistence, and real-time WebSocket synchronization. A deterministic frontend presentation layer renders brief action icons, supported thoughts, and social/romantic snippets inside the Phaser canvas. An explicit local Capture switch retains those cues plus an authoritative, presentation-only participant region measured from the real settled Phaser scene in bounded raw WebM + JSON pairs; the offline Short Factory turns eligible moments into vertical local MP4s with factual templates, temporal overlays, validated conservative framing, and an intentional ending.

## Requirements

- Python 3.12+
- Node.js 22+
- npm 11+
- FFmpeg and ffprobe with H.264/libx264 and libass support (for Short Factory only)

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

### Generate vertical Shorts locally

Put `ffmpeg` and `ffprobe` on `PATH`, configure `AQUARIUM_FFMPEG_PATH` and `AQUARIUM_FFPROBE_PATH`, or pass both paths explicitly. Batch mode processes only unprocessed FOCUS/HIGHLIGHT captures by default; a manual test clip requires an explicit single-clip command or `--include-manual`.

```powershell
python backend/scripts/short_factory.py --all
python backend/scripts/short_factory.py --clip captures/raw/clip-example.webm
python backend/scripts/short_factory.py --all --include-manual --force
```

Outputs are same-ID `.mp4`/`.json` pairs plus a bounded `captures/shorts/manifest.json`. Completed jobs are deduplicated; re-running a failed job retries it. Raw inputs are never modified or removed.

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

The backend remains authoritative for every behavior. Event Scoring observes immutable events, the frontend Director selects attention, and the 5C3 visual-communication observer translates only already-existing state/events into deterministic finite Phaser objects. Milestone 5C4 measures real participant/bubble geometry only after that existing camera decision; it never changes decisions, scores, simulation state, or camera policy. Milestone 5B still observes only the actual adaptive Phaser canvas, so cues enter raws while React HUD/debug panels remain excluded. Capture is OFF by default; when enabled in Debug it automatically saves FOCUS/HIGHLIGHT sessions with bounded pre/post-roll and additive schema 1.1 framing metadata. The Short Factory remains a separate local/offline consumer: it validates immutable files, applies deterministic factual PT-BR templates in a finite event-aligned timeline, uses authoritative focus metadata only when safe, and otherwise preserves the full scene in 9:16 H.264 MP4 without audio addition. Publishing, platform APIs, narration, TTS, music, LLMs, thumbnails, and behavioral feedback remain intentionally deferred. The boundaries are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
