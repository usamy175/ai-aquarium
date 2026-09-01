# Checkpoint — Visual Pass V2 spectator / content ready

Date: 2026-08-31

Implementation base: `403b18e081db4e09510d976b75aefe1d3464b5e6` (`feat: add emergent romantic relationships`).

Scope status: Visual Pass V2 is complete as a frontend-only presentation layer over the unchanged Milestone 4C2 domain. It adds no action, score, decision, need, economy, mood, goal, affinity, attraction, dating, movement, persistence, or event-generation rule. Director/Event Scoring, recording, rolling buffer, Short Factory, publication integrations, LLM/dialogue/voice, and later social/economic systems remain explicitly out of scope.

## Presentation architecture

- `Spectator` is the default. Its selected-agent view is intentionally human: identity, visible mood band, current activity, profession, home and restrained comfort/cost context, goal, formal partner, money/material pressure, friends, and rivals. It never displays Utility score internals.
- `Debug` retains the complete Visual V1 observability surface: needs, mood/recovery, goal/progress, resources, accounting, residential evaluation/change, employment, personality, every social relation and recent memory, dating stability/history, directional attraction, Utility candidates/modifiers/considerations, and position.
- Both modes consume the same live `WorldSnapshot`; the React toggle performs no reconnect, restart, persistence write, or simulation call.
- `spectator.ts` contains pure/testable presentation policy: mode toggling, simulated-time ambient interpolation, explicit important-event mapping, a deduplicated maximum-four-card queue, selected-agent resolution, finite indicator lifecycle, and one/multi-agent camera framing.
- The ten current agent IDs map to a fixed authored appearance catalog. Hair, skin, shirt, trousers, outfit detail, accent, and accessory make every current resident distinct. A deterministic fallback exists only for unexpected future IDs. Mood changes only a small face mark and never changes identity.
- Existing Phaser objects are retained and updated. Each agent can own at most one temporary social/romantic feedback object, which is replaced rather than stacked and destroys itself after 1.7–2.3 seconds. The DOM contains one canvas, one ambient overlay, at most one event card, and bounded feed rows.
- The simulated clock exclusively drives smoothly interpolated dawn/day/dusk/night tint. The overlay is presentation-only and remains below labels, HUD, controls, and cards.
- Camera primitives are `focusAgent`, `focusAgents`, `followAgent`, `focusLocation`, and `returnToOverview`. Important-event focus composes these primitives for 3.8 seconds. Drag, zoom, selection, follow, or overview cancels pending automatic return. Auto Focus can be disabled while cards continue normally.
- Spectator uses an explicit allowlist for friendship/rivalry transitions, romantic interest/relationships, completed goals, home changes, missed expenses, and low reserve. It shows one non-blocking card and a short queue; retained history is marked seen on first load and is not replayed. Debug retains the complete event feed.

## Validation

- Baseline before edits: 168 backend tests, 6 frontend tests, Ruff, mypy strict, ESLint, TypeScript strict, and Vite build all passed.
- Final frontend coverage is 12 tests. Added cases cover mode policy, event-card allowlist/queue/deduplication, camera framing, selected-agent identity, smooth simulated-time ambient derivation, finite indicator lifecycle, deterministic ten-character catalog, and proof that presentation helpers do not mutate their inputs.
- Real-browser validation used a fresh isolated SQLite world and a temporary fixture derived from the real v0.9 snapshot. The normal persistent database was never opened by the fixture and no demonstration state was written to it.
- Verified in the real browser: Spectator, Debug, immediate switching, canvas selection, visible selected state, follow start/stop, zoom, pan, overview, event auto-focus on/off, friendship, rivalry, formal romance, work, sleep, active conversation, day/dusk/night, concise/full feeds, 1440×810, 1366×768, and 390×844.
- Cards were observed for `FRIENDSHIP_FORMED`, `RIVALRY_FORMED`, and `ROMANTIC_RELATIONSHIP_STARTED`. Auto-focus framed involved agents; disabling it kept the overview stable while the card/feed still updated.
- A clean browser session reported zero console errors or warnings. Across a 12-second live sample, the canvas count stayed at one and DOM nodes changed only from 146 to 141 as finite cards expired; there was no accumulating visual object/DOM symptom.
- HTTP returned snapshot v0.9 with ten agents. Real and fixture WebSockets delivered `world_update` v0.9, and the UI transitioned away from `Ao vivo` during a controlled stop then returned to `Ao vivo` after restart. The isolated real database returned `integrity_check=ok` and zero foreign-key violations.
- The Vite production payload changed from 1,436.62 kB / 393.41 kB gzip JS and 22.12 kB / 5.31 kB gzip CSS to approximately 1,449.40 kB / 396.76 kB gzip JS and 28.42 kB / 6.58 kB gzip CSS. The small increase is bounded presentation code; the existing Phaser chunk-size warning remains non-blocking.
- `git diff 403b18e -- backend` is empty. Therefore deterministic decisions, conversations, shifts, purchases, needs, economy, goals, bonds, attraction, and formal romance remain byte-for-byte on the 4C2 backend. The validated 30/100-day metrics below remain the causal baseline; no long simulation was repeated for a frontend-only diff.

