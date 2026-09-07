# Architecture

## Decision summary

AI Aquarium uses a server-authoritative, modular monolith for the MVP. One FastAPI process owns a `SimulationEngine`, advances the world on a fixed real-time tick, saves snapshots to SQLite, and broadcasts immutable views over WebSocket. A Vite/React/Phaser client renders those views.

This is intentionally simpler than distributed services while keeping boundaries that can be extracted later.

```text
Browser (React + Phaser)
        │ HTTP / WebSocket
        ▼
FastAPI transport ──► SimulationEngine ──► World clock
                           │   │
                           │   ├──────────► GoalSystem → persistent medium-term intent
                           │   ├──────────► EconomySystem → accounting + residential mobility
                           │   ├──────────► Utility AI → personality → mood → goal influence → action lifecycle
                           │   ├──────────► SocialSystem → affinity + memories + formal bonds + mood tone
                           │   ├──────────► RomanticSystem → directional attraction + interest transitions
                           │   ├──────────► RomanticRelationshipSystem → dating stability + lifecycle
                           │   └──────────► Structured events
                           │                    │
                           │                    ▼
                           │              Event Scoring → Story Threads
                           │                    │
                           │                    ▼
                           │              Frontend Director
                           │                    │
                           │                    ▼
                           │              Visual Communication
                           │              (Phaser canvas only)
                           │                    │
                           │                    ▼
                           │              Rolling Capture
                           │                    │
                           │                    ▼
                           │              raw WebM + JSON
                           │                    │
                           │                    ▼
                           │              Offline Short Factory
                           │                    │
                           │                    ▼
                           │              vertical MP4 + JSON
                           ▼
                    SQLAlchemy repository
                           ▼
                         SQLite
```

## Source of truth

The backend exclusively owns world time, positions, targets, and events. Phaser keeps interpolated display coordinates, but every incoming snapshot can correct them. Closing all browser tabs does not pause the backend process. Restarting the process restores the last saved world snapshot.

## Module boundaries

### Domain

Pydantic models define transport-safe domain snapshots: `AgentState`, `Location`, `WorldTime`, `WorldEvent`, `ScoredEvent`, `StoryThread`, and `WorldSnapshot`. Event types and location types are enums rather than string literals. Mundo V2 adds location categories for presentation and explicit location functions (`RESIDENCE`, `WORKPLACE`, `FOOD_RETAIL`, `SOCIAL`, and `SERVICE`) for behavior; a visual category never grants a simulation capability. Snapshot v0.10 exposes normalized directional `RomanticInterest` views, symmetric `RomanticRelationship` dating views, the independent symmetric `SocialRelationship` records, and bounded observer-only scoring/thread views.

### Simulation

`SimulationEngine` is the application service. It advances the clock, invokes the current movement policy, records events, persists at a configured interval, and publishes snapshots. It has no FastAPI knowledge.

The Milestone 1 policy is intentionally small: each resident walks to deterministic points near town locations and selects another destination after arrival.

### Needs

`needs.py` is a pure domain service that advances agent needs from elapsed simulated minutes. Hunger is a pressure value that rises toward 100; energy is a resource value that falls toward 0. Both are clamped to 0–100 and persisted with the agent.

The service returns threshold crossings instead of publishing events itself. `SimulationEngine` translates those crossings into `HUNGER_HIGH` and `ENERGY_LOW` events. This keeps rate/limit logic independently testable and avoids coupling the needs model to event storage or FastAPI. Regular value changes travel in authoritative snapshots rather than producing a noisy event on every tick.

### Decisions and actions

Milestone 2D implements this flow:

```text
Agent state + world time + resource/work availability + active personal goal
                       → Utility candidates → normalized base scores
                       → bounded personality modifiers → bounded mood adjustment
                       → bounded goal adjustment
                       → final scores
                       → DecisionEvaluation → chosen ActionType
                       → ActionExecutor → AgentResourceService / EmploymentService
                       → SimulationEngine → structured events
```

`UtilityDecisionEngine` evaluates one small candidate object for each action: `WANDER`, `EAT`, `BUY_FOOD`, `REST`, `SLEEP`, `WORK`, and `SOCIALIZE`. Candidates first report explicit availability; impossible actions carry a typed reason and cannot win. The social candidate is available only when `SocialSystem` supplies one eligible nearby partner and records that target in the explanation. Available candidates combine continuous 0–1 considerations with centralized weights and thresholds to produce a normalized base score. `PersonalityInfluence` then applies bounded per-trait modifiers, `MoodInfluence` applies a separately exposed emotional adjustment, and `GoalInfluence` applies the active medium-term priority last. The final score is clamped to 0–1. Stable candidate order resolves exact ties, so equal state, seed, personality, mood, goal, and simulated minute produce equal decisions.

The decision layer is pure: it neither mutates the agent nor executes effects, movement, purchases, or salary. `SimulationEngine` provides the context, stores only the latest `DecisionEvaluation` on the agent snapshot, and passes the chosen action to the existing execution path. The evaluation exposes every candidate, its base score, considerations, personality adjustment, mood adjustment, goal adjustment, survival scales, final score, availability, reason, and chosen action. It is deliberately transient: SQLite does not retain a decision history and no per-tick decision events are emitted.

### Personality

Each `AgentState` owns a frozen `Personality` with integer `sociability`, `ambition`, `responsibility`, `impulsivity`, and `generosity` traits, each constrained to 0–100. `generate_personalities` derives moderately stratified profiles from the configured world seed, stable agent IDs, and SHA-256-derived local random seeds. Generation is independent of input order and does not consume the movement sequence, so adding the model does not make initialization depend on process randomness.

Responsibility and ambition adjust work; responsibility applies a smaller maintenance modifier to eating, buying, rest, and sleep and discourages wandering during the work window. Impulsivity adds a small deterministic signal only to candidates within a narrow margin of the best base score. Milestone 3B activates sociability only for `SOCIALIZE`. Generosity influences pair compatibility and the affinity outcome after a completed conversation; it does not directly raise unrelated Utility AI actions.

Personality is subordinate to survival. A smooth pressure scale reduces all modifiers as hunger approaches 95 or energy approaches 10 and sets them to zero at the critical boundary. Base Utility AI scores and availability never change, committed actions remain non-interruptible, and all final modifiers remain visible at the transport boundary. This lets tests compare the same state under different profiles without hiding the underlying decision.

### Mood

Milestone 3D adds one backend-authoritative continuous emotional valence, `mood`, clamped to −100..+100. Zero is the neutral baseline for fresh and migrated worlds. `mood.py` owns the pure temporal model and all stimulus magnitudes: positive/negative meaningful conversations, friendship/rivalry formation or end, high hunger, low energy, and low money. Salary and routine tick noise do not alter mood. Each agent persists the current value, baseline, last simulated-minute update, and mood schema version.

