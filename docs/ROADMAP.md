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
- [x] Add persistent temporary mood with simulated-time recovery and explainable bounded Utility AI influence.
- [ ] Add any separate sociability need/decay only in a future explicitly scoped slice.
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
- [x] Milestone 3C: derive symmetric `FRIEND`/`RIVAL` bonds from affinity plus sustained bounded history, persist them additively, and emit idempotent transition events.
- [x] Add hysteresis, mandatory neutral intermediary state, limited friend preference, limited rival avoidance, and preserve partner novelty/cooldowns so bonds remain evolvable without monopolizing encounters.
- [x] Expose formal state, affinity, interaction count, last interaction, readable transition events, and restrained non-romantic feedback in the existing Visual Pass V1 interface.
- [x] Validate formation/non-formation counterfactuals, bond dissolution, legacy migration, restart before/after transition, persistence, HTTP/WebSocket synchronization, SQLite integrity, and deterministic 30/100-day stability.
- [x] Milestone 3D: add persistent temporary emotional valence, meaningful structured stimuli, gradual simulated-time recovery, bounded Utility AI/social influence, migration-safe persistence, and selected-agent observability.
- [x] Preserve all Milestone 3C bond thresholds, hysteresis, idempotency, partner variety, work/survival authority, and deterministic execution.
- [x] Validate bounds, recovery, causes, persistence/restart, HTTP/WebSocket synchronization, controlled behavioral influence, frontend presentation, and deterministic 30/100-day stability.
- [x] Milestone 3E: add deterministic persistent medium-term personal goals selected from personality plus current life context, with explicit progress, minimum duration, justified completion/abandonment, replacement delay, and repeat cooldown.
- [x] Keep goals above instant decisions and below execution: a goal applies only a moderate explainable post-mood Utility AI adjustment, never creates actions, bypasses availability, chooses social partners, or overrides survival/work commitments.
- [x] Persist the current goal lifecycle additively, emit only `GOAL_STARTED`/`GOAL_COMPLETED`/`GOAL_ABANDONED`, expose live progress and a separate goal score component, and validate restart idempotency.
- [x] Validate controlled counterfactuals, four 30-day seeds, the seed-2026 30/100-day runs, HTTP/WebSocket synchronization, SQLite integrity, browser presentation, and preservation of the calibrated 3C/3D boundaries.
- [ ] Add any separate sociability decay/recovery only in a future explicitly scoped slice.

Exit criterion: the same situation produces character-dependent social choices and relationship changes.

Milestone 3E was completed on 2026-08-29. It adds only five measurable goals over existing actions and outcomes. It intentionally adds no romance, attraction, class, property, career progression, company ownership, reputation, groups, dialogue, mission text, LLM, new action, or advanced economy; see [CHECKPOINT.md](CHECKPOINT.md).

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

## Visual Pass V2 — Spectator / Content Ready

Status: complete. This pass changes only frontend presentation over the unchanged Milestone 4C2 snapshot and event stream.

- [x] Add instant `Spectator`/`Debug` switching without reconnecting or restarting the world; retain every technical Visual V1 panel in Debug.
- [x] Make Spectator the concise default with readable activity, mood, profession, home, goal, partner, money, pressure, friends, and rivals.
- [x] Replace open-ended appearance generation for the current cast with a fixed deterministic ten-character catalog using hair, clothing detail, accessory, silhouette, and distinct palettes.
- [x] Keep names restrained by zoom/selection, add a clear selection ring, and preserve the eight authoritative action presentations without introducing actions.
- [x] Add subtle backend-mood face cues and finite, replacement-based social/romantic indicators with no dialogue or visual spam.
- [x] Preserve distinct workplace facades and add moderate comfort-linked residential care details without class or prestige labels.
- [x] Add a smooth simulated-time dawn/day/dusk/night overlay and a compact safe-area HUD.
- [x] Add one-at-a-time important-event cards with a four-item deduplicated queue and a small explicit event allowlist; routine history remains available in Debug.
- [x] Expose eased agent, multi-agent, location, follow, and overview camera primitives plus optional event auto-focus that yields to manual control.
- [x] Simplify the Spectator feed while retaining the full categorized feed in Debug.
- [x] Validate desktop 16:9, 1366×768 notebook, 390×844 vertical, mode switching, selection, follow, zoom, pan, day/night, work, sleep, conversation, formal dating, cards, auto-focus on/off, WebSocket reconnect, clean console, and isolated SQLite.
- [x] Expand frontend presentation tests from 6 to 12 for mode policy, card queue, camera framing, selection, deterministic appearance, simulated-time ambient state, finite indicators, and non-mutation.

