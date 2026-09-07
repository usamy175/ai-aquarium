# AGENTS.md

## Project goal

AI Aquarium is a persistent 2D social simulation. The long-term goal is a small autonomous society that creates emergent stories. The current product boundary is Milestone 5D: local pilot hardening for observable simulation liveness, bounded media subprocesses, warn-only disk budgets, and recoverable capture publication. It does not change the completed Milestone 4C2 simulation, 5A1 scorer, 5A2 Director, 5C3 visual communication, or 5C4 framing.

Do not add LLMs, external AI APIs, streaming-platform integrations, or milestone 2+ behavior unless explicitly requested.

## Architecture

- `backend/src/ai_aquarium/domain.py`: typed domain snapshots and enums.
- `backend/src/ai_aquarium/clock.py`: simulation time; no wall-clock business rules.
- `backend/src/ai_aquarium/events.py`: structured event creation.
- `backend/src/ai_aquarium/event_scoring.py`: observer-only deterministic relevance scoring, semantic repetition, continuity, and bounded story threads.
- `backend/src/ai_aquarium/needs.py`: pure hunger/energy progression and threshold detection.
- `backend/src/ai_aquarium/mood.py`: pure mood recovery, bounded stimuli, causes, and centralized parameters.
- `backend/src/ai_aquarium/mood_influence.py`: bounded, survival-scaled mood adjustments to existing Utility AI scores.
- `backend/src/ai_aquarium/goals.py`: deterministic contextual goal selection, measurable progress, lifecycle, cooldowns, and terminal transitions.
- `backend/src/ai_aquarium/goal_influence.py`: bounded, survival-scaled active-goal adjustments to existing Utility AI scores.
- `backend/src/ai_aquarium/decision_engine.py`: pure Utility AI candidates, considerations, normalized scoring, and deterministic selection.
- `backend/src/ai_aquarium/personality.py`: seeded personality generation and bounded score modifiers; no action effects.
- `backend/src/ai_aquarium/social.py`: partner discovery, bilateral reservations, conversations, symmetric affinity, bounded memories, and formal bond transitions.
- `backend/src/ai_aquarium/romance.py`: directional attraction learning, romantic compatibility, interest hysteresis, and mutual-state detection from completed social history.
- `backend/src/ai_aquarium/romantic_relationships.py`: symmetric dating formation, stability, exclusivity, deterioration, breakup, and transition evidence.
- `backend/src/ai_aquarium/actions.py`: action lifecycle, duration, progress, and one-shot effect orchestration.
- `backend/src/ai_aquarium/resources.py`: integer-cent money and minimal food purchase/consumption mutations.
- `backend/src/ai_aquarium/economy.py`: deterministic housing profiles, recurring-expense periods, reserve transitions, bounded sleep-comfort effect, and persistent residential evaluations/moves.
- `backend/src/ai_aquarium/employment.py`: versioned deterministic job assignment, work-window schedule math, legacy migration, and idempotent daily salary payment.
- `backend/src/ai_aquarium/world.py`: deterministic versioned map, structured location capabilities, agents, and destinations.
- `backend/src/ai_aquarium/simulation.py`: authoritative tick loop and orchestration.
- `backend/src/ai_aquarium/persistence.py`: SQLAlchemy/SQLite repository.
- `backend/src/ai_aquarium/api.py`: thin HTTP/WebSocket transport.
- `backend/src/ai_aquarium/capture.py`: strict metadata validation and fixed-directory raw WebM storage; no simulation or SQLite dependency.
- `backend/src/ai_aquarium/operations.py`: process-local simulation liveness and failure evidence.
- `backend/src/ai_aquarium/storage_status.py`: cached warn-only storage accounting and budgets.
- `backend/src/ai_aquarium/capture_recovery.py`: explicit capture transaction lease, publication barrier, recovery, and quarantine.
- `backend/src/ai_aquarium/short_templates.py`: locale-bound factual editorial templates and deterministic variants derived only from structured capture metadata.
- `backend/src/ai_aquarium/short_factory.py`: offline raw-pair validation, deterministic timeline/framing planning, FFmpeg composition, bounded job manifest, deduplication, and failure isolation.
- `backend/scripts/short_factory.py`: explicit single-clip and batch CLI; no API or simulation-loop integration.
- `frontend/src/aquarium/`: Phaser rendering only.
- `frontend/src/aquarium/spectator.ts`: pure presentation policy for modes, ambient time, important-event cards, temporary indicators, selection, and camera framing.
- `frontend/src/aquarium/director.ts`: pure frontend attention policy, bounded `DirectedMoment` queue/history, preemption, thread continuity, diversity, manual override, and presentation metrics.
- `frontend/src/aquarium/visualCommunication.ts`: pure deterministic event/state-to-communication policy, centralized PT-BR templates, priority, cooldown, duration, and concurrency limits.
- `frontend/src/aquarium/VisualCommunicationRenderer.ts`: bounded pooled Phaser bubble renderer that follows real agent coordinates and remains inside the camera viewport.
- `frontend/src/aquarium/focusFraming.ts`: pure bounded geometry sampling and merge policy for authoritative Director participant/communication regions.
- `frontend/src/aquarium/capture.ts`: pure capture eligibility, rolling-buffer bounds, session timing, overlap, and upload-state transitions.
- `frontend/src/aquarium/rollingCapture.ts`: `captureStream()`/`MediaRecorder` adapter and explicit local upload client.
- `frontend/src/`: React presentation and transport client.

