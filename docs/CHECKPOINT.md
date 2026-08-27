# Checkpoint — Milestone 3B: basic social interactions

Date: 2026-08-27
Base commit: `fcb6b9b766c5d76e61b9eb975e7c38be28813885` (`feat: add persistent personality to utility ai`)
Scope status: implementation and validation complete; ready for handoff from the commit containing this checkpoint.

## Completed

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

- Backend: 92 tests pass. Coverage includes deterministic partner choice, symmetric compatibility/affinity, cooldown/availability, personality counterfactuals, survival priority, coordinated timing, positive and negative outcomes, bounded memories, duplicate-completion prevention, SQLite round-trip, approach/conversation restart, HTTP, and WebSocket schema.
- Ruff passes for backend source, tests, and scripts; mypy strict passes for backend source.
- ESLint, TypeScript strict checking, and the Vite production build pass.
- Known non-blocking warnings: Starlette's TestClient/httpx deprecation and the pre-existing Vite Phaser chunk-size warning.
- Live HTTP returned ten agents and seven decision candidates including `SOCIALIZE`; a real WebSocket returned the same `world_update` contract.
- Live SQLite reported `integrity_check=ok`, no foreign-key violations, and persisted one symmetric relationship plus its two agent memories after a completed conversation.
- Browser validation confirmed the M3B panel, live clock/connection, positive and negative affinity rendering, conversation counts, recent memories, and seven Utility candidates. No application warning/error appeared after the final reload; two older captured messages were limited to the Vite development hot-reload socket and did not affect the simulation WebSocket.

## Deterministic simulations (seed 2026)

### 30 simulated days

- 230 conversations completed; all ten agents participated and every one of the 45 possible pairs conversed.
- Per-agent conversations ranged 35–63; every agent had nine distinct partners. The busiest pair represented only 5.22% of conversations.
- Final affinity ranged −3.35 to +20.63: 38 positive, 2 neutral, and 5 negative pair records; mean +4.14.
- Sociability versus completed conversations was +0.9212 (descriptive correlation over ten agents).
- Social action age peaked at 40 simulated minutes; there were zero invalid reservations, committed-action interruptions, duplicate salaries, invalid decisions, or invalid resource states.
- Core loop remained healthy: hunger 0–85.78, energy 44.75–100, 237 shifts/payments, 80 purchases, and conserved money/food.

### 100 simulated days

- 687 conversations completed; all 45 pairs remained represented. Per-agent totals ranged 98–199 and the busiest pair share fell to 4.51%.
- Final affinity ranged −3.74 to +46.41: 40 positive, 1 neutral, and 4 negative pair records; mean +12.19.
- Sociability versus completed conversations remained +0.9103.
- One valid approach was active at the arbitrary final tick; maximum observed social age was 45 minutes and there were zero inconsistent or stuck reservations.
- Resource conservation, salary idempotency, need bounds, and action commitment passed. Two agents temporarily reached zero money and hunger reached 100 for two agents late in the run; this is the pre-existing minimal economy's long-horizon limitation, not a social deadlock. Both continued participating and the run completed.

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

Milestone 3B is complete. Start a later session by checking the commit recorded below and a clean Git tree, then read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file. Do not begin mood or formal social systems without an explicit request.

Final commit: this checkpoint is part of the Milestone 3B commit; use `git log -1` for its immutable hash.