Recovery is exponential toward baseline with a 720 simulated-minute half-life. Advancing the same elapsed simulated time in one step or many steps produces the same value, independent of wall-clock tick rate and browser frame rate. Passive recovery is visible through snapshots but emits no event. Explicit stimuli emit `MOOD_CHANGED` only when the bounded applied change is at least 0.5; metadata identifies the affected agent, cause, source event, previous/current value, requested/applied delta, timestamp, and optional related agent.

`MoodInfluence` is pure and runs after personality. Positive mood can add at most +0.05 to `SOCIALIZE` and +0.02 to `WANDER`; negative mood applies the symmetric reductions and can add at most +0.03 to `REST`. A neutral deadband avoids numerical residue becoming behavior. The same smooth survival pressure used by personality suppresses mood influence to zero at hunger 95 or energy 10. Mood never changes candidate availability, executes actions, interrupts a commitment, moves an agent, pays salary, or mutates resources.

Completed conversations include a shared pair-valence component capped at ±0.35 in the existing bounded affinity formula. The conversation outcome is calculated before its resulting mood stimulus, preventing same-event feedback. Formal bond state itself still never modifies affinity. In the deterministic 100-day validation the mean mood component was −0.0018, only three of 132,933 decisions changed winner, and no agent reached |80|, providing direct evidence that the layer is observable without runaway reinforcement.

### Personal goals

Milestone 3E adds one persistent medium-term `PersonalGoal` per agent without adding actions or execution rules. `goals.py` owns contextual selection, measurable progress, minimum duration, deadlines, limited abandonment, replacement delay, and same-type cooldown. Selection scores the five-candidate catalog deterministically from the world seed, stable agent ID, selection count, all existing traits where semantically relevant, money, needs, mood, known relationships, bounded recent social memories, and the previous goal. SHA-256-derived jitter separates close candidates without global randomness or fixed population quotas.

The catalog uses only existing outcomes: `BUILD_SAVINGS` tracks current integer-cent balance toward a higher reserve; `SOCIAL_CONNECTION` counts completed conversations; `WORK_STABILITY` counts paid completed shifts; `PERSONAL_WELLBEING` accumulates simulated minutes with hunger at most 75 and energy at least 35; and `EXPLORE_SOCIAL_NETWORK` counts distinct completed-conversation partners. Goals last at least four to six simulated days depending on type, have explicit 18–24 day deadlines, wait two days before replacement, and cannot repeat for 12 days after ending. Completion requires both target and minimum duration. Abandonment is restricted to deadline or post-minimum-duration lack of progress. Terminal transitions are idempotent and emit no per-tick progress events.

`GoalInfluence` is pure and runs after mood. It can add at most +0.06 to `WORK`, +0.055 to `SOCIALIZE`, or +0.04 to existing need-maintenance actions, and can reduce `WANDER` by at most 0.02 while saving. It never changes availability, selects a partner, creates an action, mutates progress, interrupts a commitment, or bypasses work/economic constraints. The same smooth survival scale reduces goal influence to zero at hunger 95 or energy 10. The resulting base/personality/mood/goal/final decomposition remains explicit in snapshot v0.7. Goal completion and abandonment may apply only the centralized small mood stimuli +4 and −2; the Milestone 3D recovery and social formulas are otherwise unchanged.

### Personal economy

Milestone 4A adds deterministic accounting without adding an economic action, company, loan, owned property, class label, or market simulation. `economy.py` owns five residence profiles, each with a weekly integer-cent housing cost and a 0–100 comfort value, plus one configurable weekly basic maintenance/utilities charge. Total recurring cost is 550–850 cents per seven simulated days. Existing food purchases remain variable expenses; completed salaries are cumulative income. The snapshot distinguishes liquid balance, cumulative income, food and recurring expenses, total expenses, reserve days, and net worth. With no owned assets or debt in 4A, net worth is explicitly equal to liquid balance rather than an invented house value.

`PersonalEconomySystem` derives due periods from simulated minutes since `economy_started_at`. `last_recurring_expense_period` is persisted before the next save and makes paid or missed periods exactly-once across restarts and large clock steps. A charge delegates its integer-cent mutation to `AgentResourceService`. It is missed rather than creating debt when funds are insufficient or payment would leave less than one configured food package; metadata distinguishes `INSUFFICIENT_FUNDS` from `SURVIVAL_RESERVE`. Missed charges do not retry or accumulate hidden debt, so they cannot deadlock actions. `FINANCIAL_RESERVE_LOW` is a persistent transition latch: it emits once on crossing at 14 reserve days, silently rearms after recovery, and never spams per tick.

Reserve days are `balance × period_days / recurring_cost`. The existing `WORK` candidate uses this metric as its already-explainable financial consideration, with an 85-day contextual target and unchanged weight; it does not add a second modifier layer. Goal selection reads the same contextual pressure, while `BUILD_SAVINGS` deliberately continues to measure current liquid balance against its existing target. Critical hunger/energy, work eligibility, committed actions, salary idempotency, food availability, social ranking, and all score-influence boundaries remain unchanged.

Housing comfort is not an asset or prestige signal. It applies only `0.96 + 0.08 × comfort/100` to sleep energy recovery, yielding the configured profiles a restrained approximately +0.2% to +2.1% effect relative to neutral. Comfort alone never changes social compatibility, affinity, partner selection, salary, housing assignment, or location capability; Milestone 4B may weigh it only as one explained property of a financially sustainable candidate profile.

Milestone 4B keeps that accounting intact and adds one weekly residential evaluation after 4B activation. The evaluation uses deltas from persisted cumulative income, food expense, recurring expense, and missed-expense counters, plus reserve coverage, current cost/comfort, critical needs, cooldown, and the active personal goal. Its complete typed explanation persists on `AgentState`: recent income/expense/misses, consecutive stable/pressure periods, proposed home, projected recurring cost, projected operating surplus and coverage, reserve before/after, moving cost, cooldown, decision, and reason codes. Routine `STAY` evaluations remain snapshot state and never produce events.

Profiles are ordered only by their existing cost/comfort pair: Casa Cedro, Casa Aurora, Casa Sol, Casa Ipê, and Casa Lago. This is not a social hierarchy. An upgrade considers only the next profile and requires three consecutive stable seven-day periods, at least 90 reserve days before the move, at least 84 projected days after it, projected income coverage of at least 1.05, and an affordable moving cost. An active incomplete `BUILD_SAVINGS` goal adds one stability period and 21 projected reserve days of caution; it does not block a necessary downgrade. A downgrade considers only the next cheaper profile after two consecutive pressure periods caused by a recent miss, reserve at or below 28 days, or an operating deficit while reserve is below 42 days. Critical hunger/energy always defers movement.

The configured 500-cent moving cost is applied by `AgentResourceService`, included as a separate cumulative expense, and cannot consume the protected one-package food reserve. A 42-day cooldown and adjacent-only movement prevent small-value churn. `last_housing_evaluation_period`, accounting baselines, counters, last evaluation/change, and change count make restart behavior idempotent. The five map homes are shared residential profile locations with no capacity, ownership, asset value, class, or prestige. Updating `home_id` changes the real future sleep destination and profile; it does not evict or displace another agent.

