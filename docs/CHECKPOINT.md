# Checkpoint — Milestone 3A: deterministic persistent personality

Date: 2026-08-27
Base commit: `ffedf4dd5491d1e1c2acb7ca13c8d77365679276` (`feat: add explainable deterministic utility ai`)
Scope status: implementation and validation complete; this checkpoint is ready for a later session.

## Completed

- Added a durable typed `Personality` to every agent with five integer 0–100 traits: sociability, ambition, responsibility, impulsivity, and generosity.
- Added order-independent generation from world seed plus stable agent ID. Seed 2026 produces ten unique, moderately distributed profiles (trait values approximately 17–83), while the same seed reproduces the exact profiles.
- Added five SQLite columns and an additive startup migration. Existing populated worlds are deterministically backfilled from their stored seed; partial schemas retain personality columns that already exist.
- Added a pure `PersonalityInfluence` stage after existing Utility AI base evaluation. It never changes availability, movement, action execution, needs, resources, salary, or events.
- Responsibility and ambition affect `WORK`; responsibility applies smaller maintenance effects to food/recovery candidates and discourages `WANDER` during a valid work window.
- Impulsivity applies a small SHA-256-seeded signal only to candidates within 0.08 of the best base score. It is deterministic for the same seed, agent, simulated minute, and action.
- Sociability and generosity persist and synchronize but intentionally have no behavioral effect until social actions are explicitly implemented.
- Survival pressure smoothly suppresses every personality modifier from hunger 75→95 or energy 25→10 and removes it completely at critical values.
- Extended decision observability with base score, per-trait modifiers, aggregate adjustment, survival scale, and clamped final score. `last_decision` remains transient.
- Updated the selected-resident React panel to show all traits and the base → personality → final breakdown in Portuguese. Phaser remains rendering-only.
- Expanded the long-run validator with per-agent profiles, action choices/time, decision changes, choice entropy, need averages/ranges, final resources, personality influence, and descriptive correlations.

## Validation

- All 84 backend tests pass. Coverage includes trait bounds/distribution, seed and order determinism, different-seed variation, controlled profile counterfactuals, inactive social traits, deterministic impulsivity, survival dominance, explanation arithmetic/bounds, SQLite migration/backfill, persistence/restart, HTTP, WebSocket schema, and all prior behavior.
- Ruff passes for backend source, tests, and validation scripts; mypy strict passes for backend source.
- ESLint, TypeScript strict checking, and the Vite production build pass.
- The known Vite warning remains: the Phaser production chunk is over 500 kB. It is not a correctness regression and code splitting is outside this slice.
- Live browser validation rendered all five traits and six decision candidates with decimal personality modifiers and no final-page console warnings/errors. A transient hot-reload snapshot from the old backend initially lacked `personality`; the React panel now tolerates this additive deployment window until the new snapshot arrives.

## Deterministic long runs (seed 2026)

Both runs use ten agents and five simulated minutes per step. All six existing actions occurred; all ten agents completed eating, sleeping, and work. There were zero invalid decisions, invalid states, committed-action interruptions, duplicate salary payments, deadlocks, critical hunger observations, or critical energy observations after final calibration.

### 30 simulated days

- 43,656 evaluations: 42,798 wander, 248 work, 240 eat, 150 rest, 139 sleep, and 81 buy food.
- 248 completed shifts matched 248 salary payments (297,600 cents). 81 purchases acquired 243 units; 240 were consumed and 3 remained.
- Money reconciled: 72,000 initial + 297,600 salary − 291,600 purchases = 78,000 final cents.
- Hunger remained 0.00–85.78 and energy 44.62–100.00. Maximum committed-action age was 570 minutes; maximum switches for one agent were 177.
- Per-agent completed shifts ranged 23–27, choice entropy 0.0670–0.0753, and average absolute chosen-score personality adjustment 0.00042–0.00781.
- Descriptive correlations over only ten agents were: impulsivity vs decision changes per 1,000 evaluations `+0.4564`, impulsivity vs choice entropy `+0.2842`, responsibility vs completed shifts `−0.8036`, and ambition vs completed shifts `−0.0441`.

Per-agent profile and outcomes (`S/A/R/I/G` = sociability/ambition/responsibility/impulsivity/generosity; `|Δp|` is the average absolute personality adjustment on the chosen score):

