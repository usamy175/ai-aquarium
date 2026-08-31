# Checkpoint — Milestone 4B emergent residential mobility

Date: 2026-08-30

Implementation base: `722fa4a0029dfe9b67ee7194ff4d1aea94509742` (`feat: add emergent personal economy`).

Scope status: Milestone 4B is complete. It adds periodic explainable residential evaluation, sustainable upgrades, pressure-driven downgrades, a real shared-home/profile transition, moving expense, persistence, one structured event, analytics, and selected-agent presentation. Milestone 4A accounting, Utility AI, personality, mood, goals, employment, social systems, deterministic execution, SQLite, HTTP, and WebSocket remain authoritative. There is no explicit class, owned/buyable property, loan, debt, financing, prestige, romance, own company, dynamic career, LLM, live, or Shorts integration.

## Architecture and decision contract

- `economy.py` remains the owner of the five existing cost/comfort profiles and now evaluates housing every seven simulated days. `resources.py` remains the sole money mutator; `simulation.py` only orchestrates and publishes.
- Evaluation uses deltas from persisted cumulative income, food expense, recurring expense, and missed-expense counters. It also reads current recurring cost, comfort, reserve days, critical needs, cooldown, and the active personal goal. A single high balance cannot create an upgrade.
- Stable and pressure histories are persisted. An upgrade considers only the next profile after three consecutive stable periods, at least 90 reserve days before moving, at least 84 projected days afterward, projected recent-income coverage of at least 1.05, and an affordable move. Active incomplete `BUILD_SAVINGS` adds one stable period and 21 projected reserve days of caution.
- A downgrade considers only the next cheaper profile after two pressure periods. Pressure is a recent missed charge, reserve at or below 28 days, or recent operating deficit while reserve is below 42 days. A savings goal never blocks this necessary direction.
- Hunger at least 95 or energy at most 10 defers movement. Every move preserves one 3,600-cent food package, costs 500 cents, and starts a 42-day cooldown. Movement is adjacent-only, so agents cannot repeatedly optimize small differences.
- The five physical homes are shared residential profile locations. `home_id`, cost, and comfort change atomically without displacing another agent. There is no ownership or capacity rule and no class/prestige meaning.
- No `MOVE_HOME` action exists. Relocation is a planned periodic economic transition, not a physical activity with duration/effects. This avoids coupling housing to action commitment or interrupting survival/work.
- `HousingEvaluation` persists why the agent changed or stayed: recent income/expense/misses, stable/pressure periods, current/candidate home, projected cost/surplus/coverage, reserve and cash before/after, moving cost, goal context, cooldown, decision, and reason codes. `STAY` produces no event. A change produces one `HOME_CHANGED` with direction and economic metadata.

## Persistence, idempotency, and interface

- Snapshot schema is v0.7 and economy schema version is 2. Additive SQLite fields store moving expense, mobility activation, last evaluation period, accounting baselines, stability/pressure counters, change count, and JSON for the last evaluation/change.
- Existing 4A worlds retain all prior accounting and start mobility history at migration time. No historical evaluation, change, income, expense, bond, goal, or event is fabricated or reset.
- `last_housing_evaluation_period` makes each evaluation period exactly once. Agent state, new home/profile, moving expense, last evaluation/change, and `HOME_CHANGED` persist in the repository transaction with all other world state.
- Restart tests cover immediately before and after a move, repeated evaluation of the same period, and the next recurring charge. The next charge uses the new housing cost exactly once.
- The Portuguese selected-agent panel shows current residence, housing and total periodic cost, comfort, authoritative stay/change explanation, projected coverage and expense delta, last move, and total move count. It performs no economic calculation.

## Controlled counterfactuals

- Three stable periods plus sufficient reserve/income move a resident from Casa Aurora to Casa Sol and charge exactly one configured move.
- A resident with 50,000 cents but recent income below expenses stays; the explanation records insufficient stability and unsustainable projected cost.
- Two missed/pressured periods move a resident from Casa Lago to Casa Ipê and reduce weekly cost by 100 cents.
- Critical hunger blocks an otherwise eligible move for that evaluation period.
- The 42-day cooldown blocks an immediate second upgrade even when test state is otherwise favorable.
- An incomplete `BUILD_SAVINGS` goal delays a discretionary upgrade but does not block a required downgrade.
- SQLite restart before/after the transition preserves the last explanation and prevents a second charge/event; the next recurring period bills the new profile.

## Calibration rationale

The first integrated 100-day run used a 1,200-cent move. No downgrade occurred even for residents with repeated misses because a one-step saving of 50–100 cents per week required 84–168 days merely to repay the move. The expensive transition trapped pressured agents behind its own cost; the altered residential/social trajectory also produced one prolonged critical-hunger episode. This was a causal design error, not an unattractive distribution.

The minimal correction changed only the configurable moving cost to 500 cents. Its payback is 35–70 days for an adjacent downgrade, still material relative to weekly housing cost, while the food-package reserve, two-period pressure evidence, survival gate, one-step limit, and 42-day cooldown remain intact. No salary, food price, work rule, need rate, Utility AI score, goal effect, personality, mood, social formula, bond threshold, or encounter rule was calibrated.

## Deterministic multi-seed simulations — 30 days

