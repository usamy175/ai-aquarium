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
                           │   ├──────────► Utility AI → personality influence → action lifecycle
                           │   └──────────► Structured events
                           ▼
                    SQLAlchemy repository
                           ▼
                         SQLite
```

## Source of truth

The backend exclusively owns world time, positions, targets, and events. Phaser keeps interpolated display coordinates, but every incoming snapshot can correct them. Closing all browser tabs does not pause the backend process. Restarting the process restores the last saved world snapshot.

## Module boundaries

### Domain

Pydantic models define transport-safe domain snapshots: `AgentState`, `Location`, `WorldTime`, `WorldEvent`, and `WorldSnapshot`. Event types and location types are enums rather than string literals.

### Simulation

`SimulationEngine` is the application service. It advances the clock, invokes the current movement policy, records events, persists at a configured interval, and publishes snapshots. It has no FastAPI knowledge.

The Milestone 1 policy is intentionally small: each resident walks to deterministic points near town locations and selects another destination after arrival.

### Needs

`needs.py` is a pure domain service that advances agent needs from elapsed simulated minutes. Hunger is a pressure value that rises toward 100; energy is a resource value that falls toward 0. Both are clamped to 0–100 and persisted with the agent.

The service returns threshold crossings instead of publishing events itself. `SimulationEngine` translates those crossings into `HUNGER_HIGH` and `ENERGY_LOW` events. This keeps rate/limit logic independently testable and avoids coupling the needs model to event storage or FastAPI. Regular value changes travel in authoritative snapshots rather than producing a noisy event on every tick.

### Decisions and actions

Milestone 2D implements this flow:

```text
Agent state + world time + resource/work availability
                       → Utility candidates → normalized base scores
                       → bounded personality modifiers → final scores
                       → DecisionEvaluation → chosen ActionType
                       → ActionExecutor → AgentResourceService / EmploymentService
                       → SimulationEngine → structured events
