# Checkpoint — Milestone 3E persistent personal goals

Date: 2026-08-29

Implementation base: `1d8e31abe390f62d1b61245194d5dcd33e144b15` (`feat: add persistent dynamic mood`).

Preserved social calibration: `94c18befafea2dc6bcbe5790ae58cdf12586d09e`, tagged `milestone-3b-calibrated`; social foundation tag `milestone-3b-social-foundation` remains unchanged.

Scope status: Milestone 3E implementation, additive migration, controlled and restart tests, multi-seed validation, deterministic seed-2026 30/100-day runs, and real frontend/backend integration are complete. No later economy, career, class, property, romance, group, reputation, dialogue, or LLM system is included.

## Architecture and catalog

- `goals.py` owns deterministic contextual selection, explicit targets, progress, minimum duration, deadline/stall abandonment, replacement delay, and per-type cooldown. `goal_influence.py` owns only pure score adjustment. `SimulationEngine` advances lifecycle and publishes significant transitions. The existing Action System remains the sole executor.
- `BUILD_SAVINGS` tracks current integer-cent balance toward a reserve 4,000–7,000 cents above the balance at selection. `SOCIAL_CONNECTION` counts 8–12 completed conversations. `WORK_STABILITY` counts 7–10 paid completed shifts. `PERSONAL_WELLBEING` accumulates 4–7 days of simulated minutes with hunger at most 75 and energy at least 35. `EXPLORE_SOCIAL_NETWORK` counts 4–6 distinct completed-conversation partners.
- Selection considers money, needs, mood, known relationships, recent bounded social memories, previous goal, and all five existing traits where the interpretation is natural. Stable SHA-256-derived variation separates close candidates. There is no global RNG, rigid trait mapping, input-order dependency, or population quota.
- Goals have type-specific minimum durations of 4–6 days and deadlines of 18–24 days. A terminal goal remains visible for a two-day replacement delay; the same type has a 12-day cooldown. Completion requires both the target and minimum duration. Abandonment is limited to deadline or post-minimum-duration lack of progress.
- Snapshot schema is v0.5. The current goal, selection count, next-selection timestamp, repeat cooldowns, distinct partner IDs, terminal status/reason, and lifecycle timestamps are persisted atomically. Stable goal IDs and terminal state prevent duplicate completion after restart.

## Utility AI and mood integration

- The decision pipeline is `base → personality → mood → goal → final`. Each candidate exposes `goal_adjustment` and `goal_scale` separately; unavailable candidates remain unavailable.
- Maximum raw goal effects are +0.06 `WORK` for savings, +0.055 `SOCIALIZE` for social connection, +0.055 `WORK` for stability, +0.045 `SOCIALIZE` for exploration, +0.04 scaled by current need for wellbeing maintenance, and −0.02 `WANDER` while saving.
- Hunger/energy pressure uses the same smooth survival boundary as personality and mood, reducing goal influence to zero at hunger 95 or energy 10. Goals neither interrupt committed actions nor change work eligibility, economic mutations, social partner discovery, affinity, FRIEND/RIVAL criteria, or action effects.
- Controlled counterfactuals prove that an otherwise identical financial goal adds exactly +0.06 to an available `WORK` score, its no-goal twin receives no bonus, and both choose `EAT` with zero goal adjustment under critical hunger. An active exploration goal adds +0.045 only to the already-available `SOCIALIZE` candidate.
- Completing a goal may apply the existing centralized small `+4` mood stimulus; abandonment applies `−2`. The Milestone 3D recovery, bounds, conversation component, and other causes were not recalibrated.

## Events, UI, and persistence validation

