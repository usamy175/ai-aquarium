# Checkpoint — Milestone 3C friendship and rivalry

Date: 2026-08-28

Implementation base: `7ce36ed42a72a812b673d13f61e97b6e4820147d` (`feat: expand world with workplaces and professions`).

Calibrated social base: `94c18befafea2dc6bcbe5790ae58cdf12586d09e`, preserved by tag `milestone-3b-calibrated`.

Social-foundation baseline: `3ac7a7e222c091f9aad46b2b6631971226423a34`, preserved by tag `milestone-3b-social-foundation`.

Scope status: Milestone 3C implementation, controlled/counterfactual tests, deterministic long runs, live transport/SQLite validation, and Visual Pass V1 integration are complete.

## Implemented model

- `SocialRelationship.state` is one symmetric `NEUTRAL`, `FRIEND`, or `RIVAL` value for the sorted pair. Continuous affinity remains independent and clamped to −100..100.
- Formation is evaluated only after a completed, idempotently applied conversation. It requires affinity magnitude 10, at least six accumulated interactions, at least seven simulated days since the first interaction, and consistent evidence in at most six recent pair memories.
- Friendship evidence requires at least three positive memories, at least two-thirds positive observations, and recent net affinity delta at least +1.5. Rivalry uses the symmetric negative criteria.
- A friend dissolves only after at least two simulated days in that state, affinity at most +4, at least two negative recent observations, at least half negative consistency, and net delta at most −0.75. Rivalry dissolves symmetrically after affinity recovers to at least −4 with positive evidence.
- Direct `FRIEND ↔ RIVAL` transitions are prohibited. A pair first returns to `NEUTRAL`; the opposite state can form only on a later completed conversation.
- Formation/dissolution parameters are centralized in `SocialParameters`. Recent evidence uses existing bounded structured memories and does not create textual or unbounded history.

## Behavioral influence and runaway prevention

- Friendship adds at most `+0.06` to partner ranking, with diminishing strength as pair novelty falls.
- Rivalry subtracts at most `−0.04`; the penalty weakens as time since the prior interaction grows, so a rival remains an eligible recovery path.
- Distance, continuous affinity, novelty, recency, general/pair cooldowns, availability, and deterministic tie-breaking remain active.
- Bond state does not modify conversation outcomes, force `SOCIALIZE`, bypass work or survival availability, interrupt committed actions, or make agents follow one another.
- A deterministic 200-opportunity counterfactual with one friend, one rival, and two neutral partners selected every candidate at least once; the friend did not exceed half of selections and the rival was not permanently excluded.

## Persistence and events

- SQLite additively persists `state`, `first_interaction_at`, `state_changed_at`, `last_state_change_interaction_id`, and `relationship_version`.
- Existing relationship rows migrate as version 1 and are deterministically evaluated once from existing affinity, counts, timestamps, and bounded memories. The inference is deliberately conservative and emits no retroactive event.
- Real transitions emit only one of `FRIENDSHIP_FORMED`, `FRIENDSHIP_ENDED`, `RIVALRY_FORMED`, or `RIVALRY_ENDED`. Metadata includes both agents, previous/current state, affinity, interaction count, bounded evidence summary, relationship age, prior-state duration, and simulation timestamp through `WorldEvent.world_time`.
- Restart immediately before and after formation is covered: state and memories survive, completion remains one-shot, and the formation event is not duplicated.

## Deterministic simulations (seed 2026)

### 30 days

- 219 conversations, all 45 pairs, 55 same-workplace and 164 cross-workplace; pair range 1–14 and top-five concentration `22.37%`.
- Conversation context: 216 while neutral and 3 while rival.
- Two rivalries formed; no friendship or dissolution occurred. Final state: 43 neutral, 0 friend, 2 rival. Six agents had no formal bond; maximum was one rival and zero friends per agent.
- Rivalries formed after 31,680 and 36,000 simulated minutes (22 and 25 days). The longest had remained active 10,880 minutes (7.56 days) at the final tick.
- Continuous affinity remained identical to the Mundo V2 30-day baseline: 21 positive and 24 negative pairs, range −12.93..+6.98, mean −0.41.
- 257 completed/paid shifts, 82 purchases, hunger maximum 86.45, energy minimum 41.50, and money minimum R$ 34.00.
- Zero critical needs, zero balances, duplicate salaries, invalid decisions/resources, deadlocks, committed/social interruptions, stuck actions, or inconsistent reservations.

