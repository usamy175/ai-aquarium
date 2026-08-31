# Checkpoint — Milestone 4C1 directional romantic interest

Date: 2026-08-31

Implementation base: `50dce7242d609adf282daf7a34da711e78708e8b` (`feat: add emergent residential mobility`).

Scope status: Milestone 4C1 is complete. It adds gradual, persistent, directional attraction and the lifecycle states `NONE`/`INTERESTED` over the unchanged 4B world. It does not add dating, a formal romantic relationship, exclusivity, jealousy, courtship actions, romantic goals, orientation modeling, class, advanced economy, or any later milestone.

## Architecture and behavioral contract

- `romance.py` is the domain owner. `RomanticInterest(A → B)` and `RomanticInterest(B → A)` are separate 0–100 records; symmetric affinity and `FRIEND`/`RIVAL` remain owned by `social.py`.
- Attraction begins at zero and updates only after an idempotently completed conversation. The target combines affinity (46%), source-specific deterministic romantic compatibility (24%), the source's six recent bounded memories (20%), a small friendship bonus or strong rivalry penalty, and at most ±3 percentage points from the shared pre-outcome mood component.
- Relationship maturity requires both repetition and simulated time. Learning moves at 14% toward the contextual target, with a deterministic interaction-specific interpretation signal and a four-point per-conversation cap. Equal seed, IDs, history, memory, and interaction replay equally; there is no probabilistic trigger.
- Formation requires attraction at least 27, eight interactions, fourteen days of relationship age, three positive recent memories, and at least 60% positive consistency. Rivalry blocks formation. Release requires seven days in state, attraction at or below 18, and sustained negative evidence or rivalry.
- Mutual interest is derived only when both directional states are active. Numeric changes are silent. Directional formation/end and mutual formation/end emit typed events keyed to the completed interaction; mutual formation alone applies the small centralized +2 mood stimulus.
- An interested target receives at most +0.04 in partner ranking, less than the +0.06 friend bonus and attenuated by low novelty. Attraction cannot create social availability or bypass needs, schedules, distance, pair/general cooldowns, bilateral reservation, or committed actions. It never changes conversation outcomes, affinity, bonds, goals, money, housing, salary, or needs.

## Persistence, transport, and interface

- Snapshot schema is v0.8. `romantic_interests` is an additive normalized SQLite table with the directional composite primary key, attraction/state, history timing/counts, last evaluated interaction, state/mutual transition idempotency keys, explainability fields, and schema version.
- A copied 4B database migrated with its 10 agents, 47,320 events, and 44 existing social relationships unchanged; it began with zero romantic rows rather than fabricated historical attraction. The migrated copy returned `integrity_check=ok` and zero foreign-key violations.
- Fresh-world saves persist romance atomically with agents, relationships, memories, interactions, events, goals, mood, and economy. The restart test preserves mutual records and ignores a repeated completed interaction without duplicating an event.
- HTTP and WebSocket expose the same immutable v0.8 representation. The Portuguese selected-agent panel keeps symmetric social affinity separate from a directional attraction/debug section and shows `source → target`, attraction, state, compatibility, and confirmed mutuality. There are no permanent hearts or visual redesign.

## Controlled validation

- Identical completed histories with the same seed replay to identical directional snapshots.
- Equal positive histories with high versus low directional compatibility produce materially different growth.
- High affinity without sufficient accumulated history does not form interest; friendship alone does not guarantee interest; rivalry reduces attraction to less than 70% of the equivalent neutral history.
- One direction can form while its reverse remains `NONE`; two directions form one mutual transition exactly once; duplicate completion is ignored.
- Sustained negative history plus rivalry can release an old interest through the lower hysteresis threshold.
- Critical hunger keeps `SOCIALIZE` unavailable even with an interested target.
- Across 400 controlled partner opportunities, the interested target is preferred but receives under 70%; all five candidates continue to be selected.

## Deterministic multi-seed simulations — 30 days

These approved runs were retained from the interrupted execution and were not repeated.

| Seed | Interested directions | Mutual | Avg / max attraction | Conversations | Shifts / purchases | Hunger max / energy min | Min money / misses |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 17 | 0 | 0 | 8.10 / 25.48 | 212 | 251 / 81 | 88.90 / 41.37 | 2,700 / 1 |
| 404 | 0 | 0 | 7.97 / 23.99 | 207 | 246 / 82 | 100.00 / 40.62 | 1,000 / 3 |
| 9001 | 0 | 0 | 7.99 / 24.72 | 219 | 253 / 81 | 89.77 / 41.12 | 1,100 / 2 |
| 2026 | 1 | 0 | 8.76 / 28.97 | 219 | 252 / 84 | 88.72 / 41.50 | 1,400 / 4 |

