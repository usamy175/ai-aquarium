# Checkpoint — Milestone 4A emergent personal economy

Date: 2026-08-29

Implementation base: `864ef090a9cb40b169a40fa4ad8e032083be5193` (`feat: add persistent personal goals`).

Preserved social calibration: `94c18befafea2dc6bcbe5790ae58cdf12586d09e`, tagged `milestone-3b-calibrated`; `milestone-3b-social-foundation` remains unchanged.

Scope status: Milestone 4A adds personal accounting, weekly housing/basic recurring expenses, housing comfort, reserve pressure, additive persistence, structured events, analytics, and compact selected-agent presentation. It adds no class enum, company ownership, loans/debt, protected savings account, property trading, career/promotion, romance, reputation, investment, LLM, or new action.

## Architecture and accounting

- `economy.py` owns deterministic housing profiles, due-period calculation, reserve transitions, and the bounded sleep-comfort multiplier. `resources.py` remains the sole money mutator. `SimulationEngine` orchestrates and publishes events; FastAPI/React remain rule-free.
- Every seven simulated days an agent owes a configurable 250-cent basic maintenance/utilities charge plus housing: Casa Aurora 400/comfort 60, Casa Ipê 500/68, Casa Lago 600/76, Casa Sol 450/64, and Casa Cedro 300/52 cents/comfort. Total recurring cost is therefore 550–850 cents.
- Liquid balance, cumulative salary income, food expense, paid recurring expense, total expense, reserve days, and net worth are separate snapshot fields. Reserve days are `balance × period days / recurring cost`. With no owned assets or debt, 4A net worth intentionally equals liquid cash.
- `last_recurring_expense_period` makes each paid or missed period exactly once. A charge never makes balance negative. It becomes a typed miss if funds are insufficient or payment would leave less than one 3,600-cent food package; the miss does not create debt, retry, eviction, or action lock.
- `FINANCIAL_RESERVE_LOW` is a persistent, rearmed transition at 14 reserve days. It emits once on entry and silently clears after recovery. Routine balances remain snapshot state rather than event spam.
- Housing comfort affects only sleep recovery through `0.96 + 0.08 × comfort/100`; it has no asset value or social-prestige meaning.

## Utility AI and goals

- The existing `WORK.financial_need` consideration now reads reserve days against a centralized 85-day contextual target at its unchanged 0.25 weight. No new modifier layer or action was added, and the complete consideration remains visible in `last_decision`.
- Goal selection reads the same reserve context. `BUILD_SAVINGS` itself remains exactly a current-liquid-balance target: recurring charges and food purchases can reduce visible progress, and there is still no protected account.
- Controlled counterfactuals show that identical balances with different reserve days produce ordered work pressure, while critical hunger still selects `EAT`. Availability, salary, schedules, action effects, partner ranking, affinity, mood, and committed-action lifecycle are unchanged.

## Calibration rationale

The first 100-day implementation paid every affordable charge immediately and used a 70-day work-reserve target. It produced three critically hungry agents: a due charge could leave less than one food package, making survival temporarily unaffordable. Raising pressure alone to 85 days reduced but did not remove that ordering failure. The final minimal correction protects one purchasable food package when applying non-food recurring charges and records the charge as missed. No food price, salary, social formula, encounter rule, need rate, goal effect, or target was tuned to force attractive distributions.

## Deterministic simulations

### Seed 2026 — 30 days

- 252 paid shifts, 81 food purchases, 221 conversations, 36 recurring payments, and 4 explicit misses.
- Hunger maximum 87.67, energy minimum 41.50, money minimum 1,900 cents, and reserve minimum 15.65 days; zero critical observations and zero balances.
- Mean cumulative income 34,230 cents, expenses 31,665, balance/net worth 9,765, and final reserve 97.02 days.
- Forty-four of 45 pairs interacted. Affinity was 26 positive/0 neutral/18 negative records, range −8.15..+10.95, mean +0.32, with 1–14 conversations per interacting pair and sociability/conversation correlation 0.8732. All 44 recorded formal states were neutral.
- No duplicate salary/expense/goal terminal, invalid state/decision/social observation, deadlock, committed interruption, social interruption, or stuck action.

### Seed 2026 — 100 days

- 845 paid shifts, 271 purchases, 647 conversations, 111 recurring payments, 29 explicit misses, 77 goals completed, and 11 abandoned.
- Hunger maximum 88.72, energy minimum 41.37, money minimum 250 cents, reserve minimum 2.69 days, and zero critical observations or zero balances.
- Mean cumulative income 114,660 cents, expenses 105,295, final balance/net worth 16,565, and final reserve 159.79 days. Paid recurring expenses totaled 77,350 cents.
- All 45 social pairs interacted. Affinity range was −11.96..+33.28, mean +1.04, with 24 positive, 0 neutral, and 21 negative pairs; conversations per pair ranged 3–44 and sociability/conversation correlation was 0.9514.
- Final formal states were 40 neutral, 4 friendships, and 1 rivalry. All 11 goal abandonments remained `BUILD_SAVINGS`; completions were 6 savings, 16 exploration, 16 wellbeing, 23 social connection, and 16 work stability.
- There were zero duplicate salary/expense/goal terminal, invalid state/decision/social observation, deadlock, committed/social interruption, or stuck interaction.