The backend owns all simulation state. Never move decision rules, movement authority, time progression, or economic logic into Phaser/React. Routes must not contain simulation rules. Domain code must not import FastAPI, Phaser, React, or database models.

## Conventions

- Python 3.12+, full typing, Pydantic at boundaries, SQLAlchemy 2 style.
- Keep deterministic behavior derived from the configured seed.
- Generate personality from the world seed and stable agent IDs. Never use process-randomized hashes or wall-clock randomness.
- Emit typed `WorldEvent` objects; never scatter event strings through business logic.
- Prefer small action/scorer objects when the decision engine grows; do not build a giant conditional inside `Agent` or `SimulationEngine`.
- Keep WebSocket payloads versionable and snapshots immutable at the transport boundary.
- TypeScript strict mode; Phaser scenes render server state and do not invent authoritative state.
- User-facing UI copy is in Portuguese; identifiers and technical documentation use English.

## Commands

Create and activate `.venv`, then install `python -m pip install -e ".\backend[dev]"`.

Before and after backend changes:

```powershell
python -m pytest backend/tests
python -m ruff check backend/src backend/tests
python -m mypy backend/src
```

Before and after frontend changes:

```powershell
cd frontend
npm run lint
npm run typecheck
npm run build
```

Run locally with:

```powershell
python -m uvicorn ai_aquarium.api:app --reload --app-dir backend/src
cd frontend; npm run dev
```

## Change rules

