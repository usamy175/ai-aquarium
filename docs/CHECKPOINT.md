# Checkpoint — Milestone 2.1: agent needs

Date: 2026-08-27
Scope status: complete and committed after the full validation suite passes.

## Completed

- Added persistent `hunger` and `energy` fields to every agent, both constrained to 0–100.
- Hunger increases and energy decreases from elapsed simulated minutes using configurable rates.
- Added pure need progression and threshold detection in `backend/src/ai_aquarium/needs.py`.
- Added structured `HUNGER_HIGH` and `ENERGY_LOW` events when 75/25 thresholds are first crossed.
- Added an additive SQLite startup migration so Milestone 1 databases keep their world state.
- Added hunger and energy meters to the selected resident panel; values arrive in normal WebSocket snapshots.
- Added tests for simulated-time progression, bounds, threshold events, persistence migration, round-trip persistence, and real-time broadcast synchronization.

## Intentional boundaries

No eating, sleeping, economy, market behavior, jobs, personality, relationships, mood, sociability, or Utility AI was added. Needs can reach their limits and remain there until a later slice introduces actions that recover them.

## Resume point

Start by reading `AGENTS.md`, `docs/ARCHITECTURE.md`, and this file. Confirm the working tree is clean and run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests
.\.venv\Scripts\python.exe -m ruff check backend\src backend\tests
.\.venv\Scripts\python.exe -m mypy backend\src
cd frontend
npm run lint
npm run typecheck
npm run build
```

The next Milestone 2 slice should be planned explicitly before implementation. A natural next step is basic recovery actions (eat/sleep) plus the smallest rule-based selection boundary, but this checkpoint does not authorize or implement them.