No `MOVE_HOME` action was added. The existing timed actions represent physical activities with duration and action effects, whereas relocation here is a periodic contract/profile transition with no meaningful simulated packing or travel workflow. Adding a fake timed action would couple accounting to the action executor and could interrupt survival/work commitments without adding behavior.

`ActionExecutor` owns mutually exclusive action lifecycle, simulated-time duration, progress, need recovery, and start/finish transitions. `WANDER` is movement-backed and indefinite. `BUY_FOOD` takes 10 simulated minutes after reaching the market, `EAT` lasts 20, `REST` 60, and `SLEEP` 420. `WORK` travels to the assigned workplace, can enter `WAITING_TO_START` after an early arrival, and then runs until that day's configured shift end. Late arrivals work only the remaining scheduled duration. No salary is paid for an abandoned or incomplete shift.

`AgentResourceService` is the only component that mutates money and food. Money uses non-negative integer cents, food is an intentionally narrow `food_units` count, and `FoodMarketPolicy` configures a fixed unit price, package size, recovery per unit, and low-resource thresholds. The market supply is unlimited. A purchase atomically subtracts the package price, records cumulative food expense, and adds its units; a completed meal consumes exactly one unit. Salary records cumulative income, and recurring payments record cumulative periodic expense. A persisted one-shot action-effect marker prevents repeated completion effects during a cycle, while repository transactions save resources, accounting, action state, and events together.

`EmploymentService` owns versioned job assignment, work-window calculations, legacy migration, and salary mutation. Mundo V2 deterministically maps the ten stable agent IDs to a fixed staffing catalog: three market clerks at Mercado Coral (08:00–16:00, 1,300 cents), two artisans at Ateliê Central (09:00–17:00, 1,300 cents), two baristas at Café Aurora (08:30–16:30, 1,200 cents), two office assistants at Escritório Azul (10:00–18:00, 1,500 cents), and one mechanic at Oficina Rubi (11:00–19:00, 1,600 cents). Assignment uses the world seed and stable IDs, not personality or collection order. Each agent persists the employment version, profession, workplace, shift start/end, salary, current work day, and last paid work day. `last_paid_work_day` is checked and updated with the balance in the same state transaction, so restart or a repeated completion call cannot pay a day twice. A legacy agent already committed to `WORK` completes that persisted shift and payment before adopting the V2 contract.

Timed action commitment provides hysteresis: Utility AI evaluates only while the agent is in `WANDER`; once a timed action begins, it cannot be replaced until completion. Recovery then changes the inputs before the next evaluation. This prevents tick-to-tick oscillation without mixing lifecycle effects into scoring.

### Social interactions

`SocialSystem` is the backend-authoritative coordinator for Milestones 3B–3D. Partner discovery considers simulated hour, needs, availability, perception radius, distance, current affinity, pair recency/novelty, formal bond state, personality compatibility, and a stable SHA-256 tie-break. It excludes agents committed to another action and agents currently eligible to work, so conversation selection cannot pull someone out of a shift or another timed action.

Selecting `SOCIALIZE` atomically reserves both participants under one `SocialInteraction` ID. Both move toward a fixed shared rendezvous, enter `CONVERSING` together, accumulate 30 simulated minutes, and complete exactly once. General and pair-specific cooldowns limit repetition. A restart reloads the active interaction and normalization either restores its two-sided state or repairs an impossible partial reservation back to wandering.

One `SocialRelationship` row represents each unordered pair with sorted IDs, affinity clamped to −100..100, interaction count, first/last interaction timestamps, formal state, transition idempotency keys, and a schema version. Conversation outcome uses explicit symmetric personality compatibility, prior affinity, generosity tone, shared bounded mood tone, and deterministic bounded noise. Raw personality compatibility is centered by the fixed `0.342` expected-pair baseline measured over deterministic generated populations before it contributes to the outcome. This preserves the original component ordering while making zero mean "typical generated pair" instead of "fully incompatible". The prior-affinity term remains a small symmetric feedback that can deepen either sign. Each applied completion creates one immutable `CONVERSATION` memory per participant with the other agent, timestamp, affinity delta, and significance. The repository retains only the configured most recent memories per agent.

Formal state interprets that continuous history; it never replaces or directly mutates affinity. `NEUTRAL → FRIEND` requires affinity at least +10, six accumulated interactions, seven simulated days since the first interaction, and the six-memory window to contain at least three positive observations, at least two-thirds positive consistency, and net delta of at least +1.5. `NEUTRAL → RIVAL` applies the symmetric negative criteria at −10. A high magnitude after only one or two conversations therefore remains neutral. Criteria are centralized in `SocialParameters` and evaluated only after an idempotently completed conversation.

Hysteresis gives bonds stability without permanence. A friend can return to neutral only after two simulated days in the state, affinity falls to +4 or below, and the recent window contains at least two negative observations, at least half negative consistency, and net delta no greater than −0.75. Rivalry dissolves symmetrically after affinity recovers to −4 or above and equivalent positive evidence exists. There is no direct `FRIEND ↔ RIVAL` transition: a pair must first become neutral and can form the opposite bond only on a later completed interaction.

Bond feedback is deliberately smaller than existing encounter signals. A friend receives at most +0.06 in partner ranking, reduced when novelty is low; a rival receives at most −0.04, and that penalty weakens with recency so renewed contact remains possible. Distance, affinity, pair cooldown, novelty, availability, and stable tie-breaking remain active. Bond state does not alter the conversation outcome formula, does not bypass work/survival availability, and does not create follow, confrontation, or obligation actions. Mood is independent temporary agent state, not a bond label. Future social features should consume the versioned relationship snapshot and structured transition events rather than couple new rules directly to `SimulationEngine` or the client.

Milestone 4C1 adds `RomanticSystem` as a consumer of completed social history, without changing conversation effects. For every pair that interacts, it owns two independent records (`A → B` and `B → A`). Attraction begins at zero, remains bounded to 0–100, and is learned gradually only after an idempotently completed conversation. There is no strong seeded attraction; the seeded source-specific preference profile supplies only a directional compatibility predisposition and forms a future preference boundary without implementing orientation.

Each update combines symmetric affinity (46%), directional romantic compatibility (24%), the source agent's six most recent bounded memories of that target (20%), a small friend bonus or a strong rival penalty, and at most ±3 percentage points from the shared pre-outcome mood component. Relationship maturity scales the result until both eight interactions and fourteen simulated days have accumulated. A bounded learning rate and deterministic interaction-specific interpretation signal move attraction by at most four points per conversation. Equal seed, IDs, state, memories, and completed interaction therefore replay identically.

`NONE → INTERESTED` requires attraction at least 27, at least eight interactions, at least fourteen days of relationship age, three positive recent memories, and 60% positive consistency; rivalry blocks formation. Interest can end only after seven days in state, attraction at or below 18, and sustained negative evidence or rivalry. These separated thresholds provide hysteresis. A mutual state is derived only when both directional records are interested; it is not a third relationship model. Directional and mutual transitions carry the completed interaction ID and emit once. A mutual formation applies only the centralized +2 mood stimulus; unilateral attraction and numeric drift are silent.