Seeds 17, 404, and 9001 formed no interest. Seed 2026 formed only `agent-08 → agent-04` at minute 34,150 (day 24), with attraction 27.49 and compatibility 0.6167. There was no quota, mutual state, release, duplicate, deadlock, or abnormal pair concentration. Every agent still had 8–9 distinct partners. Seed 404 reproduced its pre-existing bounded hunger-100 episode and recovered without inconsistency; it was not caused by romance.

## Deterministic seed 2026 — 100 days

- All 90 possible directional records accumulated real history. Fifteen directions (16.7%) ended `INTERESTED`: five mutual pairs and five additional unilateral directions. No interest dissolved and no transition duplicated.
- Mutual pairs: `01 ↔ 06`, `02 ↔ 03`, `03 ↔ 04`, `04 ↔ 06`, and `04 ↔ 08`. Remaining unilateral directions: `01 → 04`, `05 → 02`, `07 → 03`, `09 → 03`, and `10 → 06`.
- Mean attraction was 23.13 and maximum 58.10 (`06 → 01`). Incoming interest was concentrated but not exclusive: agents 03 and 04 received four directions each, 06 received three, 02 received two, and 01/08 received one each. All ten agents had at least one outgoing interest by day 100; this emerged without a quota.
- The day-24 `08 → 04` interest remained unilateral for about nineteen days. `04 → 08` formed at minute 61,515 (day 43), producing one mutual event. `09 → 03` formed on day 31 and remained unilateral. `01 → 06` formed on day 39, the reverse direction on day 40, and their attractions reached 54.66/58.10 by day 100. `03 ↔ 04` formed together on day 55 and reached 54.55/53.85.
- There were 652 conversations. Every one of the 45 pairs interacted, every agent had all nine possible partners, the busiest pair represented 6.13%, and the five busiest pairs 26.07%. Pair counts ranged from 2 to 40. This rejects partner monopolization despite the bounded preference.
- Formal bonds ended as 41 neutral, two friends, and two rivals, with two formations of each and no bond release. Romance neither mutates nor guarantees those states: some mutual interests coincide with friendship because both consume positive history, while rival pairs did not form interest.
- The world completed 838 shifts and 274 purchases. Hunger peaked at 89.60, energy bottomed at 40.87, and there were zero critical observations. Minimum observed money was 100 cents, no agent reached zero, final balances ranged from 1,300 to 53,100 cents, reserve reached a minimum 1.00 day, and 31 recurring expenses were missed. There were four housing upgrades and one downgrade.
- Goals completed 75 times and abandoned 9 times. There were zero duplicate salary, recurring, home, goal, or romantic transitions; zero invalid resource/social/goal observations; zero committed/social interruption; and zero deadlock or stuck interaction.

Compared with the 4B seed-2026 baseline, conversations changed −5, shifts −7, purchases +1, maximum hunger +0.88, minimum energy −0.01, and observed minimum money −250 cents. Final bonds changed from three friends/one rival to two friends/two rivals, and home moves from four to five. These are bounded deterministic trajectory cascades after partner ranking changes, not direct romantic effects on work, needs, economy, housing, goals, affinity, or bond rules. All remain within the 4B sustainability envelope.

## Calibration decision

No post-simulation numeric calibration was justified. One hundred days naturally produced more interests than thirty days because the formation contract explicitly requires long history; the outcome stayed sparse at 15 of 90 directions. Although agents 03 and 04 attracted more incoming directions, the complete 45-pair network, nine partners per agent, 6.13% busiest-pair share, and absence of interruption show no behavioral isolation. Changing thresholds to make the distribution look more even would be artificial.

## Final validation and limitations

- Backend: 155 tests pass. Ruff passes for source, tests, and scripts. mypy strict passes for 22 source files.
- Frontend: 6 tests pass; ESLint, TypeScript strict, and Vite production build pass. Only the existing Starlette/httpx deprecation and large Phaser bundle warnings remain non-blocking.
- A fresh isolated live SQLite world returned `/api/health=ok`, HTTP snapshot v0.8 with ten agents, accepted live `/ws` connections, and persisted directional rows without duplicate keys. `integrity_check=ok` and foreign-key violations were zero.
- The real browser stayed `Ao vivo`; its filled panel displayed `Caio → Hugo`, numeric attraction, compatibility, state, and lack of confirmed reciprocity separately from symmetric affinity. Layout defects and browser console warnings/errors were zero.
- No dissolution occurred naturally in the four 30-day or seed-2026 100-day runs. Controlled history proves the release path and idempotency, but long-horizon frequency under adverse evolving histories remains future calibration evidence rather than a reason to force an ending.
- The current preference model uses source-specific trait ideals only. It deliberately does not encode orientation, gender preference, physical attraction, dating availability, exclusivity, jealousy, courtship, or formal partnership.
- Attraction is updated only by conversations and sees only the bounded memory window plus aggregate relationship state. It is not a full autobiographical or narrative model.

Resume from the dedicated Milestone 4C1 commit recorded by `git log -1`. Confirm a clean Git tree and read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file before any later milestone. Do not advance directly into dating or a formal romantic relationship without an explicitly scoped milestone.
