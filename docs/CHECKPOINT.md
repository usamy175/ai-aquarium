# Checkpoint — Milestone 2.2: basic recovery actions

Date: 2026-08-27
Scope status: complete, fully validated, and committed in repository history.

## Completed

- Added typed `WANDER`, `EAT`, `REST`, and `SLEEP` actions with mutually exclusive lifecycle state.
- Added persisted action phase, selection/start timestamps, execution timestamp, duration, and progress.
- Added `RuleBasedDecisionEngine`, isolated from `ActionExecutor` and agent state models.
- Added timed hunger recovery through a temporary `FoodAccess` protocol and `UnlimitedFoodAccess` adapter.
- Added moderate rest recovery and stronger sleep recovery; sleep travels to the assigned home before recovery starts.
- Added structured eating, resting, and sleeping lifecycle events and Portuguese feed messages.
- Added selected-agent action, phase, destination, progress, and need-trend presentation.
- Added additive SQLite migration and normalization for legacy/partial action states.
- Added a reproducible seven-day accelerated simulation command at `backend/scripts/simulate_long_run.py`.

## Intentional boundaries

There is still no inventory, food ownership, market transaction, money, job, salary, personality, relationship, social memory, LLM, or full Utility AI. Food availability is deliberately unlimited behind a replaceable protocol. Action balancing is functional rather than final.

## Validation snapshot

- All 32 tests pass (the previous 18 plus action, decision, persistence, deterministic, and long-run coverage).
- Ruff, mypy strict, ESLint, TypeScript checking, and the Vite production build pass.
- Backend and frontend respond together; live WebSocket snapshots include action type, phase, and progress.
- SQLite reports `integrity_check: ok` and zero impossible persisted action states after restart.
- A deterministic seven-day run exercised all four actions. Every agent finished eating and sleeping; 17 rests, 49 meals, and 35 sleeps completed.
- Observed hunger stayed within 8.71–96.84 and energy within 39–100.
- The oldest timed action was 560 simulated minutes and the busiest agent changed actions 23 times in seven days, below the stability guards.

Run the long simulation with:

```powershell
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py
```

## Resume point

Start by reading `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Confirm a clean working tree and rerun all validation commands from `AGENTS.md`.

The next Milestone 2 slice must be explicitly requested. A natural next step is replacing `UnlimitedFoodAccess` with a minimal food resource/inventory flow, but this checkpoint does not authorize economy, buying, jobs, personality, relationships, or Utility AI.