```

`UtilityDecisionEngine` evaluates one small candidate object for each existing action: `WANDER`, `EAT`, `BUY_FOOD`, `REST`, `SLEEP`, and `WORK`. Candidates first report explicit availability; impossible eating, buying, or working carries a typed reason and cannot win. Available candidates combine multiple continuous 0–1 considerations with centralized weights and thresholds to produce a normalized base score. `PersonalityInfluence` then applies bounded per-trait modifiers and clamps the final score to 0–1. Stable candidate order resolves exact ties, so equal state, seed, personality, and simulated minute produce equal decisions.

The decision layer is pure: it neither mutates the agent nor executes effects, movement, purchases, or salary. `SimulationEngine` provides the context, stores only the latest `DecisionEvaluation` on the agent snapshot, and passes the chosen action to the existing execution path. The evaluation exposes every candidate, its base score, considerations, personality modifiers, survival scale, final score, availability, reason, and chosen action. It is deliberately transient: SQLite does not retain a decision history and no per-tick decision events are emitted.

### Personality

Each `AgentState` owns a frozen `Personality` with integer `sociability`, `ambition`, `responsibility`, `impulsivity`, and `generosity` traits, each constrained to 0–100. `generate_personalities` derives moderately stratified profiles from the configured world seed, stable agent IDs, and SHA-256-derived local random seeds. Generation is independent of input order and does not consume the movement sequence, so adding the model does not make initialization depend on process randomness.

Milestone 3A activates only traits that have semantics in the existing six actions. Responsibility and ambition adjust work; responsibility applies a smaller maintenance modifier to eating, buying, rest, and sleep and discourages wandering during the work window. Impulsivity adds a small deterministic signal only to candidates within a narrow margin of the best base score. Sociability and generosity are stored and transported but intentionally have no score effect until later social actions exist.

Personality is subordinate to survival. A smooth pressure scale reduces all modifiers as hunger approaches 95 or energy approaches 10 and sets them to zero at the critical boundary. Base Utility AI scores and availability never change, committed actions remain non-interruptible, and all final modifiers remain visible at the transport boundary. This lets tests compare the same state under different profiles without hiding the underlying decision.

`ActionExecutor` owns mutually exclusive action lifecycle, simulated-time duration, progress, need recovery, and start/finish transitions. `WANDER` is movement-backed and indefinite. `BUY_FOOD` takes 10 simulated minutes after reaching the market, `EAT` lasts 20, `REST` 60, and `SLEEP` 420. `WORK` travels to the assigned workplace, can enter `WAITING_TO_START` after an early arrival, and then runs until that day's configured shift end. Late arrivals work only the remaining scheduled duration. No salary is paid for an abandoned or incomplete shift.

`AgentResourceService` is the only component that mutates money and food. Money uses non-negative integer cents, food is an intentionally narrow `food_units` count, and `FoodMarketPolicy` configures a fixed unit price, package size, recovery per unit, and low-resource thresholds. The market supply is unlimited. A purchase atomically subtracts the package price and adds its units; a completed meal consumes exactly one unit. A persisted one-shot action-effect marker prevents repeated completion effects during a cycle, while repository transactions save resources, action state, and events together.

`EmploymentService` owns work-window calculations and salary mutation. Each agent persists a deterministic profession, workplace, shift start/end, salary, current work day, and last paid work day. The default daily window permits departure from 07:00 for an 08:00–16:00 shift, with a two-hour late-start grace. Salary is 1,200 integer cents per completed shift. `last_paid_work_day` is checked and updated with the balance in the same state transaction, so restart or a repeated completion call cannot pay a day twice.

Timed action commitment provides hysteresis: Utility AI evaluates only while the agent is in `WANDER`; once a timed action begins, it cannot be replaced until completion. Recovery then changes the inputs before the next evaluation. This prevents tick-to-tick oscillation without mixing lifecycle effects into scoring.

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

Low-resource events are emitted only when a mutation crosses the configured threshold, not on every tick.

### Persistence

The repository maps domain snapshots to SQLAlchemy tables. World state, agents, needs, and events are persisted in one transaction. Static locations are regenerated from the seed/versioned map definition; mutable agent state and the event sequence are stored. Deterministic per-agent journey generation avoids requiring a serialized random-number-generator object.

Startup uses additive migrations for existing SQLite worlds. In addition to Milestone 2 needs, resources, action lifecycle, and employment fields, Milestone 3A adds five non-null personality columns. Existing populated worlds are deterministically backfilled from their stored seed and agent IDs; existing columns are preserved when a partially migrated schema is encountered. Fresh databases receive the complete SQLAlchemy schema. On load, `ActionExecutor.normalize_persisted_state` preserves valid commute, waiting, and in-progress work phases while repairing impossible partial states. `last_decision` remains intentionally transient; durable personality is restored before a fresh evaluation occurs.

### API

FastAPI routes only query the engine and serialize results. The WebSocket endpoint subscribes to bounded queues; slow clients drop obsolete snapshots instead of applying backpressure to the simulation.

### Frontend

React owns dashboard layout, connection state, clock, event feed, and the selected-agent Utility AI debug panel. The panel renders the five server-provided traits, sorts candidates, highlights the chosen action, and presents base score → per-trait modifier → final score plus unavailable reasons in Portuguese; it does not recalculate scores. Phaser owns canvas lifecycle and rendering. `AquariumScene` reconciles sprites against server snapshots and interpolates toward authoritative coordinates. It never advances agents independently.

## Configuration

All backend settings use the `AQUARIUM_` prefix. Important values include seed, simulated minutes per real second, tick frequency, save interval, and database URL. Vite accepts `VITE_API_BASE_URL` for a non-default backend origin.

## Scalability path

The modular monolith is sufficient for tens to hundreds of simple residents. Likely future pressure points are event volume, expensive decision scoring, and browser payload size. Those can be addressed with event batching, spatial interest regions, snapshot deltas, and separate workers without changing the domain model or frontend authority boundary.