1. Preserve SQLite migration compatibility or provide a migration/reset note.
2. Add tests for clock, simulation decisions, events, deterministic behavior, and persistence changes.
3. Keep the event schema stable; additive metadata is preferred over breaking changes.
4. Do not duplicate authoritative state in the frontend. Interpolation is visual only.
5. Do not couple future LLM adapters to the simulation loop. They must implement the same future decision-provider boundary as Utility AI scoring.
6. Hunger is a pressure value (0 satisfied, 100 critical); energy is a resource value (100 rested, 0 exhausted). Advance both from simulated minutes, never wall-clock minutes.
7. Action selection belongs in `decision_engine.py`; action lifecycle/effects belong in `actions.py`; orchestration and event publication belong in `simulation.py`.
8. Timed actions are mutually exclusive and use simulated-minute timestamps. `SLEEP` may be `MOVING_TO_TARGET` before becoming `IN_PROGRESS` at home.
9. Store money as non-negative integer cents. `resources.py` owns resource mutations; the decision engine only selects economically possible actions.
10. `BUY_FOOD` must reach the market before execution. Purchases have fixed prices and unlimited market supply until later milestones explicitly expand the economy.
11. `WORK` must reach the assigned workplace, may wait there for the scheduled start, and pays only after completing that day's shift.
12. `last_paid_work_day` is the durable salary idempotency key. Do not infer work completion or payment from wall-clock time.
13. Utility candidates only evaluate availability and score considerations. They never move agents, mutate needs/resources, pay salary, or publish events.
14. Keep Utility parameters centralized, scores normalized to 0–1, unavailable reasons explicit, and tie-breaking stable by candidate order.
15. `last_decision` is transient observability state. Do not persist decision histories or emit per-tick decision events; timed actions remain committed until completion.
16. Personality traits are durable integer values from 0–100. Sociability affects `SOCIALIZE`; generosity affects social compatibility and completed-conversation outcomes, not unrelated actions.
17. Personality modifies candidate scores after base Utility AI evaluation. Keep base score, per-trait modifiers, survival scale, and final score explainable in snapshots.
18. Critical hunger or energy pressure must suppress personality influence so survival behavior remains authoritative.
19. Impulsivity may vary close choices only through deterministic seed/agent/simulated-minute inputs. It must not use global randomness or interrupt committed actions.
20. Social interactions are bilateral reservations owned by `SocialSystem`. Both agents share one interaction ID and phase; never reserve one participant twice.
21. Affinity is one symmetric pair record keyed by sorted agent IDs and clamped to −100..100. Do not create directional duplicates.
22. Social memories are typed, bounded per agent, and persisted atomically with agents, relationships, interactions, and events.
23. `SOCIALIZE` may compete only while survival needs are non-critical and both participants are otherwise available. Romantic interest and dating may apply only bounded partner-ranking bonuses; jealousy, gossip, groups, reputation, gifts, and social obligations remain out of scope.
24. Personality compatibility is centered against the fixed expected-pair baseline before affecting affinity. Preserve that neutral meaning and deterministic pair ordering; memories and cooldowns must not become implicit outcome modifiers.
25. Location behavior is selected from structured `LocationFunction` capabilities. Do not infer food retail or employment behavior from display names or visual categories.
26. Mundo V2 employment is deterministic from the world seed and stable agent IDs, independent of personality and input order. Preserve the fixed staffing mix unless a later scoped calibration explicitly changes it.
27. Legacy employment migration must finish an active persisted `WORK` action under its original contract before adopting the current employment version. Never change workplace, schedule, or salary mid-shift.
28. Formal relationship state is symmetric and derived only from continuous affinity, accumulated interactions, simulated relationship age, and bounded recent memories. Keep criteria centralized in `SocialParameters`/`SocialSystem`.
29. Bond transitions use hysteresis and completed-interaction idempotency. Never transition directly between `FRIEND` and `RIVAL`; each direction must pass through `NEUTRAL` on separate completed conversations.
30. Friendship and rivalry may modify partner ranking only by bounded amounts. Preserve pair cooldown, novelty, recency, third-party opportunity, and rival re-contact; formal state must not mutate affinity outcomes or override survival/work availability.
31. Persist formal bond fields additively and emit transition events only on real state changes. Future social systems must consume relationship snapshots/events through domain boundaries rather than insert rules into transport or rendering code.
32. Mood is one persistent valence from −100 to +100 with a neutral baseline. Advance its exponential recovery only from simulated minutes; never wall-clock time or frame count.
33. Apply mood stimuli only for centralized meaningful causes. Passive recovery belongs in snapshots and must not emit `MOOD_CHANGED`; explicit significant stimuli may emit one structured event per affected agent.
34. Mood adjusts scores only after base Utility AI and personality, remains separately explainable, and uses the same survival suppression boundary. It never changes availability, work commitments, action effects, or economic mutations.
35. Shared conversation mood may alter affinity only through the bounded component in `social.py`. Keep it small relative to compatibility/noise and do not let the resulting mood stimulus feed back into the conversation that produced it.
36. Existing worlds migrate to neutral mood without resetting affinity, memories, bonds, employment, resources, actions, or event history. Persist mood value, baseline, simulated-time timestamp, and schema version atomically with the agent.
37. Personal goals are persistent medium-term intent, never action executors. Selection and progress belong in `goals.py`; score influence belongs in `goal_influence.py`; lifecycle orchestration and significant event publication belong in `simulation.py`.
38. Goal selection must remain deterministic from seed, stable agent ID, selection count, personality, and current life context. Do not use global randomness, rigid trait-to-goal mappings, or artificial population quotas.
39. Every goal needs explicit measurable progress, a multi-day minimum duration, limited completion/abandonment conditions, delayed replacement, and same-type cooldown. Emit only lifecycle transitions; never progress-per-tick events.
40. Goal influence runs after personality and mood, stays separately explainable, cannot make an unavailable action available, and uses the same survival suppression boundary. Goals must not change action effects, partner ranking, relationship criteria, economic mutations, or committed-action lifecycle.
41. Recurring expenses advance only from explicit simulated periods. `last_recurring_expense_period` is the durable idempotency key; never infer a due period from wall-clock time.
42. `resources.py` remains the only money mutator. Recurring charges never create a negative balance or debt and must preserve the configured one-package survival reserve; a missed charge is an explicit state/event, not a retry loop.
43. Housing cost and comfort are deterministic residence properties, not social prestige. Comfort may only apply the centralized small multiplier to sleep recovery.
44. Keep liquid balance, cumulative income, cumulative expenses, reserve days, and net worth distinct. Until owned assets or debt are explicitly introduced, net worth equals liquid balance.
45. Financial pressure may adjust the existing `WORK` consideration and goal context only. It cannot change action availability, work schedules, salary, purchase effects, social ranking, or critical survival authority.
46. `BUILD_SAVINGS` remains a current-liquid-balance goal. Do not reinterpret it as protected cash, property, or investment without a separately scoped migration.
47. Residential evaluations advance only from explicit simulated periods and persisted cumulative-accounting baselines. Never move from one instantaneous balance threshold, wall-clock time, or per-tick noise.
48. A home change is an atomic planned economic transition, not a timed physical action. `resources.py` charges its configured cost, `economy.py` updates `home_id` plus profile fields, and `simulation.py` emits one `HOME_CHANGED` event. Do not add `MOVE_HOME` without a future physical workflow that materially requires it.
49. Upgrades require multi-period stability, reserve before and after the move, and projected operating coverage. Downgrades require persistent pressure. Both remain subordinate to critical survival, use a long cooldown, move only one adjacent profile, and persist the last evaluation/change for explanation and restart idempotency.
50. The five residences are shared residential profile locations with no ownership, capacity, prestige, or class semantics. Mobility may affect only actual home location, recurring cost, moderate sleep comfort, and accounting; it must not alter personality, salary, social compatibility, or bond rules.
51. Romantic attraction is a distinct directional record: `A → B` and `B → A` never share state or numeric attraction. Keep it non-negative, bounded to 0–100, adult-only, and independent from symmetric affinity and formal friendship/rivalry.
52. Update attraction only after an idempotently completed bilateral conversation, from accumulated interactions, relationship age, bounded recent memories, directional compatibility, affinity, formal bond, and the pre-outcome shared mood context. Never create strong attraction at initialization or from proximity alone.
53. `INTERESTED` formation requires centralized minimum attraction, history, age, and positive consistency. Ending uses a lower threshold, minimum duration, and contrary history/rivalry. Emit directional and mutual events only on real transitions and persist the completed-interaction keys.
54. Existing interest may modify social partner ranking only through a bounded bonus smaller than the friendship bonus and reduced by low novelty. It cannot change social availability, bypass cooldown/distance/work/survival rules, reserve a partner, or alter conversation outcomes.
55. Romantic state must not mutate personality, goals, money, housing, salary, needs, affinity, or formal bonds. The UI explains directional attraction separately from the authoritative symmetric dating state; courtship actions and romance goals remain out of scope.
56. `RomanticRelationshipSystem` owns one symmetric sorted-pair record with only `NONE`/`DATING`. Directional attraction remains owned by `RomanticSystem`; never collapse the two models or infer one direction from the other.
57. Dating formation is evaluated only after a real idempotently completed conversation. It requires sustained mutual interest, both attraction thresholds, minimum interaction history, positive bounded memories, acceptable affinity, no rivalry, and no active partner for either participant.
58. An agent may participate in at most one active dating relationship. Validate exclusivity in the domain service, before repository writes, after reload, and before snapshots; never resolve overlapping persisted state by silently choosing a partner.
59. Dating stability is a separate bounded 0–100 value derived from both directional attractions, symmetric affinity, recent conversation memories, interaction frequency/recency, and a small mood context. It must not be aliased to affinity or changed directly by economic state.
60. Breakup requires minimum relationship duration, low-stability hysteresis across multiple completed interactions, and a structural deterioration reason. A breakup preserves directional attractions, affinity, friendship/rivalry, goals, and accounting; it emits one event plus bounded memories and temporary mood stimuli.
61. Dating may only strengthen existing partner ranking by a bounded novelty-attenuated amount. It cannot reserve a partner permanently, create `DATE`, bypass cooldown/distance/work/survival/action commitment, or prevent either participant from socializing with third parties.
62. Spectator and Debug are frontend presentation modes over the same immutable snapshot. Switching modes must never restart, advance, mutate, or reinterpret the world.
63. Spectator mode exposes only human-readable summaries by default. Debug mode must retain Utility AI, score decomposition, personality, mood, goals, accounting, housing explanations, relationships, directional attraction, and dating stability.
64. Character appearance is a fixed ten-entry visual catalog keyed by stable agent ID. Appearance must not depend on personality, mood, money, housing, relationships, or frame rate; unexpected future IDs may use only a deterministic fallback.
65. Day/night tint, action poses, mood cues, event cards, indicators, selection, and camera movement are non-authoritative. They consume simulated time and existing structured events but never create domain actions, outcomes, dialogue, or events.
66. Important-event presentation uses an explicit bounded allowlist, one visible card, a short queue, and finite indicators. Automatic focus is optional, must yield to manual camera input, and is only a reusable visual primitive—not Director/Event Scoring.
67. `EventScoringSystem` observes each immutable `WorldEvent` only after it is produced. It must never alter Utility AI, availability, actions, movement, needs, resources, economy, goals, mood, social state, attraction, dating, simulation time, or event metadata.
68. Keep event relevance deterministic and explainable as clamped base + rarity + semantic repetition + magnitude + continuity. Base values and all limits belong in `event_scoring.py`; no ML, LLM, wall-clock time, random signal, opaque heuristic, or visual state may participate.
69. Semantic repetition keys use event meaning plus participants rather than unique event ID. Directional romantic transitions preserve source/target order; symmetric story IDs sort participant IDs. Rarity must remain capped below narrative significance for routine events.
70. Observer history is bounded to 128 scored events and 128 thread summaries. Repetition fades to zero after three simulated days; continuity and active threads expire after 60 simulated days. Persist only the bounded observer state needed for restart determinism, atomically with the source events.
71. `ScoredEvent` and `StoryThread` remain observer outputs, never presentation commands or simulation inputs. Milestone 5A2 may consume them only through the frontend Director boundary below.
72. `DirectedMoment` is ephemeral frontend presentation state, never a `WorldEvent`, persistence row, or source of score. It may only choose `IGNORE`, `CARD`, `FOCUS`, or `HIGHLIGHT` from the backend-authored score and existing visual targets.
73. Keep Director parameters centralized in `director.ts`: thresholds, minimum exposure, durations, inter-moment cooldown, preemption margin, queue/history limits, category-recency window, same-thread extensions, and manual-override cooldown. Do not duplicate or reinterpret the 5A1 scoring formula.
74. Only `FOCUS` and `HIGHLIGHT` may move the camera. `CARD` must remain camera-neutral. Missing participants/location must degrade safely to a card; never invent a visual target.
75. Manual pan, zoom, agent selection, follow, overview, or location focus immediately cancels the active automatic moment and queued takeover. The Director must then wait through its local manual cooldown and must never restore or fight the camera during that interval.
76. Preemption requires the current level's minimum exposure, a strictly higher presentation level, and at least a 20-point source-score margin. Same-thread events may update and extend the current moment at most twice and never beyond the centralized maximum duration.
77. The automatic queue is deduplicated and capped at four. Visual decision history is local and capped at 30, retaining at most eight ignored samples; aggregate presentation metrics may remain cumulative for the current browser session only. Director OFF consumes/observes new scores for Debug but produces no card, focus, highlight, or queued replay.
78. Reuse the Visual Pass V2 card and camera primitives. Do not add a parallel card stack, frontend StoryThread model, heavy per-frame policy, generated narrative, publication integration, or Director-to-simulation feedback.
79. Raw capture is opt-in and frontend-local. OFF means no recorder, stream, buffer, pending retry, or new file; ON must remain visibly indicated. Reload may discard the buffer and session metrics.
80. Capture consumes an already-created `DirectedMoment` only. By default only `FOCUS` and `HIGHLIGHT` start a session; `CARD` never creates a clip. Capture must not influence score, Director lifecycle, camera, manual override, simulation speed, or authoritative state.
81. Use only the actual Phaser canvas as the V1 source. The raw clip includes world, characters, Phaser effects, and the camera that really occurred. React DOM HUD, event cards, daylight overlay, controls, and panels are intentionally excluded.
82. Keep capture timing and memory limits centralized in `capture.ts`: 15-second maximum pre-roll epoch, 20-second post-roll, 50-second total session cap, one encoder, 64 chunks, and 32 MiB. A nearby eligible event extends the active session and becomes bounded secondary metadata; the primary trigger is immutable.
83. Browser capability and WebM codec selection must use `MediaRecorder.isTypeSupported`, preferring VP9 then VP8. Recorder/upload failure is auxiliary UI state and must never become a world, Director, or React fatal error. Retain at most one failed upload for explicit retry; never use SQLite or localStorage for video chunks.
84. `POST /api/captures/raw` is the only capture write boundary. It accepts a raw validated WebM body plus bounded base64 JSON metadata, generates its own ID/filenames, streams into the configured fixed directory, caps size, and never accepts a client path or filename.
85. Every saved WebM must have a same-stem JSON containing primary and secondary triggers, score/components, category, participants, thread, simulated timestamp, pre/post timing, actual duration, resolution, FPS, MIME/codec, and presentation level. Raw capture itself stops before editing and remains unchanged when its artifacts are later consumed by Short Factory.
86. Short Factory is an offline/backend pipeline only. It reads immutable same-stem raw WebM/JSON pairs, never deletes or rewrites them, and must not import or feed back into simulation, scoring, story threads, Director, capture, API, WebSocket, or SQLite.
87. Validate the real container, codec, dimensions, duration, size, filenames, trigger level, category, and event type before invoking FFmpeg. One invalid or failed job must produce a bounded `FAILED` record, preserve its raw pair, and not prevent later batch jobs or explicit retry.
88. Automatic batch admission is limited to captured `FOCUS`/`HIGHLIGHT`; `MANUAL_TEST` is accepted only when explicitly requested. Job identity is deterministic from the immutable capture identity plus factory/layout version, completed outputs are deduplicated, and the JSON manifest is capped.
89. Vertical output is 1080×1920 H.264/yuv420p at 30 FPS with no added audio. Preserve source aspect ratio and use Lanczos scaling; never stretch characters or infer a crop target absent from metadata.
90. Overlay copy is deterministic factual PT-BR derived only from structured trigger metadata and the fixed agent-name catalog. Keep hook, participants/context, simulated time/category, event reinforcement, ending, and `AI AQUARIUM` branding inside explicit safe zones; do not generate dialogue, intent, causal claims, durations, or hidden facts.
91. Keep media parameters and tool detection centralized. FFmpeg/ffprobe may be found from explicit CLI paths, `AQUARIUM_FFMPEG_PATH`/`AQUARIUM_FFPROBE_PATH`, or `PATH`; persist their reported versions and processing evidence in each `ShortJob`.
92. Milestone 5C stops at local MP4/JSON generation and playback validation. Do not add publishing, social-platform APIs, upload scheduling, thumbnails, LLM copy, TTS, narration, music, watermark services, or simulation-driven content optimization without a separately scoped milestone.
93. Visual communication is presentation-only. It may consume immutable snapshots, structured events, and the current `DirectedMoment`, but it must never mutate or reinterpret simulation state, event score, Director decisions, action availability, movement, needs, mood, goals, economy, affinity, attraction, or relationships.
94. Audience-facing icons, thoughts, and snippets must be Phaser canvas objects so the existing `captureStream()` boundary records them naturally. Technical diagnostics may remain in Debug DOM; never composite or recapture DOM for 5C3.
95. Keep visual-communication copy factual, short, centralized, and deterministically selected from stable event/participant/time identity. Directional interest must remain directional, mutual interest must not imply dating, and dating transitions must be explicit. Never use `Math.random()`, generated dialogue, invented intent, or unsupported emotional certainty.
96. Enforce one textual communication per involved agent, a conservative global text/icon limit, per-agent thought cooldown, priority replacement, finite durations, bounded seen-state, and pooled renderer objects. Director FOCUS/HIGHLIGHT may raise presentation priority only; it must not change the message meaning or source event.
97. Short overlays are temporal: introduce the factual hook first, identify participants/context next, reinforce the event no earlier than its captured real-time offset, leave breathing room, and close with a finite `AI AQUARIUM` ending. Do not keep the full information stack visible for the entire clip.
98. `FULL_SCENE` is the mandatory safe fallback for legacy/raw captures without an authoritative focus rectangle. `FOCUS_CROP` may be used only when additive metadata matches the probed frame and explicitly covers every primary participant with safe padding; keep zoom subtle and record the crop reason in `ShortJob`.
99. Authoritative focus metadata is presentation evidence only. Derive it from the real settled Director moment, current Phaser camera, real participant display bounds, and visible canvas communication; never from simulation heuristics, image detection, score changes, or inferred subjects.
100. Capture metadata schema 1.1 is additive. Persist source/confidence, ordered primary participants, world/screen/normalized bounds, real canvas resolution, camera state, Director level, event/simulated/sample timestamps, sample count, and crop eligibility. Continue accepting legacy schema 1.0 without fabricating a region.
101. Sample a short bounded envelope only after the automatic camera settles. The final region must cover every primary participant and relevant visible communication, clamp to the captured canvas, and use centralized safety margins. A resize, missing participant, dimension mismatch, unsafe geometry, or excessive width must omit or reject the crop and preserve `FULL_SCENE`.
102. A schema 1.1 focus region already contains its capture-side safety padding. Short Factory must validate it against ffprobe and all primary participants without adding a second padding layer; legacy editorial regions retain their original factory padding policy.
103. Keep capture at the actual adaptive Phaser canvas resolution. Do not create a hidden/offscreen fixed-resolution renderer or upscale the browser source merely to force 1280×720; vertical 1080×1920 normalization remains the offline factory's responsibility.
104. Operational health uses wall-clock monotonic time only for liveness. It is process-local, never persisted, and never enters simulation decisions, events, scoring, Director, or snapshot v0.10.
105. A fatal simulation-loop or persistence exception must remain visible as `FAILED`, retain bounded traceback evidence, and require a process restart. Never silently restart or save potentially partial in-memory mutations after that failure.
106. `/api/health` distinguishes process response from nested simulation state. `/api/readiness` returns non-ready for `DEGRADED`/`FAILED` simulation or storage; the Debug panel polls this route independently of WebSocket progress.
107. Every FFmpeg/ffprobe invocation uses its centralized configured timeout. Timeout kills and waits for the direct child, records a retryable failed job, preserves raw input, cleans temporary output, and lets later batch jobs continue.
108. Storage policy is `WARN_ONLY`: measure published raw/quarantine bytes, Shorts, SQLite and volume space through cached diagnostics. Do not emit narrative events or automatically purge SQLite/media in Milestone 5D.
109. New uploads remain invisible behind `.pending/<capture-id>` until both same-stem files are closed, fsynced, validated, and published. The two final renames are not transactionally atomic together; the pending directory is the reader-visible publication barrier.
110. Short Factory accepts legacy complete 1.0/1.1 flat pairs but never enumerates `.pending`, temporary, quarantine, linked, outside-directory, or incomplete captures.
111. Capture recovery is explicit and offline, defaults to dry-run plus a minimum age, is protected against active uploads, preserves evidence in `captures/quarantine/`, and is idempotent. Never silently delete incomplete artifacts.