### Final per-agent economy at day 100

| Agent | Home cost | Income | Expenses | Balance / net worth | Reserve | Misses | Shifts | Purchases | Conversations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 01 | 650 | 101,400 | 106,000 | 2,600 | 28.00 d | 6 | 78 | 28 | 131 |
| 02 | 750 | 113,100 | 107,700 | 12,600 | 117.60 d | 0 | 87 | 27 | 145 |
| 03 | 850 | 133,500 | 109,100 | 31,600 | 260.24 d | 0 | 89 | 27 | 164 |
| 04 | 700 | 102,000 | 102,800 | 6,400 | 64.00 d | 6 | 85 | 27 | 174 |
| 05 | 550 | 105,300 | 104,900 | 7,600 | 96.73 d | 0 | 81 | 27 | 111 |
| 06 | 650 | 101,400 | 103,050 | 5,550 | 59.77 d | 5 | 78 | 27 | 156 |
| 07 | 750 | 152,000 | 107,700 | 51,500 | 480.67 d | 0 | 95 | 27 | 79 |
| 08 | 850 | 97,200 | 101,450 | 2,950 | 24.29 d | 9 | 81 | 27 | 109 |
| 09 | 700 | 138,000 | 107,000 | 38,200 | 382.00 d | 0 | 92 | 27 | 109 |
| 10 | 550 | 102,700 | 103,250 | 6,650 | 84.64 d | 3 | 79 | 27 | 116 |

Daily trajectories show genuine divergence rather than fixed housing determinism: agent 07 grew from a 5,200-cent sampled minimum to 51,500, while agent 08 ranged from 550 to 8,400 and ended at 2,950. Agents 03 and 09 also accumulated large reserves despite higher recurring cost; income and action history, not housing alone, dominate the outcome.

Compared with the supplied 3E 100-day baseline, 4A produced +10 shifts (845 vs 835), +1 purchase (271 vs 270), −12 conversations (647 vs 659), −1.05 maximum hunger, equal minimum energy, +3 goal completions, and +2 abandonments. The minimum liquid balance fell from 2,400 to 250 cents because periodic expenses are now real, but the survival reserve prevented insolvency and critical hunger.

## Multi-seed 30-day check

Seeds 17, 404, and 9001 completed with 251–255 shifts, 81–82 purchases, 207–218 conversations, 37–39 recurring payments, 1–3 misses, zero duplicate payments, zero balances, zero invalid states, zero interruptions, and no deadlocks. Minimum money was 1,000–2,700 cents and average final balance/net worth was 9,205–9,880 cents.

Seeds 17 and 9001 had no critical needs. Seed 404 recorded one bounded hunger-100 episode (77 five-minute observations) despite retaining a non-negative balance and later recovering; it had no deadlock, stuck action, duplicate, or inconsistency. This is recorded as a current scheduling/affordability limitation rather than hidden by changing food, salary, or need parameters after observing the seed.

## Persistence, events, and UI

- Snapshot schema is v0.6. Additive agent columns cover housing, periodic timing/idempotency, cumulative accounting, missed count, reserve latch, and economy version. Existing worlds begin their first period at migration time and retain all prior state; historical accounting is not fabricated.
- Exact restart tests cover immediately before/at/after a due boundary for both payment and miss. Reload preserves counters and prevents a second application.
- Events are `RECURRING_EXPENSE_PAID`, `RECURRING_EXPENSE_MISSED`, and transition-only `FINANCIAL_RESERVE_LOW`, all with integer-cent metadata and simulated period.
- The selected-agent panel renders Saldo, Renda, Despesas, Reserva, Moradia, Custo moradia, and Patrimônio líquido from authoritative snapshots, plus readable Portuguese economic events.

## Validation and limitations

- Backend: 137 tests pass; Ruff and mypy strict pass. Frontend: 6 tests pass; ESLint, TypeScript strict, and Vite build pass. The known Starlette TestClient/httpx deprecation and large Phaser bundle warning are non-blocking.
- Isolated live validation returned HTTP snapshot v0.6 with ten agents and all economic fields, maintained the browser WebSocket status `Ao vivo`, rendered the compact economic block without clipping or redesign, and produced no browser-console warning/error. SQLite reported `integrity_check = ok`, zero foreign-key violations, ten agent rows, and all 12 additive economy columns.
- A missed recurring expense is counted but does not accumulate debt or cause eviction; later milestones must not infer an obligation ledger from the count.
- Income/expense totals begin at 4A activation for migrated worlds. Housing is assigned, not owned, so net worth has no property value.
- Financial reserve is derived, not a second account. `BUILD_SAVINGS` remains exposed to ordinary spending.
- Seed 404's brief 30-day critical hunger shows that the minimal daily work/food scheduler can still have rare timing stress outside seed 2026. Loans, welfare, extra employers, price changes, and advanced economic safety nets remain out of scope.

Resume from the dedicated Milestone 4A commit recorded by `git log -1`. Confirm a clean Git tree, read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file, then scope any later milestone separately.