No Director/Event Scoring, recording, rolling buffer, FFmpeg, Short Factory, publication integration, chat/gifts, generated dialogue, voice, new social/economic state, or simulation rule is part of this pass.

## Mundo V2 — Workplaces and professions

Status: complete. This slice expands the existing town and routine model without adding a new milestone or changing Milestone 3B social formulas.

- [x] Expand the deterministic map from 960×640 to 1,240×720 while retaining all nine original location IDs.
- [x] Add Café Aurora, Escritório Azul, and Oficina Rubi, bringing the town to 12 structured locations and five workplaces.
- [x] Separate visual location categories from behavioral functions; Mercado Coral is both a workplace and the sole food retailer.
- [x] Add a deterministic five-job catalog with staggered schedules and integer-cent salaries.
- [x] Staff the seed-2026 world with three market clerks, two artisans, two baristas, two office assistants, and one mechanic.
- [x] Persist `employment_version` additively and migrate legacy jobs safely without changing a committed shift mid-action.
- [x] Enrich work lifecycle events and the selected-resident panel with profession, workplace, schedule, salary, and location category.
- [x] Render distinct café, office, workshop, market, and atelier identities while keeping the backend authoritative.
- [x] Validate deterministic assignment, path reachability, restart behavior, salary idempotency, HTTP/WebSocket synchronization, SQLite integrity, and the real browser presentation.
- [x] Validate sustainable deterministic 30/100-day runs with zero duplicate payments, deadlocks, interruptions, or inconsistent state.

The final seed-2026 100-day run completed 846 shifts, 270 purchases, and 618 conversations. Every one of the 45 social pairs interacted; 168 conversations were between coworkers and 450 crossed workplace boundaries. Hunger peaked at 86.45, energy bottomed at 40.87, and minimum money was 2,700 cents. No social scoring or encounter rule was altered for this slice.

## Milestone 4 — Emergência

- [x] Milestone 4A: add persistent personal accounting with separate balance, cumulative income/expenses, reserve days, and net worth without introducing class labels or assets.
- [x] Add deterministic weekly housing and basic maintenance/utilities costs, five restrained comfort profiles, and a small sleep-recovery effect with no social prestige.
- [x] Apply paid/missed recurring periods exactly once across restart, never create negative balance or debt, and preserve one food-package survival reserve.
- [x] Reuse the explainable `WORK` financial consideration and contextual goal selection; keep survival, schedules, action effects, and `BUILD_SAVINGS` liquid-balance semantics authoritative.
- [x] Add structured transition events, additive SQLite migration, selected-agent economic presentation, controlled/restart tests, four-seed 30-day validation, and seed-2026 100-day validation.
- [x] Milestone 4B: add persistent weekly residential evaluations using recent income/expenses, reserve, misses, current cost/comfort, survival state, and active personal goal; never move from an instantaneous balance threshold.
- [x] Require multi-period stability plus projected affordability for adjacent upgrades, and persistent pressure for adjacent downgrades; protect one food package and enforce a 42-day cooldown.
- [x] Apply a configurable moving cost through the existing money owner, update the real `home_id` and housing profile atomically, persist full stay/change explanations, and emit only one structured `HOME_CHANGED` event per actual move.
- [x] Treat the five existing homes as shared profile locations without ownership, capacity, prestige, class, debt, property trading, or a synthetic `MOVE_HOME` action.
- [x] Expose current home, comfort, periodic cost, last evaluation, projected coverage/expense delta, and last move/count in the selected-agent interface.
- [x] Validate upgrade/no-upgrade/downgrade/survival/cooldown/restart/next-charge counterfactuals, additive SQLite migration, four deterministic 30-day seeds, and seed-2026 100-day sustainability.
- [x] Milestone 4C1: add gradual directional attraction as a separate 0–100 record learned only from completed social history; preserve symmetric affinity and formal bonds.
- [x] Add deterministic source-specific romantic compatibility, recent-memory consistency, relationship maturity, rivalry reduction, formation/release hysteresis, and completed-interaction idempotency without seeded strong attraction or random probability.
- [x] Derive unilateral and mutual interest transitions, persist them in an additive normalized SQLite table, and emit only directional/mutual lifecycle events rather than numeric-update noise.
- [x] Apply only a bounded interested-target partner preference smaller than friendship, preserving novelty, cooldowns, distance, work, survival, action commitment, and bilateral reservations.
- [x] Expose authoritative direction, attraction, compatibility, state, and confirmed reciprocity in a separate selected-agent debug section without permanent hearts or a visual redesign.
- [x] Validate controlled counterfactuals, deterministic replay/restart, four 30-day seeds, seed-2026 100-day evolution, HTTP/WebSocket, SQLite, and the absence of partner monopolization or cross-system regression.
- [x] Milestone 4C2: add one symmetric `NONE`/`DATING` record per pair while preserving the two directional attraction records and independent friendship/rivalry state.
- [x] Require sustained mutual interest, bilateral attraction, interaction age/count, positive recent history, acceptable affinity, no rivalry, and two free participants; enforce one active partner per agent transactionally.
- [x] Add separately explainable 0–100 dating stability with bounded learning, minimum duration, multi-interaction low-quality hysteresis, structural breakup reasons, and no dedicated `DATE` action.
- [x] Emit idempotent start/end events, bounded significant memories, and moderate temporary mood stimuli; preserve attraction, affinity, bonds, goals, and accounting after breakup.
- [x] Apply a bounded novelty-attenuated dating preference without permanent reservation or partner monopolization, and expose the symmetric state separately from directional attraction in the selected-agent interface.
- [x] Validate thirteen controlled scenarios, additive SQLite migration, HTTP/WebSocket/browser, four deterministic seeds at both 30 and 100 days, exact 4C1 comparison, and an artificial complete formation/deterioration/breakup trajectory.
- Add longer action chains or competing higher-level pressures only in a separately scoped milestone; do not replace the bounded Milestone 3E personal-goal contract implicitly.
- [x] Move event-pattern observation and story-interest scoring into the separately bounded Milestone 5A1 core below.
- Add rare rule-based incidents and consequences.
- Build observability tools for explaining decisions and replaying seeds.

