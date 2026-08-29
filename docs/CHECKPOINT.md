# Checkpoint — Milestone 3D persistent dynamic mood

Date: 2026-08-28

Implementation base: `06fcde1816a7e1cf1ade5ecfa9f41ec1d2a4ed19` (`feat: add emergent friendship and rivalry`).

Preserved social calibration: `94c18befafea2dc6bcbe5790ae58cdf12586d09e`, tagged `milestone-3b-calibrated`; social foundation tag `milestone-3b-social-foundation` remains unchanged.

Scope status: Milestone 3D implementation, migration, controlled tests, deterministic 30/100-day runs, and frontend integration are complete. This checkpoint intentionally contains no later social or economy feature.

## Implemented model

- Each agent owns one persistent `mood` valence in −100..+100, neutral baseline `0`, last simulated-minute update, and schema version. Existing SQLite worlds receive additive neutral defaults without resetting any prior state.
- `mood.py` centralizes bounds, the 720 simulated-minute half-life, explicit causes, thresholds, and magnitudes. Recovery is exponential and chunk-independent; it never reads wall-clock time or frame rate.
- Meaningful stimuli are positive/negative conversations with affinity delta magnitude at least `1.5` (`±3`), friendship formation/end (`+10/−7`), rivalry formation/end (`−10/+6`), hunger crossing 75 (`−6`), energy crossing 25 (`−5`), and money crossing the configured low threshold (`−4`). Salary and routine ticks do not alter mood.
- Passive recovery travels only in snapshots. `MOOD_CHANGED` is emitted only for an explicit bounded applied change of at least `0.5`, with cause, source event, affected agent, previous/current mood, requested/applied delta, simulated timestamp, and optional related agent.
- `MoodInfluence` runs after base Utility AI and personality. It can affect only `SOCIALIZE` (maximum `±0.05`), `WANDER` (maximum `±0.02`), and negative-mood `REST` (maximum `+0.03`). Hunger/energy survival pressure suppresses it to zero at the same critical boundaries used by personality. Availability and committed actions are unchanged.
- Conversation outcome receives the mean pair valence as a separately observable component capped at `±0.35`. The outcome is calculated before the resulting conversation mood stimulus, so an event cannot feed back into itself.
- Decision snapshots expose `base`, personality adjustment, mood adjustment, and final score separately. Snapshot schema is version `0.4`; `last_decision` remains transient.

## UI and Visual Pass V1 integration

- The selected resident shows the live numeric mood, readable band, centered −100..+100 meter, and recovery tendency in Portuguese.
- Utility AI cards show mood independently from personality. The event feed has a dedicated mood category and readable cause-based copy rather than raw arithmetic.
- Phaser creates no permanent icon or map clutter. A short up/down marker appears only if an explicit mood event leaves the affected agent in a strong `|mood| >= 60` state; this did not occur in the seed-2026 100-day calibration.
- React and Phaser remain presentation-only and never recalculate mood, decay, stimuli, decisions, or social outcomes.

## Controlled and persistence validation

- Bounds clamp at −100/+100 and report the actual applied delta.
- One 720-minute step and four 180-minute steps produce the same half-life recovery. Four half-lives take −75 to −4.6875, inside the neutral deadband.
- In a controlled close social choice, mood −75 changes the winner from `SOCIALIZE` to `WANDER`; after temporal recovery, the same state returns to `SOCIALIZE`. Critical hunger still selects `EAT` with zero mood adjustment.
- Conversation mood tone is symmetric, deterministic, capped, and small relative to the existing ±4 affinity outcome limit.
- Value, baseline, update timestamp, and version round-trip through SQLite and survive restart. Passive decay emits no event; a hunger threshold crossing emits a structured `MOOD_CHANGED` exactly once for its explicit stimulus.
- Legacy agent tables migrate with neutral mood columns. Existing affinities, memories, formal bonds, work, resources, active actions/interactions, and historical events are preserved.

## Deterministic simulations (seed 2026)

The 100-day run was executed twice after implementation; both runs produced identical metrics.

### 30 days

- Mood: mean `−0.82`, observed range `−14.70..+5.10`, final range `−2.49..+1.57`. Using a neutral observation band of `−5..+5`, time was `0.00%` positive (4 samples), `96.13%` neutral, and `3.87%` negative. No agent reached `|80|`.
- `176` meaningful mood events: 80 negative conversations, 54 positive conversations, 38 hunger crossings, and four per-agent rivalry-formation reactions.
- Real recovery examples include Ana at `−6.53 → −1.63 → −0.41` across days 23–25 and Diana at `−6.49 → +0.27 → +0.07` across days 26–28 after later stimuli.
- Social: `219` conversations, all 45 pairs, range 1–14 per pair, correlation sociability/conversations `0.8638`; final bonds 43 neutral, 0 friend, 2 rival.
- Affinity: 21 positive, 0 exactly neutral, 24 negative; range `−13.31..+6.98`, mean `−0.42`. The mean mood outcome component was `−0.0025`.
- Sustainability: 257 completed/paid shifts, 82 purchases, hunger maximum `86.45`, energy minimum `41.50`, money minimum `R$ 34.00`, and zero critical needs, zero balances, duplicates, deadlocks, interruptions, stuck actions, or inconsistencies.