An interested target receives at most +0.04 in the existing partner ranking, below the +0.06 friendship bonus and attenuated as novelty falls. It cannot make `SOCIALIZE` available, bypass critical needs, schedules, distance, cooldowns, bilateral reservation, or action commitment. It does not change affinity outcomes, memories, bonds, goals, housing, work, or resources. The deterministic 100-day validation retained all 45 possible conversation pairs and limited the busiest pair to 6.13%, so no exclusivity mechanism or corrective quota was added.

Milestone 4C2 adds `RomanticRelationshipSystem` as a separate symmetric consumer after the two 4C1 directional updates. A sorted pair has only `NONE` or `DATING`; the service refuses overlapping active partners both when loading and after each transition. Formation is considered only on the completed conversation that supplies the evidence and requires at least fourteen days of sustained mutual interest, attraction of at least 35 in both directions, fourteen pair interactions, affinity at least +5, four positive memories, at least two-thirds positive recent consistency, no rivalry, and both agents free of another relationship. Mutual interest alone is therefore insufficient, and friendship remains neither required nor guaranteed.

Dating owns a distinct 0–100 stability value rather than reusing affinity. Its explainable quality target weights the weaker attraction (30%), mean attraction (15%), affinity (20%), the eight-conversation memory window (25%), interaction frequency/recency (7%), and the shared pre-outcome mood context (3%). Each completed conversation moves stability only 22% toward that target and by at most six points. Breakup additionally requires at least 21 days in the relationship, stability at or below 32, three accumulated low-quality interactions, and rivalry, lost mutual interest, sustained negative memories, prolonged disconnection, or combined deterioration. This hysteresis prevents a single bad conversation or temporary mood from ending a healthy relationship.

Formation and breakup emit one typed event keyed by the completed interaction, add one bounded significant memory to each participant, and apply centralized temporary mood stimuli (+6/−8). A breakup returns only the formal pair to `NONE`; attraction, affinity, friendship/rivalry, goals, accounting, and ordinary social availability are preserved. The dating partner receives at most +0.075 in the existing novelty-attenuated partner ranking. Positive friendship and dating bonuses do not stack past that dating preference, so pair cooldown, recency, third-party opportunity, survival, work, and action commitment remain authoritative. There is no `DATE` action.

This slice deliberately has no marriage, sexual behavior, children, jealousy, infidelity, concurrent dating, polyamory, dating market, courtship action, romantic goal, orientation model, gossip, groups, reputation, gifts, social obligations, confrontation, dialogue, or social need meter. Friendship and rivalry remain independent symmetric history labels; attraction remains directional; dating is only the exclusive formal state described above.

### Events

Events are immutable structured records with a stable type, simulation timestamp, participating agent IDs, optional location, JSON metadata, importance from 0–100, and a sequence-backed ID. The engine retains a recent in-memory feed while SQLite stores the event history.

The simulation currently emits:

- `WORLD_STARTED`
- `WORLD_RESUMED`
- `DESTINATION_CHOSEN`
- `AGENT_MOVED` (arrival, not every animation frame)
- `HUNGER_HIGH` (first crossing of 75)
- `ENERGY_LOW` (first crossing of 25)
- `EATING_STARTED`, `AGENT_ATE`, `EATING_FINISHED`
- `REST_STARTED`, `REST_FINISHED`
- `SLEEP_STARTED`, `SLEEP_FINISHED`
- `FOOD_PURCHASE_STARTED`, `FOOD_PURCHASED`, `FOOD_PURCHASE_FAILED`
- `FOOD_CONSUMED`, `FOOD_LOW`, `MONEY_LOW`
- `WORK_COMMUTE_STARTED`, `WORK_STARTED`, `WORK_FINISHED`, `SALARY_RECEIVED`
- `SOCIAL_APPROACH_STARTED`, `CONVERSATION_STARTED`, `CONVERSATION_FINISHED`, `AFFINITY_CHANGED`
- `FRIENDSHIP_FORMED`, `FRIENDSHIP_ENDED`, `RIVALRY_FORMED`, `RIVALRY_ENDED`
- `MOOD_CHANGED` (meaningful explicit stimulus only; never passive recovery)
- `GOAL_STARTED`, `GOAL_COMPLETED`, `GOAL_ABANDONED` (lifecycle transitions only; never progress ticks)
- `RECURRING_EXPENSE_PAID`, `RECURRING_EXPENSE_MISSED` (one event per due period)
- `FINANCIAL_RESERVE_LOW` (transition only; no per-tick warning)
- `HOME_CHANGED` (one atomic upgrade/downgrade transition; residential evaluations that stay are silent)
- `ROMANTIC_INTEREST_FORMED`, `ROMANTIC_INTEREST_ENDED` (directional transitions only)
- `MUTUAL_ROMANTIC_INTEREST_FORMED`, `MUTUAL_ROMANTIC_INTEREST_ENDED` (derived pair transitions only)
- `ROMANTIC_RELATIONSHIP_STARTED`, `ROMANTIC_RELATIONSHIP_ENDED` (exclusive symmetric lifecycle transitions only)

Low-resource events are emitted only when a mutation crosses the configured threshold, not on every tick.

### Event scoring and story threads

Milestone 5A1 adds `EventScoringSystem` as a synchronous observer after `EventFactory` creates a `WorldEvent`. It receives only the immutable event and its own bounded historical summary. Its output cannot affect candidate availability or scores, actions, movement, needs, resources, economy, goals, mood, social state, attraction, or dating. It does not poll agents or run each frame. The engine exposes the latest observer state in snapshot v0.10 for inspection and frontend-only Milestone 5A2 consumption.

Every event receives one deterministic score:

```text
final = clamp(base + rarity + repetition + magnitude + continuity, 0, 100)
```

Components are rounded to two decimals before the final sum and remain individually present in `ScoredEvent`. `BASE_SCORES` and all limits live together in `event_scoring.py`/`EventScoringParameters`. Base values are:

