# Checkpoint — Visual Pass V1

Date: 2026-08-27
Visual-pass base: `94c18befafea2dc6bcbe5790ae58cdf12586d09e` (`fix: calibrate milestone 3b social affinity`), preserved by tag `milestone-3b-calibrated`.
Implementation base: `fcb6b9b766c5d76e61b9eb975e7c38be28813885` (`feat: add persistent personality to utility ai`)
Calibration baseline: `3ac7a7e222c091f9aad46b2b6631971226423a34`, preserved by tag `milestone-3b-social-foundation`.
Scope status: Visual Pass V1 implementation and browser validation complete; no simulation behavior changed.

## Visual Pass V1 completed

- Replaced plain agent circles with small composed residents built from reusable Phaser primitives. Skin, hair, clothing, accent, hairstyle, and accessory are deterministic from world seed and stable agent ID; all ten seed-2026 residents receive distinct combinations.
- Added visual states for idle, walking, eating, resting, sleeping, working, buying food, and socializing. Movement and action state continue to come exclusively from authoritative snapshots.
- Added restrained contextual indicators, highlighted active conversation pairs, and transient positive/negative affinity feedback sourced from new `AFFINITY_CHANGED` events only.
- Reworked the nine existing locations without changing coordinates or pathing: houses have roofs/windows/doors, Ateliê Central has a workshop silhouette, Mercado Coral an awning, Banco Azul columns, and Praça das Águas a pond and benches. Paths, plots, trees, and planting details are decorative.
- Added deterministic composed avatars to the selected-resident panel while preserving needs, resources, employment, personality, relationships, memories, and Utility AI debugging.
- Categorized the existing event feed into city, movement, needs, routine/economy, and social presentation, with a restrained importance treatment. Event data and descriptions remain intact.
- Added reusable camera primitives: drag to pan, wheel/buttons to zoom, click an agent to select/focus, overview reset, and optional follow. The resizable viewport preserves world proportions on desktop and vertical layouts and provides a clean future boundary for a Director without implementing one.
- Kept the Phaser game, static map, and per-agent containers alive across WebSocket snapshots. Reconciliation updates targets, labels, poses, and indicators without recreating the world or React components per tick.

## Visual Pass V1 validation

- Frontend deterministic presentation tests cover stable appearance, ten distinct seed-2026 combinations, every visual action state, and event categorization.
- ESLint, TypeScript strict checking, and the Vite production build pass. Backend tests, Ruff, and mypy strict remain green with no backend source changes.
- A real backend and frontend stayed connected over WebSocket while the browser observed all ten agents, movement, work, shopping, eating, rest, sleep, social approach/conversation, selection, zoom, drag, overview, follow, and transient affinity feedback.
- Desktop validation at 1440×900 confirmed the full-map overview and technical sidebar. Vertical validation at 390×844 confirmed no horizontal overflow, preserved world proportions, navigable camera, direct agent selection, zoom, and follow.
- No application errors were reported after final reload. The pre-existing Vite Phaser chunk-size warning and Starlette TestClient/httpx deprecation remain non-blocking.

## Milestone 3B foundation retained

- Added `SOCIALIZE` as the seventh explainable Utility AI candidate, including typed `NO_SOCIAL_PARTNER`, the selected target agent, proximity/affinity/novelty considerations, survival suppression, and bounded sociability influence.
- Added backend-authoritative partner discovery and atomic two-agent reservations. Both participants approach one static rendezvous, begin together, converse for 30 simulated minutes, and complete exactly once.
- Added general and pair cooldowns, deterministic seeded tie-breaking, work/need/availability exclusions, and restart normalization for complete or partial reservations.
- Added one symmetric relationship record per unordered pair, affinity clamped to −100..100, deterministic positive/neutral/negative outcomes, interaction counts, recency, and an idempotent last-interaction key.
- Added typed bounded per-agent conversation memories. Each completion creates exactly one memory for each participant; only the configured 12 most recent are retained.
- Added structured `SOCIAL_APPROACH_STARTED`, `CONVERSATION_STARTED`, `CONVERSATION_FINISHED`, and `AFFINITY_CHANGED` events containing both agent IDs and additive metadata.
- Added SQLite tables for relationships, active interactions, and memories plus additive agent reservation/cooldown columns. Social state, agents, and events save transactionally.
- Updated HTTP/WebSocket snapshots and the Portuguese selected-resident panel with current partner/phase, affinity list, recent memories, event descriptions, and the social candidate target. Phaser remains rendering-only.
- Expanded long-run validation with conversations per agent/pair, distinct partners, affinity distribution, participation concentration, sociability correlation, reservation consistency, and social-action age.