| Seed | Up | Down | Never moved | Avg housing / comfort | Misses | Min money | Hunger max / energy min | Shifts / purchases / conversations |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 17 | 3 | 0 | 7 | 470 / 65.6 | 1 | 2,700 | 88.90 / 41.37 | 251 / 81 / 212 |
| 404 | 2 | 0 | 8 | 470 / 65.6 | 3 | 1,000 | 100.00 / 40.62 | 246 / 82 / 207 |
| 9001 | 1 | 0 | 9 | 455 / 64.4 | 2 | 1,100 | 89.77 / 41.12 | 253 / 81 / 219 |
| 2026 | 1 | 1 | 8 | 450 / 64.0 | 4 | 1,400 | 88.72 / 41.50 | 252 / 84 / 219 |

Across the four runs there were seven upgrades and one downgrade; 7–9 of ten agents stayed in their original residence. Every run had zero balance, duplicate salary/recurring/move, invalid state, committed/social interruption, or deadlock. Seed 404 reproduced its documented pre-4B bounded hunger-100 limitation for one agent (77 five-minute observations); it was not caused by a move during critical need and recovered without inconsistency.

Compared with the 4A seed-2026 30-day baseline, the final run kept 252 shifts and 36 paid/4 missed recurring periods, changed purchases from 81 to 84 and conversations from 221 to 219, raised maximum hunger from 87.67 to 88.72, kept minimum energy at 41.50, and lowered observed minimum money from 1,900 to 1,400 because two genuine move costs were paid.

## Deterministic seed 2026 — 100 days

- Three upgrades, one downgrade, and seven agents that never moved. Final homes: Casa Aurora 2, Casa Ipê 2, Casa Lago 3, Casa Sol 1, Casa Cedro 2.
- Average housing cost 465 cents/period, average comfort 65.2, average balance 15,640 cents, average reserve 138.03 days, final balance range 1,350–49,900, and balance population dispersion 16,106.94 cents.
- Minimum observed money 350 cents, minimum reserve 3.27 days, 109 paid recurring periods, 31 explicit misses, and 2,000 cents in four moving costs. No agent reached zero.
- Hunger maximum 88.72 and energy minimum 40.88; zero critical observations.
- 845 completed shifts, 273 purchases, and 657 conversations. Goals: 81 completed and 7 abandoned; all 7 abandonments were `BUILD_SAVINGS`.
- Social distribution stayed emergent: 20 positive, 1 neutral, and 24 negative affinities; formal states were 41 neutral, 3 friends, and 1 rival. No social rule was changed.
- Zero duplicate salary, recurring charge, home change, or goal terminal; zero invalid domain/decision/social observation; zero committed/social interruption; zero deadlock or stuck action/interaction.

Compared with 4A, shifts stayed exactly 845; purchases changed +2, conversations +10, paid recurring periods −2, misses +2, goal completions +4, and abandonments −4. Maximum hunger was unchanged, minimum energy changed by −0.49, and minimum observed money improved from 250 to 350 cents. These are indirect deterministic trajectory changes from real home locations/costs, not alterations to existing decision or social formulas.

## Emergent trajectories

- Agent 07 followed `higher income → reserve → sustainable upgrade`: at day 22 it moved Casa Ipê → Casa Lago after three stable periods, recent coverage 1.3913, reserve 158.20 days before and 135.47 after the 500-cent move. It ended with 49,900 cents and 410.94 reserve days.
- Agent 09 upgraded Casa Sol → Casa Ipê around day 50 and Casa Ipê → Casa Lago around day 98, separated by more than the 42-day cooldown. The second decision had seven stable periods, coverage 1.1180, reserve 278.60 before and 241.71 after; it ended with 32,350 cents and 266.41 days.
- Agent 08 followed `persistent pressure → downgrade → partial recovery`: after two pressure periods and a recent missed charge it moved Casa Lago → Casa Ipê on day 21, lowering periodic expense by 100. Coverage projected to 1.0141 and reserve changed from 35.41 to 35.47 after the move; it ended at 36.87 days. Continued misses show that housing alone did not script a full recovery.

## Validation and current limitations

- Backend: 144 tests pass. Ruff and mypy strict pass after the long-run reporting helper is included. Frontend: 6 tests pass; ESLint, TypeScript strict, and Vite build pass. The Starlette/httpx deprecation and large Phaser bundle warning remain non-blocking.
- Live validation used a fresh isolated SQLite world. `/api/health` returned `ok`; `/api/world` returned snapshot v0.7 with seed 2026 and ten agents; backend logs confirmed accepted `/ws` connections, and the React client remained `Ao vivo` while state advanced. The real in-app browser showed the current home, housing/period costs, comfort, last evaluation explanation, projected coverage/expense delta, and last-change history without layout defects. Browser console warnings/errors: zero.
- SQLite validation returned `integrity_check=ok`, zero foreign-key violations, ten agents, all 12 additive mobility columns, and a persisted last housing evaluation for all ten agents. The accelerated live world was used only for transport/presentation checks; its deliberately coarse clock was not used as a behavioral calibration result.
- The evaluator uses one recent seven-day aggregate, not a transaction ledger or income forecast model. Large clock jumps advance conservatively by one observed history step because intervening cash-flow timing cannot be reconstructed.
- A downgrade reduces future cost but cannot guarantee recovery; salaries, food, scheduling, goals, and encounters remain autonomous. Missed expenses still do not create debt, arrears, eviction, or welfare.
- Shared profiles have no capacity or ownership. Housing does not affect personality, salary, social prestige, compatibility, or formal bonds. Comfort still affects only moderate sleep recovery.

Resume from the dedicated Milestone 4B commit recorded by `git log -1`. Confirm a clean Git tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file before any later milestone.