Exit criterion: multi-agent interactions regularly produce coherent, inspectable story arcs without scripted narratives.

Milestone 4C1 was completed on 2026-08-31 over the unchanged 4B economy. Across four 30-day seeds, three formed no interest and seed 2026 formed one unilateral interest on day 24, without a population quota. By day 100, seed 2026 had five mutual pairs and five additional unilateral directions; all 45 social pairs still interacted, every agent retained nine distinct partners, and no romantic transition duplicated or dissolved. The world completed 838 shifts, 274 purchases, and 652 conversations with zero critical needs, zero balances, duplicate transitions, deadlocks, or interruptions. Attraction remains a narrow directional history layer; it adds no dating, formal partnership, exclusivity, jealousy, romantic goal/action, orientation model, class, property ownership, loans, debt, career progression, company ownership, LLM, or content-platform integration.

Milestone 4C2 was completed on 2026-08-31 without recalibrating the 4C1 attraction model. No 30-day seed formed a formal relationship. At 100 days, seeds 2026 and 9001 each formed one sustainable relationship after 59 and 30 simulated days of mutual interest respectively; seeds 17 and 404 formed none, despite three and six mutual-interest pairs. No natural breakup was forced, while controlled long history proved the minimum-duration, deterioration, breakup, restart, and re-entry paths. Across all 100-day seeds there were no overlapping partners, duplicate transitions, invalid states, deadlocks, or interruptions. In the exact seed-9001 comparison with 4C1, conversations, work, purchases, needs, economy, goals, home moves, and formal bonds were unchanged; both dating agents still spoke more often with third parties than with each other. Formal dating remains sparse, history-driven, and separate from marriage, sex, children, jealousy, infidelity, multiple dating, polyamory, dating markets, romantic actions/goals, and every advanced-system boundary listed above.

## Milestone 5A — Story observation

### Milestone 5A1 — Event Scoring Core + Story Threads

Status: complete on 2026-09-01. This slice is an observer over existing structured events and adds no Director or simulation behavior.

- [x] Score every emitted `WorldEvent` deterministically from 0–100 with separately exposed base, rarity, semantic repetition, magnitude, and story-continuity components.
- [x] Keep exact base values and temporal/history parameters centralized and enforce complete coverage of the event enum.
- [x] Prevent rarity from promoting trivial events, fade semantic repetition over three simulated days, and use only existing event metadata/history for bounded magnitude.
- [x] Form broad, canonical, bounded survival/economy/housing/goal/social/romance `StoryThread` summaries without prose or scripted narratives.
- [x] Preserve story continuity for 60 simulated days through restart using one additive SQLite observer-state row saved atomically with events.
- [x] Expose bounded `scored_events` and `story_threads` in snapshot v0.10 for inspection/future 5A2, without changing either frontend mode.
- [x] Add a direct known-sequence replay fixture plus counterfactuals for relevance ordering, repetition/fade, continuity, economic magnitude, restart, deterministic replay, bounds, expiry, idempotency, and observer non-mutation.
- [x] Run a deterministic seed-2026 30-day real-event analysis and confirm the pre-existing behavioral baseline exactly: 219 conversations, 252 paid shifts, 84 purchases, hunger 88.72 maximum, energy 41.50 minimum, and 1,400-cent minimum balance.