## Current limitations

- Important-event relevance is a deliberately small explicit allowlist, not Event Scoring or a Director.
- Cards contain deterministic template copy from structured metadata; there is no generated dialogue.
- Automatic focus is a short two-agent/agent framing primitive. It does not choose scenes, predict stories, record footage, or preserve a rolling buffer.
- Agents use lightweight code-native figures rather than frame-rich sprite sheets. Recognition comes from the fixed catalog, action pose, accessory/outfit detail, name-on-focus/zoom, and selection mark.
- The existing large Phaser bundle warning remains. No new dependency, particle system, generated texture loop, or per-frame DOM update was added.

## Behavioral baseline — Milestone 4C2

The 4C2 implementation base was `55759e18e59299499bef7508ec617493a2fb9419` (`feat: add directional romantic interest`).

Scope status: Milestone 4C2 is complete. It adds sparse, exclusive, symmetric, persistent `DATING` relationships and history-driven breakup over the unchanged 4C1 directional-attraction model. It does not add marriage, sexual behavior, children, jealousy, infidelity, simultaneous relationships, polyamory, a dating market, romance actions/goals, gossip, class, advanced economy, LLMs, or later milestones.

## Architecture and behavioral contract

- `romance.py` still owns independent `A → B` and `B → A` attraction and `NONE`/`INTERESTED`. The new `romantic_relationships.py` owns one sorted symmetric pair with only `NONE`/`DATING`; affinity and `FRIEND`/`RIVAL` remain in `social.py`.
- Formation is evaluated only after an idempotently completed conversation. It requires fourteen days of sustained mutual interest, attraction at least 35 in both directions, fourteen pair interactions, affinity at least +5, four positive memories, at least two-thirds positive consistency, no rivalry, and no active partner for either agent. Mutual interest and friendship alone do not guarantee dating.
- Active exclusivity is checked on construction/restart, before repository writes, after transitions, and before snapshots. Invalid overlap is rejected rather than repaired by choosing a partner.
- Dating stability is a separate bounded 0–100 value. Its target combines weaker attraction (30%), mean attraction (15%), affinity (20%), eight recent conversation memories (25%), interaction frequency/recency (7%), and pre-outcome mood context (3%). Each completed conversation moves stability only 22% toward the target and by at most six points.
- Breakup requires at least 21 days together, stability at or below 32, three accumulated low-quality interactions, and a structural reason: rivalry, lost mutual interest, sustained negative history, prolonged disconnection, or combined deterioration. One bad interaction or temporary mood cannot end a healthy relationship.
- `ROMANTIC_RELATIONSHIP_STARTED`/`ENDED` emit exactly once with both attractions, affinity, stability, quality, evidence, duration, reason, and the completed interaction ID. Each transition adds one bounded significant memory per participant and centralized temporary mood stimuli of +6/−8.
- A breakup returns only formal state to `NONE`. It preserves both directional attractions, affinity, friendship/rivalry, goals, resources, housing, employment, and general social eligibility.
- The active partner gets at most +0.075 in existing partner ranking, attenuated by novelty. Positive friendship and dating bonuses do not stack above this preference. Distance, pair/general cooldowns, third-party opportunity, survival, work, bilateral reservation, and action commitment remain authoritative. There is no `DATE` action.
- Snapshot schema is v0.9. The additive `romantic_relationships` SQLite table stores symmetric state, stability, lifecycle timing/counts, evidence, and completed-interaction idempotency keys. Old worlds start with zero formal rows and retain all 4C1 attraction.