| Agent | S/A/R/I/G | Shifts | Buys | Final money | Hunger avg [min–max] | Energy avg [min–max] | `|Δp|` |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: |
| 01 | 53/82/83/60/68 | 24 | 9 | 3,600 | 32.98 [0–84.00] | 74.19 [46.00–100] | 0.00552 |
| 02 | 60/33/27/18/44 | 25 | 8 | 8,400 | 31.99 [0–76.47] | 74.89 [44.75–100] | 0.00042 |
| 03 | 83/66/46/54/56 | 24 | 8 | 7,200 | 32.81 [0–82.25] | 75.05 [44.62–100] | 0.00431 |
| 04 | 76/48/20/75/83 | 27 | 8 | 10,800 | 32.53 [0–77.21] | 73.98 [45.75–100] | 0.00719 |
| 05 | 46/20/76/48/26 | 23 | 8 | 6,000 | 34.20 [0–81.55] | 74.68 [45.62–100] | 0.00355 |
| 06 | 66/56/69/81/30 | 24 | 8 | 7,200 | 32.54 [0–85.78] | 73.96 [44.87–100] | 0.00781 |
| 07 | 17/76/40/37/76 | 25 | 8 | 8,400 | 31.90 [0–81.02] | 74.37 [46.00–100] | 0.00217 |
| 08 | 37/24/60/32/17 | 25 | 8 | 8,400 | 33.10 [0–83.37] | 75.06 [46.75–100] | 0.00159 |
| 09 | 31/59/55/27/39 | 25 | 8 | 8,400 | 33.36 [0–84.35] | 74.44 [45.62–100] | 0.00097 |
| 10 | 27/38/34/69/62 | 26 | 8 | 9,600 | 33.44 [0–80.16] | 73.97 [45.87–100] | 0.00627 |

Per-agent chosen decisions:

| Agent | WANDER | EAT | REST | SLEEP | WORK | BUY_FOOD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 | 4,264 | 24 | 15 | 14 | 24 | 9 |
| 02 | 4,273 | 24 | 14 | 14 | 25 | 8 |
| 03 | 4,298 | 24 | 14 | 14 | 24 | 8 |
| 04 | 4,120 | 24 | 16 | 14 | 27 | 8 |
| 05 | 4,371 | 24 | 13 | 14 | 23 | 8 |
| 06 | 4,385 | 24 | 16 | 14 | 24 | 8 |
| 07 | 4,294 | 24 | 16 | 14 | 25 | 8 |
| 08 | 4,286 | 24 | 14 | 14 | 25 | 8 |
| 09 | 4,298 | 24 | 16 | 14 | 25 | 8 |
| 10 | 4,209 | 24 | 16 | 13 | 26 | 8 |

The direct controlled tests show responsibility/ambition raising or lowering the same `WORK` base score and changing the winner. The raw attendance correlations are intentionally reported rather than treated as causal: over 30 days, travel timing, energy, hunger, money, joint trait combinations, and only 23–27 completed shifts per agent dominate the small ten-agent sample. The result demonstrates bounded individual variation without turning one trait into a guaranteed schedule outcome.

### 100 simulated days

- 147,500 evaluations: 144,629 wander, 811 work, 808 eat, 532 rest, 448 sleep, and 272 buy food.
- 811 completed shifts matched 811 salary payments (973,200 cents). 272 purchases acquired 816 units; 808 were consumed and 8 remained.
- Money reconciled: 72,000 initial + 973,200 salary − 979,200 purchases = 66,000 final cents.
- Hunger remained 0.00–87.67 and energy 43.37–100.00. No need became critical. Maximum committed-action age remained below 12 hours and there were no committed-action interruptions.
- Two agents temporarily reached zero money and recovered; no agent deadlocked or entered critical hunger.

The first 100-day calibration attempt used a 0.03 impulsivity maximum, a 0.12 near-choice margin, and a 0.025 responsibility-maintenance maximum. One agent entered a low-income/high-hunger loop and reached 100 hunger. Tightening those bounds to 0.02, 0.08, and 0.015 respectively removed the regression while preserving controlled counterfactual differences. The results above are from the final parameters.

## Comparison with baselines

Compared with the immediate Milestone 2D base commit `ffedf4d`, the final 30-day run changed from 242 to 248 shifts, 82 to 81 purchases, hunger maximum 85.78 to 85.78, energy minimum 45.00 to 44.62, and final money 67,200 to 78,000 cents. At 100 days it changed from 808 to 811 shifts, 270 to 272 purchases, hunger maximum 89.77 to 87.67, energy minimum 44.12 to 43.37, and final money 69,600 to 66,000 cents. Core sustainability and safety remain intact.

The older ordered-rule baseline `131551b` completed 288 shifts and 70 purchases in 30 days, reached hunger 99.08 and energy 38.25, and ended with 165,600 cents. Milestone 3A retains the Utility AI baseline's healthier need profile while adding bounded character-dependent choices.

Run validation with:

```powershell
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py --days 30 --compact
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py --days 100 --compact
```

## Intentional boundaries and limitations

- No new action or event type was added.
- No mood, sociability dynamics, relationships, affinity, encounters, conversations, memories, visits, social events, market changes, careers, LLMs, or external APIs were added.
- Sociability and generosity are durable dormant inputs, not placeholder social behavior.
- Personality has no separate event stream and decision history remains non-persistent by design.
- Aggregate trait/outcome correlations from ten agents are descriptive and confounded; controlled counterfactual tests are the causal acceptance check for score influence.

## Resume point

Start by reading `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Confirm the recorded commit and a clean worktree, then rerun the full validation commands if changing behavior.

Milestone 3A is complete. Do not begin mood, sociability behavior, relationships, conversations, memories, new social actions, or economy expansion without an explicit request.
