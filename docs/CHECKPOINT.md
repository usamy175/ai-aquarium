# Checkpoint — Milestone 2.4: employment and sustainable basic economy

Date: 2026-08-27
Scope status: complete and fully validated; commit is recorded in repository history.

## Completed

- Added deterministic persistent employment fields: profession, workplace, shift start/end, integer-cent salary, current work day, and last paid work day.
- Added `EmploymentService` for work-window calculations and idempotent salary payment, separate from decision selection and action orchestration.
- Added typed `WORK` with physical travel to Ateliê Central, early-arrival waiting, late-arrival remaining duration, timed progress, and mutually exclusive execution.
- Added rule-based work selection without introducing Utility AI. Critical sleep, food consumption, affordable purchases, and needed rest precede work, while unaffordable hunger with safe energy does not deadlock employment.
- Added one payment only after a completed shift. `last_paid_work_day` and the existing one-shot action marker prevent duplicate salary after restart or repeated completion.
- Added structured commute, work-start, work-finish, and salary events with work day, duration, salary, and balance metadata.
- Added profession, workplace, schedule, salary, work state, and progress to the selected-agent interface and Portuguese event feed.
- Added additive SQLite migration and restart coverage during commute, early waiting, active work, and after payment.

## Default work policy

- Workplace: Ateliê Central.
- Deterministic professions: Artesão, Assistente, Operador, and Organizador.
- Departure window starts at 07:00; shift is 08:00–16:00.
- A shift may be selected up to two simulated hours after its start. Late arrivals work the remaining scheduled time.
- Salary: 1,200 cents (R$ 12.00) per completed daily shift.
- No payment is made for an incomplete or missed shift.

Schedule, grace window, commute lead, and salary use `AQUARIUM_*` settings.

## Validation snapshot

- All 60 tests pass, preserving the previous 46 and adding schedule, priority, commute, waiting, execution, payment, idempotency, persistence, restart, and deadlock coverage.
- Ruff, mypy strict, ESLint, TypeScript checking, and the Vite production build pass.
- Backend/frontend integration, HTTP, WebSocket, and live work fields pass.
- SQLite reports integrity success after additive migration and restart, with no invalid work/resource states or duplicate event sequences.
- A deterministic 30-day simulation exercised all six actions. All ten agents ate, slept, and worked.
- 288 shifts completed and exactly 288 salaries were paid: 345,600 cents of income, with zero duplicate payments.
- 70 purchases acquired 210 food units; exactly 210 units were consumed. Purchase spending was 252,000 cents.
- Aggregate money reconciled exactly: 72,000 initial + 345,600 salary − 252,000 purchases = 165,600 final cents.
- Per-agent observed balance stayed between 4,800 and 18,000 cents. No agent reached zero money; all reached zero food between purchases without becoming stuck.
- Hunger stayed within 8.71–99.08 and energy within 38.25–100. The oldest timed action was 580 simulated minutes; no action was stuck and no invalid state was observed.

Run the prolonged simulation with:

```powershell
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py
```

## Problem found and resolved

The previous long-run money invariant assumed purchases were the only monetary mutation. Employment correctly broke that old assertion. The invariant was upgraded to conservation across all authorized flows: initial balance plus structured salary income minus structured purchase cost must equal the final aggregate balance. The 30-day run satisfies this exactly.

## Intentional boundaries

Jobs are fixed and assigned at world creation. There is no hiring, dismissal, unemployment transition, career, promotion, multiple companies, tax, rent, bank behavior, loan, debt, transfer, inflation, limited supply, dynamic pricing, personality, relationship, social memory, full Utility AI, LLM, or streaming integration.

## Resume point

Start by reading `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Confirm a clean working tree and rerun all validation commands.

Do not add Utility AI, personality, relationships, or a later Milestone 2 slice without an explicit request.