## Controlled validation

Thirteen focused tests cover the requested counterfactuals:

- persistent mutual attraction plus positive history forms dating;
- recent mutual interest does not form immediately;
- strong unilateral interest does not form;
- rivalry blocks formation despite high bilateral attraction;
- an occupied agent cannot start a second relationship;
- both the service and repository reject overlapping active partners;
- one negative interaction does not end a healthy relationship;
- a long artificial trajectory forms on positive history, survives initially, deteriorates across repeated adverse interactions after the 21-day minimum, ends for a structural reason, and returns both agents to the ordinary social pool;
- lifecycle memories and mood stimuli are typed, bounded, and symmetric;
- restart after formation and after breakup preserves one record/event and ignores the already evaluated interaction;
- 600 deterministic partner opportunities rank dating above friend above neutral, while every option remains reachable and dating stays below 70%.

No numeric calibration was made after seeing the simulation results.

## Deterministic simulations — 30 days

All four 30-day runs produced zero formal relationships, which is expected because formation requires long reciprocal history. Seeds 17, 404, and 9001 retained zero interested directions; seed 2026 reproduced its single unilateral `agent-08 → agent-04` interest. Counts were:

| Seed | Conversations | Shifts | Purchases | Max hunger | Min energy | Min money | Dating start/end |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 212 | 251 | 81 | 88.90 | 41.37 | 2,700 | 0 / 0 |
| 404 | 207 | 246 | 82 | 100.00 | 40.62 | 1,000 | 0 / 0 |
| 9001 | 219 | 253 | 81 | 89.77 | 41.12 | 1,100 | 0 / 0 |
| 2026 | 219 | 252 | 84 | 88.72 | 41.50 | 1,400 | 0 / 0 |

The seed-404 critical-hunger interval occurred with no romantic interest or formal relationship, so it is inherited economic/behavioral variance rather than a 4C2 effect. Every run had zero duplicate salary, expense, home, goal, romantic-interest, or formal-relationship transition; zero invalid observations; and zero committed/social interruption or stuck action.

## Deterministic simulations — 100 days

| Seed | Mutual pairs | Unilateral directions | Start/end | Active at end | Conversations | Shifts | Purchases | Max hunger | Min energy | Min money |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 3 | 2 | 0 / 0 | 0 | 643 | 841 | 271 | 89.77 | 40.25 | 1,300 |
| 404 | 6 | 2 | 0 / 0 | 0 | 602 | 822 | 266 | 100.00 | 40.62 | 250 |
| 9001 | 3 | 0 | 1 / 0 | 1 | 634 | 829 | 269 | 100.00 | 41.00 | 0 |
| 2026 | 5 | 5 | 1 / 0 | 1 | 652 | 838 | 274 | 89.60 | 40.87 | 100 |

