# Checkpoint — Milestone 2D: explainable deterministic Utility AI

Date: 2026-08-27
Scope status: implementation complete and validated; commit recorded in repository history after the checks below.

## Completed

- Replaced the rigid ordered selector with `UtilityDecisionEngine` and one candidate object for each existing action: `WANDER`, `EAT`, `BUY_FOOD`, `REST`, `SLEEP`, and `WORK`.
- Added continuous, normalized 0–1 considerations for hunger, fatigue, circadian sleep pressure, resource availability, affordability, schedule urgency, readiness, and financial need. Parameters and weights are centralized in `UtilityParameters`.
- Added explicit typed unavailability reasons for no food, existing food stock, insufficient funds, and closed work window. Unavailable actions have no score and cannot be selected.
- Added deterministic first-candidate tie resolution. Candidate evaluation is pure and has no action effects, movement, resource mutation, payment, or event publication.
- Added transient `DecisionEvaluation` observability to authoritative snapshots: all candidates, scores, considerations, availability, reasons, evaluation time, and chosen action. Only the latest evaluation is retained and it is not stored in SQLite.
- Preserved the existing action executor and commitment behavior. Utility AI evaluates while an agent is wandering; timed actions cannot be interrupted until completion, providing hysteresis without oscillation.
- Added continuous work urgency inside the already-valid schedule window without moving employment rules into the decision engine.
- Added a Portuguese Utility AI panel to the selected resident view. It ranks candidates, highlights the chosen action, shows scores/considerations, and explains unavailable actions. React only renders backend evaluation data.
- Expanded the long-run validator with decision counts, average candidate scores, unavailable reasons, per-agent choices, time by action, switches, interruptions, critical-need observations, invalid evaluations, stuck actions, and resource invariants.

## Validation

- All 72 backend tests pass. Coverage includes score bounds, all six controlled action scenarios, explicit unavailable reasons, impossible-action exclusion, deterministic repeatability/ties, pure evaluation, action commitment, transient debug state, restart behavior, economy, persistence, events, clock, and movement.
- Ruff, mypy strict, ESLint, TypeScript checking, and the Vite production build pass.
- The Vite build retains the known Phaser bundle-size warning; it is not a correctness failure and code splitting is outside this slice.
- No database migration was needed. Existing durable state remains compatible; `last_decision` intentionally resets to `null` on process restart until the next free-agent evaluation.
- Live HTTP and WebSocket validation passed against the running backend/frontend. The selected-agent panel rendered six candidates, exactly one highlighted choice, Portuguese unavailable reasons, live clock changes, and no browser console errors.
- The active SQLite world passed `PRAGMA integrity_check` and `foreign_key_check`, with ten agents and no duplicate event sequence.

## Long-run results

Both deterministic runs used seed 2026, ten agents, and five simulated minutes per step.

### 30 simulated days

- 44,244 evaluations; chosen actions: 43,389 wander, 242 work, 241 eat, 152 rest, 138 sleep, and 82 buy food.
- All six actions occurred; all ten agents completed eating, sleeping, and working.
- 242 shifts and exactly 242 salary payments produced 290,400 cents. 82 purchases cost 295,200 cents and acquired 246 units; 241 units were consumed and 5 remained.
- Aggregate money reconciled: 72,000 initial + 290,400 salary − 295,200 purchases = 67,200 final cents.
- Hunger stayed at 0.00–85.78 and energy at 45.00–100.00. There were no critical-need observations.
- Maximum committed-action age was 570 simulated minutes; maximum switches for one agent were 175. There were zero committed-action interruptions, duplicate salaries, invalid evaluations, or invalid resource/work states.

### 100 simulated days

- 147,122 evaluations; chosen actions: 144,264 wander, 808 work, 807 eat, 523 rest, 450 sleep, and 270 buy food.
- All six actions and all ten agents remained active across eating, sleeping, and work.
- 808 shifts and exactly 808 salary payments produced 969,600 cents. 270 purchases cost 972,000 cents and acquired 810 units; 807 were consumed and 3 remained.
- Aggregate money reconciled: 72,000 initial + 969,600 salary − 972,000 purchases = 69,600 final cents.
- Hunger stayed at 0.00–89.77 and energy at 44.12–100.00. There were no critical-need observations.
- Maximum committed-action age was 585 simulated minutes; maximum switches for one agent were 581. There were zero committed-action interruptions, duplicate salaries, invalid evaluations, or invalid resource/work states.

The 98% `WANDER` share in evaluation counts is expected because a free wandering agent is rescored every five simulated minutes. It is not equivalent to occupied time: over 100 days, wandering used 735,580 of 1,440,000 aggregate agent-minutes (51.1%), while work used 29.1% and sleep 15.5%. No action monopolized agent time, and per-agent profiles remained close without being identical because travel destinations differ deterministically.

## Comparison with baseline `131551b`

The baseline 30-day ordered-rule run completed 288 shifts, paid 345,600 cents, bought and consumed 210 food units in 70 purchases, ended with 165,600 cents, reached hunger 99.08, and reached energy 38.25. The final Utility AI run completed 242 shifts and paid 290,400 cents, bought 246 units in 82 purchases, consumed 241, and ended with 67,200 cents.

Utility AI therefore worked about 16% fewer shifts and made about 17% more purchases, keeping a smaller cash reserve while improving the observed worst needs: maximum hunger fell from 99.08 to 85.78 and minimum energy rose from 38.25 to 45.00. Over 100 days the loop remained solvent in aggregate (69,600 final cents), although one agent temporarily reached zero money. It recovered without critical hunger or deadlock. This is acceptable for the current fixed-price, fixed-salary boundary, but per-agent liquidity should be watched when later routine constraints are introduced.

During final validation, making the wander-calming signal reuse the stronger critical-sleep score caused one agent to remain critically hungry during the 100-day run. The change increased sleep time and reduced work attendance. Restoring the narrower physical/circadian calm signal removed the regression while leaving the `SLEEP` candidate's critical safety pressure intact; the repeated 30/100-day results above are from the corrected final code.

Run either duration with:

```powershell
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py --days 30
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py --days 100
```

## Intentional boundaries

This slice adds no new action type and no personality, mood, sociability, relationships, conversations, memory, visit behavior, market pricing, limited supply, hiring, dismissal, careers, debt, banking behavior, LLM, external AI API, or streaming integration. Decision histories are not persisted and do not generate feed events.

## Resume point

Start by reading `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Confirm a clean working tree and rerun all validation commands.

Milestone 2D is complete. Do not begin mood/sociability, new actions, personality, relationships, or any later milestone without an explicit request.