| Base | Event types |
| ---: | --- |
| 3 | `AGENT_MOVED` |
| 4 | `DESTINATION_CHOSEN` |
| 5 | `FOOD_PURCHASE_STARTED`, `WORK_COMMUTE_STARTED`, `EATING_STARTED`, `REST_STARTED`, `SLEEP_STARTED` |
| 6 | `EATING_FINISHED` |
| 7 | `REST_FINISHED` |
| 8 | `FOOD_CONSUMED`, `WORK_STARTED`, `SLEEP_FINISHED`, `SOCIAL_APPROACH_STARTED` |
| 9 | `AGENT_ATE` |
| 10 | `FOOD_PURCHASED`, `WORK_FINISHED`, `CONVERSATION_STARTED` |
| 12 | `WORLD_RESUMED` |
| 14 | `SALARY_RECEIVED` |
| 18 | `RECURRING_EXPENSE_PAID` |
| 20 | `CONVERSATION_FINISHED` |
| 22 | `MOOD_CHANGED` |
| 25 | `WORLD_STARTED`, `AFFINITY_CHANGED` |
| 30 | `FOOD_LOW` |
| 35 | `GOAL_STARTED` |
| 38 | `HUNGER_HIGH`, `ENERGY_LOW` |
| 42 | `FOOD_PURCHASE_FAILED`, `MONEY_LOW` |
| 48 | `FINANCIAL_RESERVE_LOW` |
| 50 | `GOAL_ABANDONED` |
| 52 | `RECURRING_EXPENSE_MISSED`, `ROMANTIC_INTEREST_ENDED` |
| 58 | `FRIENDSHIP_ENDED`, `RIVALRY_ENDED`, `ROMANTIC_INTEREST_FORMED` |
| 62 | `FRIENDSHIP_FORMED`, `GOAL_COMPLETED`, `HOME_CHANGED`, `MUTUAL_ROMANTIC_INTEREST_ENDED` |
| 66 | `RIVALRY_FORMED` |
| 70 | `MUTUAL_ROMANTIC_INTEREST_FORMED` |
| 80 | `ROMANTIC_RELATIONSHIP_STARTED` |
| 84 | `ROMANTIC_RELATIONSHIP_ENDED` |

Rarity is global per event type and decays as `cap / sqrt(previous_count + 1)`. Events whose base is at most 24 have a cap of +3, so a first trivial event cannot become important; other types cap at +8. Semantic repetition uses event type plus participants rather than event ID. Symmetric events sort participants; directional interest preserves source/target order. A repeated key receives as much as −16 and the penalty fades linearly to zero over three simulated days.

Magnitude uses only metadata already present in the structured event and bounded observer history. It distinguishes hunger/energy severity, low balance, failed purchases, missed-expense coverage, reserve depletion, affinity delta, bond strength, housing cost/reserve change, attraction/stability evidence, goal duration, and salary amount. Economic pressure may add at most +4 for prior low-money, failed-purchase, missed-expense, or low-reserve observations involving that same agent inside the continuity window; this captures a trajectory without creating debt, a new need, or a hidden economic rule.

Continuity uses explicit predecessor sets, canonical participants, and the latest matching recent event or thread summary. Examples are goal start → completion/abandonment, affinity change → formal bond transition, low reserve/missed expense → downgrade, unilateral interest → mutual interest → dating, and dating → breakup. Its maximum is +10, fading to +5 at the end of a 60-day window. An upgrade never inherits crisis continuity merely because a prior low-reserve event exists.

Only meaningful survival, economic-pressure, housing, goal, formal-social, and romantic transitions create threads. Routine movement, work, meals, salaries, and ordinary conversations are scored but do not create permanent narrative containers. IDs are stable and broad (`survival:agent-03`, `economy:agent-08`, `housing:agent-03`, `goal:agent-05`, `social:agent-01:agent-02`, `romance:agent-04:agent-08`); pair IDs are canonical even when attraction itself is directional. A thread stores category, participants, first/last simulated timestamp, event count, cumulative and peak score, last event type, and active state—never prose, camera state, or visual instructions.

Recent scored events and threads are each capped at 128. Threads become inactive after 60 simulated days without a relevant event. Capacity pruning removes the least-recent inactive summary first, then the least-recent active summary if the hard limit is reached; a later event can begin a fresh summary under the same conceptual ID. This bound is independent of the unbounded SQLite `events` audit history.

`backend/scripts/analyze_event_scores.py` is the deterministic real-event replay/analysis entry point. The focused test fixture feeds a known salary → unilateral interest → mutual interest → relationship sequence directly to the scorer, so complete arcs and counterfactuals do not require a 100-day world run.

### Persistence

The repository maps domain snapshots to SQLAlchemy tables. World state, agents, needs, and events are persisted in one transaction. Static locations are regenerated from the seed/versioned map definition; mutable agent state and the event sequence are stored. Deterministic per-agent journey generation avoids requiring a serialized random-number-generator object.

Startup uses additive migrations for existing SQLite worlds. In addition to Milestone 2 fields and Milestone 3A personality columns, Milestone 3B adds nullable social reservation/cooldown columns plus normalized relationship, active-interaction, and memory tables. Mundo V2 adds the non-breaking `employment_version` column. Milestone 3C additively adds formal state, first/transition timestamps, transition idempotency key, and `relationship_version`. Milestone 3D adds `mood`, `mood_baseline`, `mood_updated_at`, and `mood_version` to agents with deterministic neutral defaults. Milestone 3E additively stores the current goal lifecycle. Milestone 4A adds housing cost/comfort, periodic timing/idempotency, cumulative accounting, missed-count, reserve latch, and economy version columns. Milestone 4B adds moving expense, activation/evaluation periods, recent-accounting baselines, stability/pressure counters, change count, and JSON explanations for the last evaluation/change. Milestone 4C1 adds the normalized `romantic_interests` table with a directional composite primary key and completed-interaction transition keys. Milestone 4C2 adds the normalized symmetric `romantic_relationships` table, including stability/history evidence, active duration/counts, and completed-interaction evaluation/transition keys. Milestone 5A1 adds one `event_scoring_state` row containing only the bounded scored-event/thread summaries, cumulative type counts, last sequence, and expiry count needed for deterministic restart continuity. A legacy world with no row bootstraps from its retained recent events once; subsequent event and scoring state saves are atomic. No older column is repurposed. Existing worlds retain affinity, memories, resources, employment, actions, bonds, mood, goals, accounting, mobility, events, and directional attraction, and begin with no fabricated formal relationship. Fresh databases receive the complete SQLAlchemy schema. Saves validate active exclusivity and synchronize romance, economy, goals, mood, bounded social state, and observer summaries in the same transaction as agent state and events. `last_decision` remains intentionally transient.

### API

FastAPI routes only query the engine and serialize results. The WebSocket endpoint subscribes to bounded queues; slow clients drop obsolete snapshots instead of applying backpressure to the simulation.

Milestone 5B adds one deliberately narrow write route, `POST /api/captures/raw`. It accepts only a WebM request body and validated, size-limited capture metadata in `X-Aquarium-Capture-Metadata`; the server generates a UUID-based filename inside its configured fixed directory. MIME, body size, metadata shape, and empty bodies are rejected before publication. The body is streamed to a temporary file and the same-stem WebM/JSON pair is published atomically with cleanup on failure. The client cannot supply a filename or filesystem path, uploaded media is never executed, and capture files are not stored in SQLite.

### Automatic spectator Director

Milestone 5A2 adds `frontend/src/aquarium/director.ts` as a pure presentation reducer over new backend-authored `ScoredEvent` records. React matches each score to its immutable source `WorldEvent` and optional backend `StoryThread`, marks retained history as seen on initial load, and submits only later scores. The frontend never recomputes base, rarity, repetition, magnitude, continuity, or the final score. `DirectedMoment` is an ephemeral decision containing the source event identity/type/sequence, unchanged score/category/participants/location/thread/timestamp, one of `IGNORE`/`CARD`/`FOCUS`/`HIGHLIGHT`, a suggested visual target and duration, attention priority, explicit reason codes, and its relation to the current moment. It is neither a domain event nor persisted state.

