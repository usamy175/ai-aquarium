# Pilot Operations

This runbook covers one supervised, local AI Aquarium pilot. Keep the backend bound to `127.0.0.1`; `POST /api/captures/raw` is intentionally unauthenticated and must not be exposed directly to the internet.

## Start and stop

From the repository root, start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn ai_aquarium.api:app --app-dir backend/src --host 127.0.0.1 --port 8000
```

In another terminal, start the frontend:

```powershell
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Stop both processes with `Ctrl+C`. Graceful backend shutdown completes an in-flight persistence operation before closing SQLite. After a fatal simulation error, restart the process; the engine deliberately reloads the last durable world instead of saving potentially partial in-memory state.

## Health and readiness

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/readiness
Invoke-RestMethod http://127.0.0.1:8000/api/storage
```

- `OK`: task alive, recent ticks and saves, no active failure, storage within budgets.
- `DEGRADED`: stale tick/save, recent recovered operational error, or storage warning. Readiness returns HTTP 503.
- `FAILED`: task ended, fatal exception, inaccessible/critical storage, exceeded budget, or critically low free space. Readiness returns HTTP 503 while `/api/health` may still answer because the HTTP process itself is alive.

Debug mode shows the same status, last tick/save ages, save duration, last exception, raw/Short/SQLite sizes, quarantine and free disk. Spectator mode does not show operational diagnostics.

## Storage and recovery

- Published inputs: `captures/raw/*.webm` plus same-stem `.json`.
- In-flight publication barrier: `captures/raw/.pending/<capture-id>/`.
- Generated output: `captures/shorts/*.mp4`, `.json`, and `manifest.json`.
- Preserved incomplete evidence: `captures/quarantine/<id>/reason.json` and moved files.

Inspect status and recovery without changing files:

```powershell
.\.venv\Scripts\python.exe backend/scripts/pilot_operations.py storage
.\.venv\Scripts\python.exe backend/scripts/pilot_operations.py recover
```

Run recovery only with the backend and Short Factory stopped. The default one-hour minimum age protects recent artifacts. Review the dry-run JSON, then apply quarantine:

```powershell
.\.venv\Scripts\python.exe backend/scripts/pilot_operations.py recover --apply
```

Recovery never purges data. It refuses an active upload lease, leaves symlinks/junctions for manual review, and can be repeated safely. Retention remains warn-only; archive or remove reviewed artifacts manually outside a running pipeline.

## Short Factory and retry

```powershell
.\.venv\Scripts\python.exe backend/scripts/short_factory.py --all
```

Each failed item remains `FAILED` in `captures/shorts/manifest.json` and its own Short JSON. The reason distinguishes validation, ffprobe timeout and FFmpeg timeout. Later jobs continue. After resolving the cause, retry one raw:

```powershell
.\.venv\Scripts\python.exe backend/scripts/short_factory.py --clip captures/raw/clip-example.webm
```

Use `--force` only to deliberately re-render an already completed job. Defaults are 60 seconds per ffprobe/version invocation and 900 seconds per FFmpeg render; override through `AQUARIUM_FFPROBE_TIMEOUT_SECONDS`, `AQUARIUM_FFMPEG_RENDER_TIMEOUT_SECONDS`, `--ffprobe-timeout`, or `--ffmpeg-timeout`.

## SQLite diagnosis

With the backend stopped, use the repository virtualenv:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('backend/data/ai_aquarium.db'); print(c.execute('PRAGMA integrity_check').fetchone()); print(c.execute('PRAGMA foreign_key_check').fetchall())"
```

Milestone 5D measures SQLite and alerts on growth; it does not purge events or change foreign-key enforcement.