- Seed 2026 formed `agent-01 ↔ agent-06` on day 98 after 84,960 minutes (59 days) of mutual interest and 40 pair conversations. Attraction was 54.66/58.10, affinity 25.97, and initial/final stability 67.22. Four other mutual pairs did not yet satisfy every formation criterion. The relationship was only 2,240 minutes old at the final instant; one partner still completed two third-party conversations.
- Seed 9001 formed `agent-01 ↔ agent-05` on day 77 after 43,045 minutes (29.89 days) of mutual interest. Initial stability was 67.75 and reached 71.37 after 22.51 days. Each participant completed eight conversations with the partner while also completing 11 and 16 conversations with third parties.
- Seeds 17 and 404 formed no relationship despite three and six mutual pairs. Across all seeds, fifteen mutual pairs remained unformalized and eight of ten agents in each dating seed had never dated. There was no quota or forced pairing.
- Final friendship/rivalry counts were 0/3 (seed 17), 3/3 (404), 1/4 (9001), and 2/2 (2026). Dating remained independent: the two formed pairs happened also to be friends because both consumed sustained positive history, but friendship is not a formal prerequisite.
- Sociability/conversation correlation remained 0.8043, 0.8796, 0.8836, and 0.9291. All agents retained all nine possible partners at 100 days. Busiest-pair shares remained 6.38%, 4.98%, 5.84%, and 6.13%.
- Goal completion/abandonment counts were 70/11, 64/14, 64/14, and 75/9. Home moves were 6 upgrades + 1 downgrade, 6 + 2, 6 + 3, and 4 + 1. Zero duplicate transitions, overlapping partners, invalid state/resource/social/goal observations, deadlocks, or committed/social interruptions occurred.
- Seed 404 reached hunger 100 without dating. Seed 9001 inherited one agent reaching money zero and hunger 100; the exact 4C1 comparison reproduced the same 829 shifts, 269 purchases, need extremes, money range, expenses, goals, home moves, and bonds. These are not effects of formal dating.

## Exact 4C1 comparison

The seed-9001 100-day run was repeated from an isolated archive of commit `55759e18`. 4C2 matched the baseline exactly for 634 conversations, pair-count range 4–37, all nine partners per agent, 829 shifts, 269 purchases, needs, money, recurring misses, economy dispersion, nine home moves, goals, one friendship, and four rivalries. Only the dating pair's internal trajectory changed slightly after formation: final affinity was 36.55 instead of 36.75 and directional attractions changed by +0.08/−0.50 through the intended bounded mood/partner-selection feedback. No cross-system rule or action availability changed.

Seed 2026 likewise matched the documented 4C1 baseline exactly through 100 days for 652 conversations, 838 shifts, 274 purchases, needs, economy, goals, home moves, and formal bonds; its relationship formed only near the final instant.

## Final validation and limitations

- Backend: 168 tests pass. Ruff passes for source, tests, and the long-run script. mypy strict passes for 23 source files.
- Frontend: 6 tests pass; ESLint, TypeScript strict, and Vite production build pass. Only the existing Starlette/httpx deprecation and large Phaser bundle warnings remain non-blocking.
- A copied 4C1 SQLite world migrated with ten agents and 22 directional-interest rows unchanged, created zero fabricated formal rows, and returned `integrity_check=ok` with zero foreign-key violations. A controlled persisted active relationship survived live ticking without duplicate pair rows.
- HTTP returned snapshot v0.9 with `romantic_relationships`; live `/ws` delivered v0.9, reconnected after backend restart, and kept the UI clock moving.
- The real browser displayed both the empty formal state and `Namorando Bruno`, stability, start day, and recent quality separately from directional attraction. The console had zero errors or warnings and no layout defect was observed.
- No natural breakup occurred in eight 30/100-day runs. The controlled multi-week adverse trajectory proves breakup, restart, and re-entry behavior, but natural breakup frequency needs longer observational evidence; thresholds were not weakened to manufacture one.
- Stability updates only when the pair completes a conversation. Prolonged disconnection is therefore evaluated on renewed contact rather than by a background per-tick breakup sweep.
- The system has no dating phase/action, romantic goal, orientation model, cohabitation, marriage, sex, children, jealousy, infidelity, multiple partners, dating market, gifts, obligations, or dialogue. It is a deliberately small formal layer over ordinary `SOCIALIZE`.

Resume from the dedicated Visual Pass V2 commit recorded by `git log -1`. Confirm a clean Git tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file before any later milestone. Preserve both presentation modes and the frontend-only authority boundary. Do not begin Director/Event Scoring or any later feature without an explicitly scoped milestone.