- Only `GOAL_STARTED`, `GOAL_COMPLETED`, and `GOAL_ABANDONED` are emitted. Metadata carries stable ID, type, status, progress/target, timestamps, duration, and terminal reason where applicable. Progress snapshots generate no feed spam.
- The selected-resident panel shows a Portuguese description, metric-aware progress (`R$`, conversations, shifts, healthy days, or distinct people), simulated day age, current/terminal status, and terminal reason. Utility cards show the objective contribution independently from personality and mood; the event feed has readable lifecycle copy.
- Controlled tests cover deterministic contextual diversity, completion exactly once, justified stall abandonment, replacement delay, repeat cooldown, restart with exact progress preservation, terminal-event idempotency, migration columns, HTTP schema, critical-needs authority, and the requested score counterfactuals.
- In the isolated live database, HTTP returned snapshot v0.5 with ten goal-bearing agents. The browser stayed `Ao vivo`, its clock advanced through WebSocket snapshots, and it reconnected automatically after a real backend restart. A low-speed before/after restart comparison retained all ten goal IDs, selection counts, statuses, progress, and targets exactly. SQLite reported `PRAGMA integrity_check = ok`, zero foreign-key violations, ten agent rows with goals, and 32 persisted lifecycle events. The real panel rendered an active savings goal, `goal +6%` on `WORK`, `goal −2%` on `WANDER`, and no console errors or warnings.

## Deterministic simulations — seed 2026

### 30 days

- Goals: 31 started, 20 completed, and one abandoned at deadline. Starts by type were savings 10, social connection 9, work stability 7, wellbeing 3, and exploration 2; all five appeared without quotas. All ten agents had an active goal at the final instant.
- Terminal duration averages/ranges in simulated minutes: savings 16,412 (`7,925..34,560`), social connection 9,596 (`7,200..16,650`), work stability 13,168 (`10,615..14,905`), wellbeing 7,268 (`5,850..8,755`), and exploration 7,200.
- Average goal adjustment across available evaluations was +0.02905 for `WORK`, +0.01008 for `SOCIALIZE`, −0.00814 for `WANDER`, and below +0.00060 for each maintenance action because those bonuses scale with actual pressure. Removing only the goal component changed 210 winners: 71 social, 43 sleep, 38 eat, 32 rest, 17 buy-food, and 9 work choices.
- Example trajectories: Ana pursued savings through its 24-day deadline, then waited two days and selected work stability. Bruno completed social connection after 7,325 minutes, completed work stability after 10,615 more goal-minutes, then began savings. Diana completed social connection, then explored distinct partners, then began savings. No agent alternated goals every few hours.
- Sustainability: 213 conversations, 252 completed/paid shifts, 80 purchases, hunger maximum 89.77, energy minimum 41.62, and money minimum R$ 25.00. All 45 pairs interacted; correlation sociability/conversations was 0.8822. Affinity was 21 positive/0 neutral/24 negative, range −7.69..+7.49, mean −0.07; all 45 formal states remained neutral at this horizon.
- Mood mean was −0.32, observed range −7.98..+6.87, final range −2.31..+0.40. There were zero critical-need observations, zero balances, duplicate salaries, duplicate goal terminals, invalid decisions/states/goals, deadlocks, committed/social interruptions, or stuck actions.

### 100 days

- Goals: 90 started, 74 completed, and 9 abandoned at deadline. Starts by type were savings 21, social connection 24, work stability 19, wellbeing 16, and exploration 10. Completions were 10/21/19/14/10 respectively; all nine abandonments were savings goals whose current balances did not reach their contextual targets by day 24.
- Terminal duration averages/ranges in simulated minutes: savings 24,501 (`7,925..34,560`), social connection 9,885 (`7,200..21,490`), work stability 13,733 (`10,075..19,270`), wellbeing 7,676 (`5,760..10,180`), and exploration 8,088 (`7,200..11,660`). At the exact final tick seven goals were active, two completed, and one abandoned awaiting replacement.
- Average goal adjustment was +0.02933 for `WORK`, +0.00933 for `SOCIALIZE`, −0.00731 for `WANDER`, and below +0.001 for maintenance actions. The goal-only counterfactual changed 713 winners among the full evaluation stream: 210 social, 156 sleep, 140 eat, 102 rest, 65 buy-food, and 40 work choices. Availability and critical survival decisions remained unchanged.
- Sustainability: 659 conversations, 835 completed/paid shifts, 270 purchases, hunger maximum 89.77, energy minimum 41.37, and money minimum R$ 24.00. All 45 pairs interacted, with 4–44 conversations per pair and sociability/conversation correlation 0.9413. Affinity was 20 positive/0 neutral/25 negative, range −10.40..+34.89, mean +0.84; final bonds were 43 neutral, 2 friend, and 0 rival.
- Mood mean was −0.21, observed range −8.39..+10.09, final range −4.48..+0.12. There were zero critical needs, zero balances, duplicate salaries, duplicate goal terminals, invalid goal/state/decision/social observations, deadlocks, committed/social interruptions, or stuck actions/interactions.