### 100 days

- Mood: mean `−0.58`, observed range `−15.12..+13.00`, final range `−0.64..+2.56`. Time was `0.26%` positive, `96.93%` neutral, and `2.81%` negative under the `±5` neutral band. Maximum continuous extreme duration was zero.
- `443` meaningful mood events: 176 negative conversations, 142 positive conversations, 109 hunger crossings, six per-agent friendship-formation reactions, and ten per-agent rivalry-formation reactions.
- Largest negative change was João at `−5.12 → −15.12` when the Felipe–João rivalry formed. Largest positive observed value was Diana at `+3.00 → +13.00` when the Bruno–Diana friendship formed. Daily samples then decayed `+7.30 → +1.82 → +0.46 → +0.11`; João's earlier negative sequence decayed `−7.00 → −1.75 → −0.44 → −0.11`.
- Mood produced nonzero `SOCIALIZE` adjustments in 904 candidate evaluations (869 negative, 35 positive). It changed only 3 of 132,933 winning decisions (`REST`, `SLEEP`, and `WANDER`, one each), never bypassed availability, and promoted no runaway social loop.
- Social: `616` conversations, all 45 pairs, range 3–42 per pair, and sociability/conversation correlation `0.9361`. Final bonds: 37 neutral, 3 friend, 5 rival; no transition ended in this window.
- Affinity: 19 positive, 0 exactly neutral, 26 negative; range `−25.75..+24.92`, mean `−0.57`. The mean mood component was only `−0.0018`, versus total observed outcome mean `−0.0419`; no affinity approached the ±100 clamp.
- Sustainability: 846 completed/paid shifts, 271 purchases, hunger maximum `86.45`, energy minimum `40.87`, money minimum `R$ 27.00`, and zero critical needs, zero balances, duplicate salaries, invalid state/decisions, deadlocks, committed/social interruptions, or stuck interactions.

## Comparison with Milestone 3C baseline

The 3C seed-2026 baseline had 619 conversations, 39 neutral/3 friend/3 rival bonds, 18 positive/27 negative affinities with range `−27.02..+20.53` and mean `−0.63`, 844 shifts, and 270 purchases. Milestone 3D produced three fewer conversations, the same three friendships, two additional rivalries, one more positive pair, two more shifts, and one more purchase. Need and money extrema were unchanged.

These differences are a deterministic consequence of the new bounded conversation component plus three close Utility AI winner changes cascading into encounter order and routine timing. They are not caused by any change to 3C formation thresholds, evidence windows, hysteresis, partner cooldowns, personality, employment, need rates, prices, or salaries. The mean mood affinity component is three orders of magnitude smaller than the allowed outcome range, and no strong mood persisted, so the two extra rivalries are not evidence of destructive reinforcement.

## Validation status

- Backend suite, Ruff, and mypy strict pass. Frontend presentation tests, ESLint, TypeScript strict, and Vite build pass; the known Phaser chunk-size warning remains non-blocking.
- Live HTTP and WebSocket validation exposed the same version `0.4` snapshot with ten agents, seven Utility AI candidates, persistent mood fields, and separate mood explanation fields. The isolated SQLite database passed `PRAGMA integrity_check` and `foreign_key_check`, retained non-neutral moods across a real backend restart, and contained valid structured `MOOD_CHANGED` metadata.
- The real Vite/React/Phaser application reconnected automatically after that restart, returned to `Ao vivo`, rendered the centered mood meter and Utility AI mood breakdown, and produced no browser console errors or warnings. Desktop visual inspection found no clipping or hierarchy regression; the stale visible 3C-only label was corrected to identify both 3C bonds and 3D mood.
- The known Starlette TestClient/httpx deprecation warning remains non-blocking.

## Intentional boundaries and resume point

- No romance, attraction, jealousy, directional affection, gossip, groups, reputation, fights, dialogue text, LLM, money transfer, new action, new need dimension, or advanced economy was added.
- The model is intentionally conservative: most simulated time remains near neutral, strong map indicators are rare, and natural bond dissolution was still not observed in 100 days. Controlled tests cover recovery and bond dissolution independently; longer/multi-seed calibration should precede changing magnitudes.
- Future emotional features must consume persistent mood snapshots and structured events through domain boundaries. Do not add emotional rules to FastAPI, React, Phaser, relationship state, or action effects.

Resume from the dedicated Milestone 3D commit recorded by `git log -1`. Confirm a clean Git tree, read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file, then scope any later milestone separately.