## Automated validation

- Backend: 93 tests pass. Coverage includes deterministic partner choice, centered generated-population compatibility, symmetric compatibility/affinity, cooldown/availability, personality counterfactuals, survival priority, coordinated timing, positive and negative outcomes, bounded memories, duplicate-completion prevention, SQLite round-trip, approach/conversation restart, HTTP, and WebSocket schema.
- Ruff passes for backend source, tests, and scripts; mypy strict passes for backend source.
- ESLint, TypeScript strict checking, and the Vite production build pass.
- Known non-blocking warnings: Starlette's TestClient/httpx deprecation and the pre-existing Vite Phaser chunk-size warning.
- Live HTTP returned ten agents and seven decision candidates including `SOCIALIZE`; a real WebSocket returned the same `world_update` contract.
- Live SQLite reported `integrity_check=ok`, no foreign-key violations, and persisted one symmetric relationship plus its two agent memories after a completed conversation.
- Browser validation confirmed the M3B panel, live clock/connection, positive and negative affinity rendering, conversation counts, recent memories, and seven Utility candidates. No application warning/error appeared after the final reload; two older captured messages were limited to the Vite development hot-reload socket and did not affect the simulation WebSocket.

## Deterministic simulations (seed 2026)

The original `3ac7a7e` results below are retained as the comparison baseline. The calibrated results follow them.

### 30 simulated days

- 230 conversations completed; all ten agents participated and every one of the 45 possible pairs conversed.
- Per-agent conversations ranged 35–63; every agent had nine distinct partners. The busiest pair represented only 5.22% of conversations.
- Final affinity ranged −3.35 to +20.63: 38 positive, 2 neutral, and 5 negative pair records; mean +4.14.
- Sociability versus completed conversations was +0.9212 (descriptive correlation over ten agents).
- Social action age peaked at 40 simulated minutes; there were zero invalid reservations, committed-action interruptions, duplicate salaries, invalid decisions, or invalid resource states.
- Core loop remained healthy: hunger 0–85.78, energy 44.75–100, minimum money 2,400 cents, 237 shifts/payments, 80 purchases, and conserved money/food.

### 100 simulated days

- 687 conversations completed; all 45 pairs remained represented. Per-agent totals ranged 98–199 and the busiest pair share fell to 4.51%.
- Final affinity ranged −3.74 to +46.41: 40 positive, 1 neutral, and 4 negative pair records; mean +12.19.
- Sociability versus completed conversations remained +0.9103.
- One valid approach was active at the arbitrary final tick; maximum observed social age was 45 minutes and there were zero inconsistent or stuck reservations.
- Resource conservation, salary idempotency, need bounds, and action commitment passed: energy bottomed at 43.75, with 787 shifts/payments and 267 purchases. Two agents temporarily reached zero money and later reached hunger 100. The calibration investigation traced the zero balances to valid package purchases and the critical hunger to a deterministic sleep/work-window phase: after sleeping past the 10:00 latest work start for repeated days, the affected agents could not replenish money. Neither agent kept socializing once hunger exceeded 75. This was not an accounting, idempotency, or social-action deadlock, but the positively biased social trajectory helped expose the scheduling/affordability path.

## Calibration investigation