Observed score distribution over those 30 days: 11,213 total; min/mean/max 0.00/4.35/85.48; 10,818 below 25, 362 at 25–49, 22 at 50–74, and 11 at 75+. Repetition reduced 7,136 routine/semantic repeats, continuity benefited 27 events, 26 conceptual threads were created, the largest retained thread had 13 events, and none expired inside the shorter-than-expiry run. Routine score peaked at 25; economy still contributed six events at 50+; the sole natural romantic-interest transition landed at 50–74; no formal relationship occurred at this 30-day horizon. The low-heavy distribution reflects the real stream's 7,252 destination/arrival events rather than a calibration target.

Milestone 5A1 deliberately does not implement event selection policy, `DirectedMoment`, cards, camera control, Director HUD, recording, rolling buffers, generated narrative, LLMs, or publication integrations. Those require separately scoped later slices.

### Milestone 5A2 — Director Visual V1

Status: complete on 2026-09-01. This slice is a frontend-only automatic spectator layer over the unchanged Milestone 5A1 observer and completed Milestone 4C2 simulation.

- [x] Consume only new backend `ScoredEvent` records and their existing source event/thread; never duplicate the scoring formula or feed visual state back into the world.
- [x] Add an ephemeral, explainable `DirectedMoment` with `IGNORE`, `CARD`, `FOCUS`, and `HIGHLIGHT`, authoritative targets, duration, reasons, priority, and current-moment relation.
- [x] Centralize a selective attention budget: thresholds 45/65/80, minimum exposure 2.5/3.5/4.5 seconds, durations 5/7/9 seconds, 2.5-second cooldown, four-item queue, 20-point preemption margin, and bounded history.
- [x] Extend the same active story thread smoothly at most twice, cap total moment duration at 15 seconds, and reduce recent-category presentation one level without changing source scores or imposing quotas.
- [x] Reuse the Visual Pass V2 card/camera primitives; keep cards camera-neutral, frame one/two participants or a location only for focus/highlight, and return naturally to overview.
- [x] Make pan, zoom, selection, follow, overview, and location focus absolute manual overrides with a 12-second cooldown; add explicit local Director ON/OFF with no replay while OFF.
- [x] Add a compact Debug section for current event/score/level/thread/reasons, queue, override, aggregate metrics, and a 30-item decision history with bounded ignore samples.
- [x] Add twelve deterministic Director tests covering the requested A–I sequence, category diversity, queue bounds, replay equality, and non-mutation; retain the twelve existing visual tests.
- [x] Replay the real seed-2026 30-day stream: 11,213 received, 11,178 ignored, 21 cards, 12 focuses, 2 highlights, 1 same-thread extension, 0 natural preemptions/drops, 34 started moments, 5.941-second average planned duration, and 1.167 cinematic events per simulated day.
- [x] Validate controlled preemption and continuity, ON/OFF, HTTP/WebSocket, isolated SQLite, console cleanliness, day/night, one/two-agent focus, overview return, manual zoom/follow/pan/selection, and 1440×810, 1366×768, and 390×844 layouts.

The real 30-day stream presented 24 personal-goal, six economy, two survival, two housing, and one romance event. Goals therefore remain the dominant source category, but the Director's recency policy reduced them to 13 cards, ten focuses, and only one highlight; the other highlight was housing. No scorer base/calibration changed. The absence of natural preemption or queue loss is evidence that the real stream is sparse, not a reason to manufacture contention; controlled replay proves both paths.

Milestone 5A2 deliberately does not add capture, MediaRecorder, rolling buffers, FFmpeg, automatic screenshots, vertical crop, captions, narration, generated prose, LLMs, publication/platform integration, or new simulation/social/economic behavior.

## Milestone 5B — Capture / Rolling Buffer V1

Status: complete on 2026-09-01. This slice is an opt-in browser recording observer over the completed 5A2 Director and does not change simulation, scoring, story threads, attention, or camera behavior.