The centralized initial thresholds are 45 for `CARD`, 65 for `FOCUS`, and 80 for `HIGHLIGHT`. A card lasts five seconds, focus seven, and highlight nine; minimum exposure is 2.5/3.5/4.5 seconds respectively. Preemption additionally requires a strictly higher level and a 20-point source-score margin, so 80 can replace 45 after protection while 55 cannot replace 52. A finished moment returns smoothly to overview, waits 2.5 seconds, then considers the bounded queue. The queue is deduplicated and capped at four; its ordering uses the unchanged score plus at most four local attention-priority points for an already active backend thread. Capacity loss remains visible in session metrics.

An event in the current `StoryThread` updates the card/focus in place and may extend the moment by two seconds, at most twice and never beyond 15 seconds total. A recently presented category inside twelve simulated hours is reduced one presentation level and receives lower queue priority, without modifying its `ScoredEvent`; this prevents consecutive goals from all becoming highlights without imposing a population or category quota. Events with no authoritative participant or location degrade to `CARD`. `CARD` always has `suggestedFocus=NONE`; only `FOCUS` and `HIGHLIGHT` may compose the existing camera primitives.

Manual pan, zoom, canvas selection, follow, overview, or future explicit location focus immediately clears current/queued automatic attention and establishes a 12-second frontend-local override. Natural completion is the only path that automatically returns to overview; manual or OFF transitions leave the spectator's camera untouched. Director state defaults ON, can be switched OFF locally, and never replays scores observed while OFF. Debug shows the current decision, unchanged score, level, thread, reasons, four-item queue, override, aggregate session metrics, and a 30-item history that retains at most eight routine ignores. No policy runs per Phaser frame: React reacts only to new scores and scheduled visual expirations.

### Rolling video capture

Milestone 5B adds an optional browser-only observer after the Director. `CaptureSession` is intentionally separate from `DirectedMoment`: it records one immutable primary trigger, optional bounded secondary triggers, score components, story/thread context, simulated timestamp, requested and actual pre/post-roll, canvas dimensions, FPS, selected MIME, status, stored reference, and error. Capture never emits a world event, changes a score, holds a camera focus, advances time, or feeds back into the simulation or Director.

`RollingCaptureController` captures the actual Phaser `HTMLCanvasElement` with `captureStream(30)` and one `MediaRecorder`, preferring VP9, then VP8, then generic WebM according to `MediaRecorder.isTypeSupported`. The stream contains the world, characters, Director camera movement, and Phaser-rendered effects exactly as displayed. React HUD, clock, daylight CSS overlay, cards, controls, and Debug panels are DOM and deliberately remain outside the raw video; V1 does not attempt fragile DOM-to-canvas composition. The future editing layer can reconstruct overlays from the structured JSON.

Capture is OFF by default and has an explicit local Debug toggle. ON maintains complete recorder epochs in a bounded pre-roll buffer: requested pre-roll is 15 seconds, post-roll is 20 seconds, chunks are requested every second, memory is capped at 32 MiB and 64 chunks, and one clip is capped at 50 seconds. Idle recording rotates at the pre-roll boundary so a saved clip is made only from ordered chunks produced by one recorder epoch rather than concatenating unrelated WebM containers. Consequently actual pre-roll is up to 15 seconds and can be shorter immediately after enabling or rotating the recorder. Old epochs and chunks are released rather than accumulating across clips.

Only `FOCUS` and `HIGHLIGHT` start automatic capture; `CARD` never does. A nearby eligible moment extends the active post-roll within the hard duration cap and becomes one of at most 16 secondary triggers while the original trigger remains primary. A Debug-only manual trigger exercises the pipeline and is marked `MANUAL_TEST`; Director OFF cannot create automatic clips. At most one finalized payload awaits upload. One failed Blob can be retried explicitly, but there is no unbounded offline queue, SQLite/localStorage chunk persistence, or restoration across reload. Unsupported MIME, recorder, stream, and upload failures remain local capture errors; Director, UI, WebSocket, and simulation continue normally.

### Offline Short Factory

Milestone 5C adds `short_factory.py` as a separate local media boundary after raw capture. It is never imported by `SimulationEngine`, FastAPI, Event Scoring, the Director, or browser capture. The single-clip/batch CLI reads an immutable same-stem WebM/JSON pair from the configured raw directory, validates the Pydantic sidecar plus real file size, filename, WebM/Matroska container, codec, dimensions, packet-derived duration, event/category, score, and presentation level, and only then invokes FFmpeg. Batch admission is FOCUS/HIGHLIGHT by default; a marked manual clip requires explicit selection or `--include-manual`.

`ShortJob` records its deterministic ID, source/primary and secondary triggers, stable participant IDs and names, category/score, input and output probe data, trim, temporal plan, crop plan/reason, generated title/description/copy, tool versions, bounded logs, paths, status, timestamps, and error. Its ID is SHA-256-derived from capture identity plus factory/layout version. A completed job with both artifacts is reused rather than rendered twice; FAILED jobs may be retried. Each job is isolated, temporary files are cleaned, raw inputs remain untouched, and atomic per-job JSON plus `manifest.json` retain at most 256 latest records. The 1.1 models load the retained 1.0 manifest additively. There is no SQLite schema or HTTP endpoint for generated media.

Composition is centralized and deterministic. `FULL_SCENE` preserves the complete source as a Lanczos-scaled, aspect-correct foreground over a dark blurred copy of itself and remains mandatory for legacy or unsafe metadata. Schema 1.1 `authoritative_focus_region` may enable `FOCUS_CROP` only when its captured dimensions match ffprobe, screen and normalized geometry agree, every ordered primary participant is covered, and a safe 9:16 crop exists. The region already contains capture-side padding, so the factory does not pad it a second time. The older additive `editorial_focus_region` remains readable with its original factory padding for compatibility. Focus Crop uses at most 1.045× slow zoom beginning two seconds before the event. No scene analysis, subject inference, or simulation rule participates. Output remains 1080×1920, 30 FPS, H.264/libx264, yuv420p, fast-start MP4, with source audio discarded and no new audio. Clips up to 35 seconds remain whole; longer clips retain the primary event around the preferred 12-second pre-roll while guaranteeing at least 15 seconds after it when available.

`short_templates.py` owns the `pt-BR` locale boundary and two to four deterministic factual variants for known romance, social, housing, economy, goal, and survival transitions, plus bounded fallbacks and manual validation copy. Variant selection hashes event identity, type, and locale; it never uses randomness, dialogue, motives, causal claims, durations, or facts absent from metadata. Titles and description stubs are persisted alongside the visible copy.