### 100 days

- 619 conversations and all 45 pairs, with 172 same-workplace and 447 cross-workplace conversations; pair range 2–39, top-five concentration `25.04%`, and sociability/conversation correlation `0.9323`.
- Conversation context: 554 while neutral, 24 while friends, and 41 while rivals. Formal bonds remained perceptible without segmenting the network.
- Three friendships and three rivalries formed; none dissolved in this deterministic window. Final state: 39 neutral, 3 friend, 3 rival. Four agents had no formal bond.
- Maximum per agent was two friends (Diana/agent-04 and Felipe/agent-06) and two rivals (João/agent-10). Friendship formation ages were 83,305, 91,485, and 127,550 minutes (mean 69.99 days); rivalry ages were 31,680, 36,000, and 73,225 minutes (mean 32.62 days).
- The longest active friendship was Ana–Felipe (`agent-01:agent-06`), coworkers at Mercado Coral, at 59,840 minutes (41.56 days). The longest rivalry was Ana–João (`agent-01:agent-10`), also market coworkers, at 111,680 minutes (77.56 days). Other friends were Bruno–Diana and Diana–Felipe, both crossing workplaces; the other rivals were Diana–Hugo at Café Aurora and Felipe–João at Mercado Coral.
- Continuous affinity ended with 18 positive and 27 negative pairs, range −27.02..+20.53, and mean −0.63. No value approached the ±100 clamp.
- 844 completed/paid shifts and 270 purchases; hunger maximum 86.45, energy minimum 40.87, and money minimum R$ 27.00.
- Zero critical needs, zero balances, duplicate salaries, invalid decisions/resources, deadlocks, committed/social interruptions, stuck actions, or inconsistent reservations.

Compared with Mundo V2 at 100 days, formal bonds produced one additional conversation (619 versus 618), four additional same-workplace conversations, three fewer cross-workplace conversations, and two fewer completed shifts (844 versus 846). Purchases and all need/money extrema were unchanged. Pair coverage remained complete while top-five concentration stayed low. These differences arise from bounded partner-ranking feedback changing encounter/order decisions; no affinity outcome, personality, need, employment, or economy parameter was recalibrated.

No bond dissolved naturally within 100 days. This is an observed limitation, not hidden permanence: controlled tests prove both dissolution directions and the mandatory neutral intermediary. Longer or multi-seed study is needed before changing thresholds; this slice does not tune numbers merely to manufacture churn.

## Validation

- Backend suite, Ruff, and mypy strict pass. Controlled coverage includes high affinity with insufficient history, positive/negative formation, both dissolution directions, no direct flips, bounded selection influence, repeated partner variety, legacy migration, persistence round-trip, and restart idempotency.
- Frontend presentation tests, ESLint, TypeScript strict, and Vite production build pass. The known non-blocking Phaser chunk-size warning remains.
- Live HTTP returns a version `0.3` snapshot; WebSocket publishes/reconnects with the same relationship fields and live clock.
- Live SQLite reports `integrity_check=ok`, zero foreign-key violations, and durable versioned relationship state.
- Browser validation confirms live backend/frontend synchronization, readable neutral/friend/rival badges with numeric affinity, interaction count and last interaction, categorized transition copy, restrained non-romantic symbols, stable layout, and no console errors.
- The known Starlette TestClient/httpx deprecation warning remains non-blocking.

## Intentional boundaries and resume point

- No romance, attraction, directional affection, mood, gossip, groups, reputation, gifts, financial transfers, confrontation, dialogue, LLM, advanced economy, or new personality trait was added.
- `FRIEND` and `RIVAL` are persistent history interpretations, not new actions, emotions, obligations, or replacements for affinity.
- The current criteria are validated only for seed 2026 at 30/100 days plus controlled counterfactuals. Future calibration should compare multiple seeds and longer runs before changing thresholds.
- Future systems must consume versioned relationship snapshots and structured transition events through domain/service boundaries. Do not place downstream social behavior in FastAPI, React, Phaser, or the affinity formula.

Resume from the dedicated Milestone 3C commit recorded by `git log -1`. Confirm a clean Git tree and preserved calibration tags, then read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and this file before any separately scoped social milestone.