- [x] Capture the real Phaser canvas with `captureStream(30)` and a dynamically supported VP9/VP8/WebM `MediaRecorder`, without adding a heavy media dependency or artificial upscale.
- [x] Keep capture OFF by default and expose explicit Debug ON/OFF, live buffer duration/chunks/estimated bytes, recording/session state, saved count, last result, MIME, error/retry, and a marked manual test trigger.
- [x] Maintain a strictly bounded rolling buffer with 15-second requested pre-roll, 20-second post-roll, one-second chunks, 32 MiB/64-chunk memory limits, 50-second maximum session, and release old epochs after rotation/upload.
- [x] Automatically capture only `FOCUS` and `HIGHLIGHT`; never capture `CARD`; extend one active clip for nearby eligible events while preserving one primary and at most 16 secondary triggers.
- [x] Keep `CaptureSession` separate from `DirectedMoment` and retain score components, category, participants, thread, simulated time, actual timing, dimensions, FPS, codec/MIME, status, result, and error.
- [x] Add a fixed-purpose `POST /api/captures/raw` route that streams bounded WebM input, strictly validates bounded metadata/MIME, generates server-owned UUID filenames, and atomically writes same-stem video and JSON under `captures/raw/` without SQLite or client paths.
- [x] Add pure temporal-policy tests for expiry, limits, pre/post-roll, session extension, secondary triggers, OFF, upload states, and non-mutation, plus backend decoder/storage/route rejection and cleanup tests.
- [x] Validate real browser recording, automated upload, controlled `CARD → FOCUS → HIGHLIGHT` replay, nearby-event coalescing, WebSocket continuity, console cleanliness, SQLite integrity, and opening a resulting WebM in the local media player.

The real browser selected `video/webm;codecs=vp9`. Four raw clips were produced: a 31.16-second manual pipeline clip (2,120,244 bytes), a 32.77-second FOCUS clip (2,220,496 bytes), a 26.02-second HIGHLIGHT clip (1,701,985 bytes), and a 31.03-second combined FOCUS/HIGHLIGHT clip (2,020,982 bytes). All used the real 817×620 canvas at 30 FPS, had non-empty same-stem JSON metadata, and were written without human download interaction. The combined clip preserved `FRIENDSHIP_FORMED` as primary and `HOME_CHANGED` as secondary. After three automated clips the rolling buffer remained about 8.1 seconds, eight chunks, and 0.47 MiB rather than growing with saved history; OFF immediately reduced it to zero.

Raw V1 intentionally excludes DOM HUD/cards/panels/daylight overlay, audio, persistent chunks, remuxing, editing, crop, captions, narration, thumbnails, publishing, and Short Factory. Actual pre-roll is bounded by the current complete recorder epoch and can be shorter just after enabling or rotation. A reload discards the buffer and session metrics; completed files remain on disk.

## Milestone 5C — Short Factory V1

Status: complete on 2026-09-02. This slice is a local/offline media consumer over immutable 5B artifacts and does not change simulation, Event Scoring, Story Threads, Director, capture policy, HTTP/WebSocket, or SQLite.

- [x] Validate same-stem raw WebM/JSON pairs against both structured metadata and real ffprobe facts before processing; preserve every raw input on success or failure.
- [x] Add deterministic `ShortJob` identity/status, primary and secondary trigger evidence, participant names, probe/trim/output fields, generated copy, tool versions, bounded logs/errors, atomic JSON, bounded manifest, completed-job deduplication, and retryable failure isolation.
- [x] Add a single-clip and batch CLI. Default batch accepts only FOCUS/HIGHLIGHT; manual captures require explicit selection or `--include-manual`.
- [x] Compose 1080×1920 H.264/yuv420p/30 FPS MP4 with aspect-preserved centered foreground, dark blurred self-video background, safe-zone factual PT-BR overlays, simple event-preserving trim, and no audio addition.
- [x] Cover romance, social, housing, economy, personal-goal, survival, generic, and manual templates without generated dialogue or unsupported narrative claims.
- [x] Validate real FOCUS, HIGHLIGHT, two-participant/secondary-trigger, and explicit manual outputs through ffprobe, extracted start/event/end frames, full decode, and native media-player playback.
- [x] Keep generated Shorts under ignored `captures/shorts/` while retaining only the directory marker in Git.

Four real raw captures produced four valid vertical Shorts: FOCUS economy (32.667 s, 1,209,186 bytes), HIGHLIGHT romance with two participants (26.000 s, 1,016,210 bytes), FOCUS friendship with two participants plus a nearby housing trigger (31.033 s, 1,188,146 bytes), and explicit manual (31.133 s, 787,092 bytes). Each output is 1080×1920 H.264/yuv420p at 30 FPS, contains no audio stream, and preserved the unstretched 817×620 world view over its own blurred background. Accented PT-BR copy and all safe zones were readable at beginning, trigger, and ending frames; the romance result played normally in the Windows media player.