The ASS overlay is a finite timeline rather than a static card: hook at 0–3.2 seconds; participant identification at approximately 1.4–5.6; thread/secondary context and category/time around 3.6–7.2; reinforcement beginning exactly at the primary event's captured real-time offset for 2.8 seconds; and an `AI AQUARIUM` closing over the final 2.6 seconds after the event. Short fades provide entry/exit and the scene receives quiet intervals between overlays. Left/right safe margins are 72/220 pixels, the hook starts 128 pixels from the top, and event reinforcement reserves 420 pixels from the bottom for platform chrome. FFmpeg and ffprobe resolve from explicit CLI paths, environment configuration, or `PATH`; absence is a clear per-run error rather than a simulation failure.

### Authoritative capture framing

Milestone 5C4 adds a presentation-only geometry path after the Director has already chosen a real `FOCUS` or `HIGHLIGHT`. `focusFraming.ts` waits 480 ms for that camera move to settle, then samples actual Phaser participant container bounds and the visible communication bounds every 100 ms for up to 1.65 seconds. The pure merge function forms one conservative envelope, applies centralized margins (including extra room above agents when communication is visible), clamps it to the real canvas, and declares it crop-eligible only when every primary participant remains represented and the result is neither degenerate nor excessively wide. Identity is stable across immutable snapshot object replacement, so a WebSocket update cannot restart the camera tween or sampling window.

The resulting schema 1.1 `authoritative_focus_region` contains `PHASER_DIRECTOR`/`DIRECTED_MOMENT_PARTICIPANTS` source evidence, `AUTHORITATIVE` confidence, event ID, ordered participant IDs, world/screen/normalized rectangles, actual canvas dimensions, scroll/zoom/viewport camera state, Director level, simulated and real sampling timestamps, sample count, eligibility, and an explicit reason. `RollingCaptureController` attaches only a matching event/level/participant region to the active immutable primary trigger and retains at most 24 pending regions for effect-order races. Turning capture OFF, disposing, a canvas resize, or a mismatch discards this auxiliary data rather than weakening the upload contract. Debug may draw a DOM rectangle for inspection, but that overlay is outside `captureStream()` and never enters the raw.

The backend validates schema 1.1 additively while continuing to accept unchanged 1.0 sidecars. It cross-checks normalized versus screen bounds, canvas versus camera viewport, summary fields versus the nested region, primary participants, trigger identity, Director level, and timestamps before publishing the immutable pair. Short Factory 1.2 then validates the region again against probed media. A safe region produces a recorded `FOCUS_CROP`; missing, legacy, resized, mismatched, distant, or unsafe evidence records an explained `FULL_SCENE`. The factory never detects faces/characters or invents coordinates.

Capture keeps the actual adaptive Phaser canvas instead of adding a hidden fixed-resolution renderer: validation observed 992×620 at 1440×810, 918×620 at 1366×768, and 334×520 at 390×844. Forcing 1280×720 would duplicate rendering or upscale a source the viewer did not see, increasing CPU/memory and weakening the actual-canvas boundary. Offline output remains the existing fixed 1080×1920 contract. Desktop/notebook focus samples cropped safely; the narrow sample deliberately selected `FULL_SCENE` because retaining both participants inside 334 pixels was more important than forcing a crop.

### Temporal framing polish

Milestone 5C5 keeps the 5C4 geometry and adds its real validity interval to the same additive capture schema 1.1. `AuthoritativeFocusRegion.first_sampled_at` records the first accepted sample while `sampled_at` remains the last. At finalization, capture derives absolute `event_at`/`focus_valid_from`/`focus_valid_until` plus raw-relative event/focus offsets from the immutable primary trigger, actual pre-roll, and those sampling instants. The backend requires the temporal fields as one complete group, checks absolute ordering, reconciles offsets with timestamps and actual pre-roll, and rejects windows outside the raw duration. Old schema 1.0 and pre-5C5 schema 1.1 sidecars remain valid because every new field is optional as a group.

Short Factory 1.3 plans temporal framing only after editorial trim, so its persisted `CropPlan` retains both source-relative evidence and output-relative event/window offsets. Complete, safe evidence selects `TEMPORAL_FOCUS`/`AUTHORITATIVE_WINDOW`: FFmpeg builds the ordinary `FULL_SCENE` and the 5C4 focal crop from the same decoded source, then crossfades full frames with `A*(1-w)+B*w`. Entry and exit are symmetric, capped at 0.45 seconds, and require at least a 1.2-second usable focus window. Complete but unsafe, too-short, out-of-trim, vertical, resized, or inconsistent evidence falls back to explained `FULL_SCENE`; older schema 1.1 geometry without temporal validity retains the conservative static `FOCUS_CROP`/`LEGACY_STATIC` behavior. The manifest records strategy, source dimensions, event/window offsets, transition and fallback reason.

This remains an offline editorial operation. It does not move the gameplay camera, resample Director decisions, track subjects, infer focus, mutate capture timing, or feed anything back into the simulation. The temporal branch uses three bounded FFmpeg video branches for the duration of one job and exits with the existing subprocess timeout/retry isolation; real 26-second validation renders took approximately 64–69 seconds on the development machine.

### Frontend

React owns layout, connection state, the global clock/HUD, mode selection, categorized feeds, the single important-event card lifecycle, Director scheduling, rolling-capture orchestration, camera controls, and selected-agent panels. Visual Pass V2 exposes two views over exactly the same immutable snapshot. `Spectator` is the default human layer: current activity, readable mood, profession, home/comfort/cost, personal goal, formal partner, liquid balance, material pressure, friends, and rivals. `Debug` preserves every Visual V1 surface and adds compact Director, Visual Communication, and Capture diagnostics: needs, mood recovery, goals and progress, complete accounting and residential explanations, employment, personality, all symmetric relationships/memories, formal dating and stability, directional attraction, seven Utility AI candidates, modifier decomposition, coordinates, visual-attention state, active template/source/priority/duration/reason, buffer duration/chunks/bytes, current capture session, saved count, last result, MIME, and recoverable error. Toggling the view never reconnects, restarts, advances, or mutates the world.

`spectator.ts` remains the pure card-copy, ambient-light, temporary-indicator, selection, and camera-framing boundary. Milestone 5A2 reuses its single `ImportantEventCard` renderer but moves automatic admission/queueing to `director.ts`. Routine events remain available in Debug; Spectator still keeps a concise event feed. The initial scored snapshot is marked seen, so reloading a mature world does not replay retained observer history as if it happened now.

Phaser owns canvas lifecycle and presentation. `AquariumScene` creates the illustrated 12-location map once, retains one composed character view per agent, reconciles those views against WebSocket snapshots, and interpolates only toward authoritative coordinates. Café Aurora, Escritório Azul, Oficina Rubi, Ateliê Central, and Mercado Coral retain distinct renderer identities; home profiles add only moderate comfort-linked trim/plant detail. Behavioral capabilities still come exclusively from backend functions. `visuals.ts` uses a fixed ten-character catalog keyed by stable agent ID (with a deterministic fallback for an unexpected future ID), combining skin, hair, hairstyle, clothing, outfit detail, accessory, and accent. Appearance never reads personality, money, needs, mood, housing, relationships, or social class.

