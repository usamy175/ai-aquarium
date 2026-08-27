# Roadmap

## Milestone 1 — Mundo observável (v0.1)

Status: implemented in this repository.

Acceptance criteria:

- FastAPI starts and exposes health/world/event endpoints.
- A configurable accelerated clock advances from day 1, 06:00.
- A seeded map contains 5 homes, one workplace, one market, one bank, and one square.
- Exactly 10 residents are initialized deterministically.
- Residents move autonomously between deterministic destinations.
- Phaser renders the map, residents, names, and activities.
- WebSocket updates keep the UI synchronized in real time.
- A structured event feed reports world start/resume, destinations, and arrivals.
- SQLite restores world time, agents, targets, and recent event history.
- Clock, determinism, movement/events, and persistence have automated tests.

## Milestone 2 — Necessidades e rotina

Status: complete. Needs, recovery actions, food resources, deterministic employment, and explainable Utility AI were completed through Milestone 2D.

- [x] Add persistent hunger and energy with simulated-time progression and bounds.
- [x] Emit structured high-hunger and low-energy threshold events.
- [x] Synchronize hunger and energy to the selected-agent interface in real time.
- [x] Add persistent, mutually exclusive `WANDER`, `EAT`, `REST`, and `SLEEP` actions.
- [x] Add simulated-time action durations, phases, progress, and structured lifecycle events.
- [x] Add an isolated threshold-based decision layer and temporary food-access adapter.
- [x] Resume an in-progress action consistently after backend restart.
- [x] Add persistent integer-cent money and minimal `food_units` inventory.
- [x] Add timed `BUY_FOOD`, physical market travel, fixed package pricing, and economic events.
- [x] Make `EAT` require and consume one stored food unit without duplicate effects after restart.
- [x] Add deterministic persistent jobs, schedules, workplace travel, and timed `WORK`.
- [x] Add one idempotent integer-cent salary payment per completed daily shift.
- [x] Close the sustainable food-money-work loop and validate it for 30 simulated days.
- [x] Replace ordered selection rules with deterministic Utility AI candidates and normalized continuous scoring for the six existing actions.
- [x] Expose typed candidate scores, considerations, chosen action, and unavailable reasons as transient snapshot observability.
- [x] Add a Portuguese selected-agent debug panel for the latest Utility AI evaluation.
- [x] Preserve timed-action commitment and validate determinism, impossible-action exclusion, restart consistency, and 30/100-day stability.
- [ ] Add mood and sociability decay/recovery.
- Add opening hours and richer routine constraints.
- [ ] Add visit actions and optionally reconsider initial balances after further balancing.
- Add economic and need-related event types.
- Add a development-only Reset World flow.
- Expand the resident details panel and persistence tests.

Exit criterion: agents can sustain a simple multi-day routine and make explainable deterministic choices.

## Milestone 3 — Sociedade

- [x] Milestone 3A: add deterministic persistent personality traits (0–100), activate ambition/responsibility/bounded impulsivity in existing Utility AI scoring, and expose the explanation in the resident panel.
- [x] Milestone 3B: add proximity-aware bilateral `SOCIALIZE`, coordinated conversations, symmetric affinity, bounded structured memories, and restart-safe persistence.
- [x] Activate sociability for social action scoring and generosity only for social compatibility/outcomes.
- [x] Add typed approach, conversation, and affinity events with both participants.
- [x] Expose current partner/phase, relationships, recent memories, and the seventh Utility AI candidate in the selected-resident panel.
- [x] Validate controlled positive/negative outcomes, duplicate prevention, cooldowns, restart recovery, and deterministic 30/100-day behavior.
- [x] Calibrate the Milestone 3B compatibility baseline after causal analysis, removing structural positive affinity drift without changing encounter rules, social features, or the economy.
- [ ] Add mood and sociability decay/recovery in a separately scoped slice.
- [ ] Add formal relationship states only when explicitly designed (friendship/enmity/romance remain absent).

Exit criterion: the same situation produces character-dependent social choices and relationship changes.

Milestone 3B was completed and its affinity calibration validated on 2026-08-27. It intentionally adds no mood, formal relationship labels, romance, gossip, group behavior, social obligations, or new economy behavior; see [CHECKPOINT.md](CHECKPOINT.md).

## Visual Pass V1 — Presentation

Status: complete. This pass changes representation only and leaves Milestone 3B simulation behavior untouched.

- [x] Replace circle markers with ten deterministic composed 2D residents derived only from seed and stable agent ID.
- [x] Represent idle, walking, eating, resting, sleeping, working, shopping, and socializing through lightweight poses, motion, and restrained indicators.
- [x] Highlight active conversation pairs and show short positive/negative affinity feedback from existing structured events.
- [x] Give all nine existing locations recognizable visual identities and add non-authoritative paths, plots, trees, pond, benches, and planting details.
- [x] Categorize the existing event feed visually without changing its content.
- [x] Preserve the complete technical resident panel and add the same deterministic composed avatar.
- [x] Add drag, wheel/button zoom, click-to-focus, overview reset, and optional selected-agent follow.
- [x] Reuse Phaser objects across WebSocket updates and validate desktop plus 390×844 vertical presentation.

No new action, need, location, profession, relationship state, dialogue, Director behavior, camera automation, audio, or simulation rule is part of this pass.

## Milestone 4 — Emergência

- Add competing goals and longer action chains.
- Detect event patterns and assign story-interest scores.
- Add rare rule-based incidents and consequences.
- Build observability tools for explaining decisions and replaying seeds.

Exit criterion: multi-agent interactions regularly produce coherent, inspectable story arcs without scripted narratives.

LLM integration and live/content-platform integrations remain out of scope until separately planned after the simulation is valuable without them.