V1 intentionally remains file/CLI based. It does not watch directories, publish, call platform APIs, schedule uploads, create thumbnails, synthesize narration/TTS/music, call an LLM, or alter story selection. The source capture can remain visually wide because it contains only the real camera recording and no authoritative crop coordinates; the factory preserves that evidence instead of inventing a tighter subject crop.

## Milestone 5C2 — Content Polish Pass

Status: complete on 2026-09-02. This slice changes only deterministic offline editorial planning/composition over the same immutable 5B raws. Simulation, Event Scoring, Story Threads, Director, Capture, frontend, HTTP/WebSocket, and SQLite are unchanged.

- [x] Centralize locale-bound factual PT-BR templates with deterministic variants, title and description stub for romance, social, housing, economy, personal-goal, survival, fallback, and manual events.
- [x] Replace the all-clip static information stack with a finite hook → identity/context → exact event reinforcement → breathing room → branded ending timeline.
- [x] Reserve explicit platform-safe margins and keep critical text away from the right and lower interaction regions.
- [x] Preserve complete legacy raws through `FULL_SCENE`; enable `FOCUS_CROP` only for a dimension-matched authoritative participant region, with a subtle maximum 1.045× zoom and an explained fallback.
- [x] Persist timeline, crop strategy/reason/plan, locale/template variant, title, description, reinforcement, and ending additively in each job while retaining V1 manifest readability.
- [x] Generate and inspect real romance, economy, social/nearby-housing, and manual Shorts at 0 s, 1 s, 3 s, before/at/after the trigger, and the ending.
- [x] Compare V1/V2 romance and economy outputs, full-decode every V2 MP4, probe codec/dimensions/FPS/pixel format, and complete native-player playback.

The V1 comparison exposed its concrete presentation weakness: hook, people, context, category, time, and brand stayed on screen for the entire clip, and centered text could be visibly clipped while the source camera moved. V2 keeps the same evidence and dimensions but stages information, left-aligns the upper editorial stack, reinforces the event only at its true offset, and adds a distinct ending. No visual defect remained after the final four-video inspection.

All four current raws lack an authoritative focus rectangle, so the real V2 outputs correctly use `FULL_SCENE`. The real `FOCUS_CROP` FFmpeg path was additionally exercised with an ignored controlled validation copy carrying a dimension-matched region and produced a valid, undistorted 1080×1920 artifact; it is not presented as production evidence. The social raw also contains `HOME_CHANGED` only as a secondary trigger without its own captured real-time offset; it is acknowledged generically rather than falsely presented as a timed primary housing Short. No primary goal raw exists in the retained set. Templates and crop contracts are covered by tests, but new primary source evidence is required before honest real housing/goal or Focus Crop examples can be produced.

LLM integration and live/content-platform integrations remain out of scope until separately planned after the simulation is valuable without them.

## Milestone 5C3 — Social Readability / Visual Communication Pass

Status: complete on 2026-09-02. This slice is a frontend-only presentation observer over the unchanged Milestone 4C2 world, 5A1 scoring, 5A2 Director, 5B capture, and 5C2 Short Factory.

- [x] Add a pure deterministic `VisualCommunicationLayer` with centralized PT-BR templates, stable variant selection, finite durations, priorities, per-agent thought cooldown, one-text-per-agent conflicts, and conservative global limits.
- [x] Replace always-on action marks with brief structured-start indicators for eating, work, shopping, rest, sleep, and social activity.
- [x] Classify conversations from their real affinity delta and show only a deterministic relevant fraction as one/two-step snippets; keep neutral, positive, and negative outcomes distinct.
- [x] Keep unilateral romantic interest directional, distinguish mutual interest from formal dating, and make relationship start/end, friendship, and rivalry unambiguous without inventing dialogue or state.
- [x] Derive occasional thoughts only from explicit hunger, energy, reserve, imminent work, active goal, or contextually active romantic-interest state.
- [x] Render compact pooled bubbles inside Phaser, following real interpolated agent coordinates with camera zoom, viewport clamping, shared pair anchors, and overlap-safe sequential dialogue.
- [x] Let an existing Director FOCUS/HIGHLIGHT raise only message priority; preserve scoring, queueing, camera, preemption, and manual override unchanged.
- [x] Expose template/source/priority/duration/reason only in Debug DOM while keeping all spectator communication inside the canvas and therefore inside unchanged `captureStream()` raws.
- [x] Cover the requested positive/negative, unilateral/mutual/dating, need-state, simultaneous-priority, replay-determinism, action-start, Director-priority, and cleanup contracts in frontend tests.
- [x] Validate controlled thought/action/social/bond/romance scenes at 1440×810, 1366×768, and 390×844; verify readable PT-BR/emoji glyphs, canvas bounds, one canvas, stable DOM count, and no accumulating presentation objects.
- [x] Produce real VP9 WebM captures for social conflict, mutual romantic interest, and formal relationship start; transform them with the unchanged 5C2 pipeline and inspect the event frames in 1080×1920 H.264 outputs.