Milestone 5C3 adds `visualCommunication.ts` as a pure observer over immutable snapshot/event data. It maps action starts, affinity deltas, bond and romantic transitions, goals, housing/economic events, and a small set of clearly supported agent-state thoughts into finite `VisualCommunicationMessage` values. Phrase variants use a stable hash of event identity, participants, simulated timestamp, and semantic context; no wall-clock randomness or `Math.random()` participates. Positive/neutral/negative conversations come from the real affinity delta. Unilateral attraction is anchored only to its source agent; mutual interest and formal dating have separate templates and symbols. Mood can choose only a semantically equivalent tone variant and never changes the source outcome.

The policy admits at most two textual bubbles and five icon bubbles globally, never more than one textual bubble per involved agent. Important relationship transitions outrank relevant interactions, which outrank occasional thoughts, which outrank routine action starts. Thoughts use 90-minute simulated windows, a 180-minute per-agent cooldown, deterministic sparse admission, and real thresholds/context. Director FOCUS/HIGHLIGHT contributes only a bounded priority boost for the same source event; it does not alter Director state, event score, communication meaning, or camera commands.

`VisualCommunicationRenderer.ts` turns those messages into compact rounded Phaser containers with a tail, high-contrast PT-BR text, camera-aware inverse scaling, viewport clamping, and a simple close-agent offset. Shared interactions use the participant midpoint; two-speaker snippets alternate rather than stacking. The renderer reuses a fixed seven-object pool and owns no timer, tween, listener, texture-generation loop, or DOM node. Shutdown destroys the pool and pure-layer state. Because the bubbles live in the same Phaser scene as the residents, the unchanged 5B `canvas.captureStream(30)` naturally records them while React HUD/cards/debug panels remain excluded.

Walk cycles and the existing action poses remain lightweight. Routine action icons now appear briefly on structured starts instead of remaining above an agent for hours. Mood changes only a restrained face mark derived from the server value; it creates no new emotional category. Social snippets last only long enough for one or two sequential phrases, and relationship/event messages replace weaker concurrent state on the same agent. Phaser character and bubble objects are reused across snapshots; no texture generation, particles, per-frame DOM work, or authoritative state was added.

The camera uses a resizable Phaser viewport over fixed world bounds. Public scene primitives provide agent focus, multi-agent focus, agent follow, location focus, and overview return with eased pan/zoom. The Director composes only `focusImportantEvent` over those primitives and lets React own duration/preemption; it does not add a second camera system. Scene/container inputs report manual intent before moving the camera so the Director yields immediately. Card-only moments never call the camera, automatic completion returns to overview, and manual override cancels that return.

One DOM overlay derives a smoothly interpolated dawn/day/dusk/night tint solely from the simulated clock; CSS transition absorbs accelerated snapshot steps without tying presentation to frame count. HUD, cards, controls, and labels sit inside safe insets and remain above the tint. Desktop 16:9 keeps the world and concise spectator panel side by side; notebook preserves both; narrow and 390×844 layouts put the world first, keep essential overlays within the map, and move the resident/feed panels below rather than covering the simulation.

## Configuration

All backend settings use the `AQUARIUM_` prefix. Important values include seed, simulated minutes per real second, tick frequency, save interval, database URL, recurring-expense period, basic recurring cost, low-reserve threshold, housing-evaluation period, moving cost, move cooldown, stability/pressure periods, upgrade reserves, projected coverage, the fixed raw-capture directory, maximum capture body size, maximum metadata size, local shorts directory/manifest limit, and optional FFmpeg/ffprobe executable paths. Vite accepts `VITE_API_BASE_URL` for a non-default backend origin. Frontend capture timing, chunk, memory, MIME preference, FPS, and bitrate parameters are centralized in `frontend/src/aquarium/capture.ts`; Short Factory media parameters are centralized in `short_factory.py`.

## Scalability path

The modular monolith is sufficient for tens to hundreds of simple residents. Likely future pressure points are event volume, expensive decision scoring, and browser payload size. Those can be addressed with event batching, spatial interest regions, snapshot deltas, and separate workers without changing the domain model or frontend authority boundary.

## Milestone 5D — pilot operations

Milestone 5D adds a strictly operational path beside the immutable v0.10 world snapshot. `SimulationMonitor` records successful real-time tick/save instants with a monotonic clock, save duration, and the latest bounded exception/traceback. `SimulationEngine._run` catches a fatal loop exception, marks the process-local state `FAILED`, logs it, and ends the task. It does not restart silently or persist possibly partial memory. A new process reloads the last durable SQLite world and starts with fresh health evidence.

`GET /api/health` remains a process-liveness response and includes the real nested simulation state. `GET /api/readiness` combines simulation and storage readiness: `OK` returns 200; `DEGRADED` and `FAILED` return 503. A delayed tick, delayed save, or recently recovered operational exception is degraded; a dead task, stopped loop, fatal exception, inaccessible storage scan, exhausted budget, or critically low free disk is failed. The Debug panel polls readiness independently, so a dead simulation WebSocket cannot leave a stale green display. These values are diagnostics only and never enter domain state, events, persistence, scoring, or Director behavior.

`StorageMonitor` performs a cached directory scan rather than per-tick work. It reports complete raw count/bytes, Shorts count/bytes, quarantine bytes, SQLite plus journal bytes and growth between samples, and free/total bytes for each involved volume. Central settings define raw and Shorts budgets, minimum free space, warning ratio, SQLite warning size, and cache time. The 5D retention mode is `WARN_ONLY`: warnings are rate-limited and readiness reflects them, but no media or SQLite event is deleted.

Raw publication now uses `.pending/<capture-id>/` as an explicit barrier. Video and metadata are written exclusively, flushed, fsynced and validated there; the server then renames both into the legacy flat directory and removes the pending transaction last. Two file renames are not claimed as one atomic filesystem transaction. Short Factory considers the pair published only when the same capture's pending directory is absent. Existing complete schema 1.0 and 1.1 flat pairs remain valid.

`capture_recovery.py` provides an offline, lease-protected scanner. It detects WebM-only, JSON-only, old `.tmp`, abandoned pending transactions, mismatched/invalid pairs, and upload residues. Dry-run is default. Apply mode moves each safe group into a unique `captures/quarantine/<id>/` directory with `reason.json`; it does not delete or repeatedly move already quarantined content. Symlinks/junctions require manual review. The same lease makes recovery refuse to run during an active upload.

Every native FFmpeg/ffprobe call has a timeout: 60 seconds for versions/probes and 900 seconds for a render by default. `subprocess.run` directly launches the configured executable without a shell; on timeout Python kills and waits for that direct child on Windows and POSIX. The current job records a specific retryable `FAILED`, temporary output is removed, raw/sidecar remain untouched, and the sequential batch proceeds to later jobs.