## Multi-seed diversity check

Seeds 17, 404, and 9001 each ran for 30 days in addition to seed 2026. Every world naturally selected all five goal types. Starts by type varied materially: seed 17 `8/13/7/1/3`, seed 404 `9/6/6/2/3`, and seed 9001 `9/13/5/1/4` in savings/social/work/wellbeing/exploration order. No seed assigned one goal to all agents, no goal disappeared across a world, and the goal-only counterfactual changed 201, 288, and 214 choices respectively.

Across those additional worlds, conversations were 206–228, shifts 246–255, purchases 80–85, hunger maximum 88.37–89.04, energy minimum 41.12–42.75, and money minimum R$ 24.00–36.00. There were no zero balances, critical needs, duplicate payments or terminal events, invalid observations, deadlocks, interruptions, or stuck actions. Parameters were not changed after seeing these distributions; unequal frequencies are accepted as contextual emergence rather than tuned toward a visually even result.

## Comparison with Milestone 3D baseline

The supplied 3D seed-2026 100-day baseline had 616 conversations, 846 shifts, 271 purchases, hunger maximum 86.45, energy minimum 40.87, money minimum R$ 27.00, 3 friendships, and 5 rivalries. Milestone 3E produced 43 more conversations, 11 fewer shifts, one fewer purchase, +3.32 maximum hunger, +0.50 minimum energy, and R$ 3.00 lower minimum money. None crossed critical or insolvent boundaries.

The final bond distribution changed to two friendships and no rivalries. This is a deterministic cascade from moderate social/work priority changes and encounter timing; 3E did not alter social outcome math, partner ranking, cooldown/novelty, affinity thresholds, evidence windows, or hysteresis. The result is recorded rather than tuned away. The four 30-day seeds and survival/resource invariants provide no evidence of a systemic sustainability regression.

## Validation status and limitations

- Backend: 126 tests pass; Ruff and mypy strict pass. Frontend: 6 tests pass; ESLint, TypeScript strict, and Vite production build pass. The known Starlette TestClient/httpx deprecation and Phaser bundle-size warnings remain non-blocking.
- Goal selection observes bounded recent history rather than storing a separate narrative history table. Completed/abandoned lifecycle remains available through structured events, while only the current/most recent goal is part of the agent snapshot.
- `BUILD_SAVINGS` is deliberately a current-balance target, so purchases can reduce visible progress; all natural 100-day abandonments occurred in this type. There is no debt, investment, property, career progression, or protected savings account.
- Social goals count conversations or distinct partners but never pick a specific partner. Existing availability, novelty, pair cooldown, formal-bond ranking, and anti-monopolization rules remain authoritative.
- No post-hoc parameter tuning was applied to equalize the catalog or reproduce the 3D bond distribution. Longer multi-seed observation should precede any later calibration.

Resume from the dedicated Milestone 3E commit recorded by `git log -1`. Confirm a clean Git tree, read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file, then scope any later milestone separately. Do not infer authorization for romance or advanced economy from the existence of personal goals.