The inspected Shorts communicate the event from the recorded scene itself: the social clip shows a negative conversation bubble, the romance clip states reciprocal interest without implying dating, and the formal clip states that the namoro began while both participants are framed. A concrete wording duplication in the initial formal sample (`Agora estão namorando` both inside the scene and in the 5C2 reinforcement) was corrected only in the canvas template to `O namoro começou`; a replacement real raw/Short confirmed distinct but complementary wording. The 5C2 templates, timeline, crop contract, and media policy remain unchanged.

5C3 intentionally adds no LLM, free dialogue, text memory, voice/TTS, audio/music, lip sync, facial-animation system, new action, simulation rule, scoring change, Director decision, capture policy, advanced crop, or publication integration.

## Milestone 5C4 — Authoritative Character Framing / Capture Metadata

Status: complete on 2026-09-04. This slice adds only authoritative presentation geometry between the existing Director/canvas capture and the offline Short Factory. Simulation, scoring, story threads, Director admission/preemption, visual-communication meaning, HTTP/WebSocket world state, and SQLite are unchanged.

- [x] Measure real Phaser participant and visible communication bounds only after an existing FOCUS/HIGHLIGHT camera settles; merge a short bounded sample envelope with deterministic padding and clamping.
- [x] Keep sampling tied to a stable moment identity so WebSocket snapshot replacement does not retrigger camera movement or reset the window.
- [x] Extend raw metadata additively to schema 1.1 with source/confidence, ordered participants, world/screen/normalized geometry, real canvas resolution, camera state, Director/event/simulated/sample timestamps, sample count, eligibility, and reason.
- [x] Strictly cross-validate nested/summary metadata at upload while preserving schema 1.0 compatibility and immutable raw pairs.
- [x] Prefer schema 1.1 geometry in Short Factory 1.2; require ffprobe dimension agreement and complete participant coverage; retain legacy editorial-region behavior and explained `FULL_SCENE` fallback.
- [x] Avoid double-padding authoritative regions and retain the existing maximum 1.045× slow zoom, 1080×1920 H.264/yuv420p/30 FPS output, and temporal/safe-area copy.
- [x] Validate real social, romantic-relationship, and goal captures through MediaRecorder → upload → Short Factory, inspect focused and full-scene comparisons, and prove an old schema 1.0 raw still produces a valid fallback Short.
- [x] Inspect 1440×810, 1366×768, and 390×844 layouts; keep native adaptive canvas resolution and deliberately fall back on the narrow viewport when a safe two-person crop cannot exist.

Real schema 1.1 raws were 831×620 VP9 at roughly 0.10–0.11 MiB/s. The final social, romance, and goal outputs used `FOCUS_CROP` with a 348×620 source crop and retained every primary participant plus the relevant in-scene bubble; all probe as 1080×1920 H.264/yuv420p at 30 FPS. Full-scene comparison frames preserve more environment but make the participants and communication materially smaller. The focused versions make the factual scene readable without distortion or relying only on the editorial hook.

Two concrete integration defects were corrected: immutable snapshot object replacement repeatedly restarted the Director camera/sample window, and the first factory implementation padded an already padded authoritative region a second time, unnecessarily rejecting a valid pair. Stable scalar effect dependencies and a source-specific padding policy fixed those issues without changing any behavior or Director threshold.

5C4 intentionally adds no detection/tracking model, face recognition, invented focus point, fixed offscreen renderer, camera authority, simulation feedback, LLM, dialogue, audio, publication, or platform integration.

## Milestone 5D — Pilot Hardening

Status: complete on 2026-09-06. This slice adds operational evidence and recovery around the existing local pipeline. It changes no agent behavior, narrative score, Director decision, capture trigger, visual communication, or framing rule.