- The raw compatibility formula was structurally positive for generated personalities. Across seeds 1–1000 (45,000 unordered pairs), mean compatibility was `+0.342024`; 96.96% of pairs were positive and only 3.04% negative. For seed 2026, all 45 pairs were positive, with mean `+0.3460` and range `+0.1097..+0.6443`.
- Component analysis identified compatibility as the dominant positive drift (`2.0 × compatibility` per outcome). Generosity and sociability tones were small, while the prior-affinity term was symmetric and only reinforced the sign already accumulated.
- Social memories are retained for observability and persistence but are not read by outcome scoring or partner selection. General/pair cooldowns are sign-neutral. Affinity has a 20% partner-selection weight, but novelty (30%), distance (35%), pair cooldown, and deterministic ties kept every pair represented and prevented concentration.
- Controlled negative outcomes already deepened across repeated interactions, so negative relationships had mathematical room. Generated populations rarely supplied negative compatibility pressure because the raw zero point was misplaced.
- The minimal correction subtracts the fixed `0.342` expected-pair baseline from raw compatibility. It changes neither component weights nor pair ordering, cooldowns, encounter frequency, action duration, Utility AI, economy, persistence, events, or transport contracts. Across seeds 1–100 after correction, generated compatibility is centered and retains substantial positive and negative populations.

## Calibrated deterministic simulations (seed 2026)

### 30 simulated days

- 226 conversations completed; all 45 pairs interacted, with 1–10 conversations per pair and 36–64 per agent. The busiest pair represented 4.42% of conversations.
- Final affinity distribution: 20 positive, 1 neutral, and 24 negative; ordered range `−6.37..+9.94`, mean `+0.23` (baseline: 38/2/5, `−3.35..+20.63`, mean `+4.14`).
- Outcome deltas: 96 positive, 37 neutral, and 93 negative. Mean modeled contributions per conversation were compatibility `−0.0075`, generosity `+0.0160`, sociability `+0.0204`, prior affinity `+0.0014`; observed mean delta was `+0.0458`.
- Sociability/conversation correlation was `+0.9065`. Hunger peaked at `85.78`, energy bottomed at `44.62`, and minimum money was 2,400 cents.
- 244 work shifts/payments and 82 purchases completed. There were zero duplicate salaries, invalid resource states, committed/social interruptions, invalid reservations, stuck social actions, or agents without a core action completion.

### 100 simulated days

- 650 conversations completed; all 45 pairs interacted, with 3–25 conversations per pair and 96–185 per agent. The busiest pair represented 3.85% of conversations.
- Final affinity distribution: 23 positive, 0 neutral, and 22 negative; ordered range `−14.35..+27.59`, mean `+1.29` (baseline: 40/1/4, `−3.74..+46.41`, mean `+12.19`). The negative tail deepened rather than collapsing toward zero.
- Outcome deltas: 289 positive, 103 neutral, and 258 negative. Mean modeled contributions per conversation were compatibility `−0.0102`, generosity `+0.0135`, sociability `+0.0234`, prior affinity `+0.0048`; observed mean delta was `+0.0894`.
- Sociability/conversation correlation was `+0.9250`. Hunger peaked at `87.67`, energy bottomed at `44.37`, and minimum money was 1,200 cents; no agent reached zero money or critical hunger.
- 804 work shifts/payments and 270 purchases completed. Money and food conserved exactly, with zero duplicate salaries, invalid resource states, committed/social interruptions, invalid reservations, active interactions at the final tick, stuck social actions, or agents without a core action completion.

The calibrated trajectory remains deterministic and sustainable for this seed. Its improved resource result is an emergent consequence of the corrected social trajectory, not an economy retune; the minimal economy and rigid work/sleep windows can still produce seed- or phase-sensitive scarcity and remain a known future calibration boundary.

Run the deterministic checks with:

```powershell
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py --days 30 --compact
.\.venv\Scripts\python.exe backend\scripts\simulate_long_run.py --days 100 --compact
```

## Intentional boundaries

- No mood or social-need meter.
- No formal friendship, enmity, romance, family, gossip, groups, reputation, promises, favors, or social obligations.
- No market, job, career, balance, or other economy expansion.
- No LLM, external API, or streaming integration.
- Affinity is a symmetric numeric history only; memories are compact structured facts, not generated prose.

## Resume point

Visual Pass V1 is complete over the calibrated Milestone 3B foundation. Start a later session by checking the commit recorded below, confirming both preserved milestone tags, and checking a clean Git tree. Then read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Do not begin a Director, automatic camera, audio, mood, formal social systems, or new mechanics without an explicit request.

Final commit: this checkpoint is part of the Visual Pass V1 commit; use `git log -1` for its immutable hash.
