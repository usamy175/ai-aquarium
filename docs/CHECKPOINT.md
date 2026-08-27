# Checkpoint — Milestone 2.3: minimal food resources and market

Date: 2026-08-27
Scope status: complete and fully validated; commit is recorded in repository history.

## Completed

- Added persistent `money_cents` and `food_units` to every agent, with configurable initial values and additive SQLite migration.
- Added `FoodMarketPolicy` and `AgentResourceService` as the single boundary for fixed-price purchase and food-consumption mutations.
- Added typed, mutually exclusive `BUY_FOOD`: a hungry agent without food travels to Mercado Coral, spends 10 simulated minutes buying a three-unit package, pays once, and receives the package once.
- Replaced unlimited food access: `EAT` is unavailable without stock and consumes exactly one real unit when its timed action completes.
- Extended the rule selector so sleep/rest retain priority, hunger chooses eat or buy according to resources, and unaffordable purchases are never selected.
- Added structured purchase, failure, consumption, low-money, and low-food events with before/after metadata. Threshold events occur only on crossings.
- Added money, food, buying activity, and economic feed descriptions to the selected-agent interface.
- Added persistence and restart coverage before, during, and after market travel, purchase execution, and food consumption.

## Economic policy

- Initial balance: 7,200 cents (R$ 72.00) per agent by default.
- Initial food: zero units by default.
- Food price: 1,200 cents per unit; purchases use fixed packages of three units (3,600 cents).
- One food unit recovers 70 hunger points over a 20-minute `EAT` action.
- Market supply is unlimited and prices never change.
- There is no income yet. After money and food are exhausted, hungry agents remain in a valid state and continue normal non-economic behavior.

All values above are configurable through `AQUARIUM_*` settings.

## Validation snapshot

- All 46 tests pass, preserving the previous 32 tests and adding resource, market, event, migration, transport, idempotency, and restart coverage.
- Ruff, mypy strict, ESLint, TypeScript checking, and the Vite production build pass.
- Backend/frontend integration and HTTP/WebSocket resource synchronization pass.
- SQLite reports integrity success after migration and restart, with no negative resources or impossible action states.
- A deterministic 12-day simulation exercised all five actions. Ten agents made 20 purchases, bought and consumed exactly 60 food units, spent exactly the initial 72,000 aggregate cents, and ended consistently with zero money and zero food.
- Hunger remained within 8.71–100 and energy within 38.25–100. No timed action exceeded 575 simulated minutes and no action was stuck.

Run the prolonged simulation with:

```powershell
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py
```

## Intentional boundaries

There is no job, work action, salary, recurring income, profession, bank behavior, debt, transfer, limited market stock, dynamic pricing, production chain, personality, relationship, social memory, full Utility AI, LLM, or streaming integration.

## Resume point

Start by reading `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Confirm a clean working tree and rerun all validation commands.

The next explicitly requested Milestone 2 slice may add work and income generation. Do not add jobs, salaries, or later behavior without that explicit request.