- [x] Add explicit process-local `OK`/`DEGRADED`/`FAILED` simulation health with task state, monotonic tick/save ages, save duration, and preserved exception/traceback evidence.
- [x] Make a fatal loop or persistence exception visible without silent restart or unsafe post-failure save; expose process health separately from combined readiness.
- [x] Poll health/storage independently in Debug so a dead world stream cannot retain a false green indication.
- [x] Add separate 60-second ffprobe and 900-second render timeouts to every native media invocation; kill/wait the direct child, preserve inputs, fail the job, continue batch, and retain retry.
- [x] Add cached warn-only budgets for raws/quarantine, Shorts, SQLite size/growth and free disk, with rate-limited diagnostics and no automatic deletion.
- [x] Publish new captures behind `.pending/<capture-id>` until the flushed, fsynced, validated WebM/JSON pair is complete; retain legacy schema 1.0/1.1 flat-pair compatibility.
- [x] Add an explicit dry-run recovery scanner plus idempotent reasoned quarantine for orphan WebM/JSON, abandoned temp/pending, interrupted upload and invalid pair evidence.
- [x] Add deterministic failure injection for fatal simulation tasks, failed/delayed saves, ffprobe/FFmpeg timeout, budget thresholds, active-upload exclusion and real process death after either publication rename.
- [x] Document local-only pilot operations. The unauthenticated capture endpoint remains bound to loopback and publication remains manual.

No MediaRecorder watchdog, retry queue expansion, SQLite event purge, foreign-key mode change, manifest multiprocess lock, temporal crop, protocol redesign, code splitting, automatic publishing, or simulation/content feature is included.

## Milestone 5C5 — Temporal Framing Polish

Status: complete on 2026-09-07. This slice is an offline/editorial refinement over the completed 5C4 geometry and 5D operational guardrails. It changes no simulation, Utility AI, social/economic/romantic state, Event Scoring, Story Thread, Director decision, gameplay camera, capture admission/timing, WebSocket, HTTP world contract, or SQLite data.

- [x] Retain the first and last real authoritative focus samples and derive a complete absolute plus raw-relative temporal validity contract from actual pre-roll.
- [x] Extend capture schema 1.1 additively and cross-validate completeness, ordering, trigger/pre-roll reconciliation, focus-region timestamps, and raw-duration bounds while preserving old 1.0/1.1 sidecars.
- [x] Add deterministic trim-aware `TEMPORAL_FOCUS` planning with persisted source/output offsets, transition duration, strategy, source resolution, and explicit fallback reason.
- [x] Compose the existing full scene and 5C4 focal crop as complete FFmpeg frames with symmetric transitions capped at 0.45 seconds; require at least 1.2 seconds of usable focus evidence.
- [x] Keep old schema 1.0 in `FULL_SCENE`, old/partial-but-valid schema 1.1 in conservative `FOCUS_CROP`/`LEGACY_STATIC`, and invalid/unsafe/vertical/short-window evidence in explained `FULL_SCENE`.
- [x] Cover beginning/central/trimmed/end events, pair/single/border geometry, short window, vertical fallback, deterministic replay, manifest persistence, schema rejection, and the complete-frame blend expression.
- [x] Reuse the three immutable 5C4 social, romance, and goal raws; render and fully decode the temporal variants; compare `FULL_SCENE`, static 5C4 `FOCUS_CROP`, and 5C5 `TEMPORAL_FOCUS`; reproduce every temporal MP4 from beginning to end.

All three real outputs are 1080×1920 H.264/yuv420p at 30 FPS. Social used a 7.558–9.058 s focus window in a 26.533 s Short (1,693,202 bytes; 68.171 s render); romance used 7.127–8.627 s in 26.267 s (1,740,416 bytes; 68.520 s); goal used 7.318–8.818 s in 25.900 s (1,648,821 bytes; 64.409 s). Each used a 0.45-second transition. Full scene preserved context but left agents small; static crop improved legibility but removed context throughout; temporal focus preserved the opening/ending map and made agents plus in-canvas communication readable only around the real moment. It was visually superior in all three cases.

The first real temporal render exposed a concrete blend defect: the filter emitted the scalar transition weight as pixel data, producing dark/green frames. The corrected graph blends both complete frames (`A*(1-w)+B*w`), and a focused regression test now asserts that contract. No raw, Director rule, camera behavior, or content template changed.

5C5 intentionally adds no subject tracking, multiple moving crop windows, optical flow, detection model, gameplay-camera change, capture redesign, audio, TTS, LLM, publication, platform API, or new simulation/content system. The extra FFmpeg branch makes temporal rendering more expensive than either static composition, so it remains bounded, offline, sequential, and protected by 5D timeouts.
