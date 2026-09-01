import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
    delete,
    inspect,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventScoringState,
    EventType,
    HousingEvaluation,
    PersonalGoal,
    PersonalGoalEndReason,
    PersonalGoalStatus,
    PersonalGoalType,
    Personality,
    PersonalityTrait,
    RelationshipState,
    RomanticInterest,
    RomanticInterestState,
    RomanticRelationship,
    RomanticRelationshipState,
    RomanticRelationshipTransitionReason,
    SocialInteraction,
    SocialInteractionPhase,
    SocialMemory,
    SocialMemoryType,
    SocialRelationship,
    WorldEvent,
    WorldTime,
)
from ai_aquarium.personality import generate_personalities


class Base(DeclarativeBase):
    pass


class WorldStateRow(Base):
    __tablename__ = "world_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    total_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    event_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class AgentRow(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    x: Mapped[float] = mapped_column(Float, nullable=False)
    y: Mapped[float] = mapped_column(Float, nullable=False)
    target_x: Mapped[float] = mapped_column(Float, nullable=False)
    target_y: Mapped[float] = mapped_column(Float, nullable=False)
    speed: Mapped[float] = mapped_column(Float, nullable=False)
    color: Mapped[str] = mapped_column(String(16), nullable=False)
    activity: Mapped[str] = mapped_column(String(160), nullable=False)
    destination_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    home_id: Mapped[str] = mapped_column(String(40), nullable=False)
    journey_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    hunger: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    energy: Mapped[float] = mapped_column(Float, nullable=False, default=80.0)
    mood: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mood_baseline: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mood_updated_at: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mood_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    money_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=7_200)
    food_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    housing_cost_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    housing_comfort: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    basic_expense_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recurring_expense_period_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=7
    )
    economy_started_at: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_recurring_expense_period: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    total_income_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_food_expense_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    total_recurring_expense_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    total_moving_expense_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    missed_recurring_expense_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    financial_reserve_low: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    housing_mobility_started_at: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_housing_evaluation_period: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    housing_stable_periods: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    housing_pressure_periods: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    housing_evaluation_income_baseline_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    housing_evaluation_food_expense_baseline_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    housing_evaluation_recurring_expense_baseline_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    housing_evaluation_missed_baseline: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    home_change_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    last_housing_evaluation_json: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    last_home_change_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    economy_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sociability: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    ambition: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    responsibility: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    impulsivity: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    generosity: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    profession: Mapped[str] = mapped_column(String(80), nullable=False, default="Funcionário")
    workplace_id: Mapped[str] = mapped_column(
        String(40), nullable=False, default="workplace"
    )
    work_start_minute: Mapped[int] = mapped_column(Integer, nullable=False, default=480)
    work_end_minute: Mapped[int] = mapped_column(Integer, nullable=False, default=960)
    salary_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=1_200)
    employment_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_work_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_paid_work_day: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_action: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ActionType.WANDER.value
    )
    action_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ActionStatus.MOVING_TO_TARGET.value
    )
    action_started_at: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    action_execution_started_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    action_duration_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    action_progress: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    action_effect_applied: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    social_partner_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    social_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    social_cooldown_until: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    goal_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    goal_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    goal_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    goal_started_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_updated_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_minimum_duration_until: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    goal_deadline_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_last_progress_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_progress: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_target: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_tracked_agent_ids_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]"
    )
    goal_ended_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    goal_end_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    goal_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    goal_selection_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    goal_available_at: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    goal_cooldowns_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}"
    )


class SocialRelationshipRow(Base):
    __tablename__ = "social_relationships"

    agent_a: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), primary_key=True
    )
    agent_b: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), primary_key=True
    )
    affinity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    interaction_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, default=RelationshipState.NEUTRAL.value
    )
    first_interaction_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_interaction_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    state_changed_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_state_change_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    relationship_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2
    )


class SocialInteractionRow(Base):
    __tablename__ = "social_interactions"

    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    initiator_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False)
    partner_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False)
    phase: Mapped[str] = mapped_column(String(24), nullable=False)
    reserved_at: Mapped[float] = mapped_column(Float, nullable=False)
    conversation_started_at: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    duration_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    rendezvous_x: Mapped[float] = mapped_column(Float, nullable=False)
    rendezvous_y: Mapped[float] = mapped_column(Float, nullable=False)
    location_id: Mapped[str | None] = mapped_column(String(40), nullable=True)


class RomanticInterestRow(Base):
    __tablename__ = "romantic_interests"
    __table_args__ = (
        Index("idx_romantic_interests_source_state", "source_agent_id", "state"),
    )

    source_agent_id: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), primary_key=True
    )
    target_agent_id: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), primary_key=True
    )
    attraction: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, default=RomanticInterestState.NONE.value
    )
    interaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_interaction_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_interaction_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_evaluated_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    state_changed_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_state_change_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    mutual_interest_started_at: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    last_mutual_transition_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    last_compatibility: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_recent_consistency: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_attraction_delta: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    romantic_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class RomanticRelationshipRow(Base):
    __tablename__ = "romantic_relationships"

    agent_a: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), primary_key=True
    )
    agent_b: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), primary_key=True
    )
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, default=RomanticRelationshipState.NONE.value
    )
    stability: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    started_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    ended_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_duration_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_interaction_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    active_interaction_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    low_stability_interactions: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    relationship_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_evaluated_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    last_transition_interaction_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    last_transition_reason: Mapped[str | None] = mapped_column(
        String(40), nullable=True
    )
    last_quality_target: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_positive_ratio: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_negative_ratio: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_interaction_gap_minutes: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    last_attraction_a_to_b: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_attraction_b_to_a: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    last_affinity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    romantic_relationship_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )


class SocialMemoryRow(Base):
    __tablename__ = "social_memories"
    __table_args__ = (
        Index("idx_social_memories_agent_timestamp", "agent_id", "world_timestamp"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), nullable=False)
    other_agent_id: Mapped[str] = mapped_column(
        ForeignKey("agents.id"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    world_timestamp: Mapped[float] = mapped_column(Float, nullable=False)
    affinity_delta: Mapped[float] = mapped_column(Float, nullable=False)
    significance: Mapped[int] = mapped_column(Integer, nullable=False)


class EventRow(Base):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    sequence: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    total_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    agent_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    location_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False)
    importance: Mapped[int] = mapped_column(Integer, nullable=False)


class EventScoringStateRow(Base):
    __tablename__ = "event_scoring_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    state_json: Mapped[str] = mapped_column(Text, nullable=False)


@dataclass(frozen=True)
class PersistedWorld:
    seed: int
    total_minutes: float
    event_sequence: int
    agents: list[AgentState]
    relationships: list[SocialRelationship]
    romantic_interests: list[RomanticInterest]
    romantic_relationships: list[RomanticRelationship]
    active_social_interactions: list[SocialInteraction]
    events: list[WorldEvent]
    event_scoring_state: EventScoringState | None


class WorldRepository:
    """Maps mutable world state to SQLite in a single transaction."""

    def __init__(
        self,
        database_url: str,
        *,
        initial_money_cents: int = 7_200,
        initial_food_units: int = 0,
        work_start_minute: int = 8 * 60,
        work_end_minute: int = 16 * 60,
        work_salary_cents: int = 1_200,
    ) -> None:
        connect_args: dict[str, Any] = {}
        if database_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
            database_path = database_url.removeprefix("sqlite:///")
            if database_path and database_path != ":memory:":
                Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        if initial_money_cents < 0 or initial_food_units < 0:
            raise ValueError("initial agent resources cannot be negative")
        if not 0 <= work_start_minute < work_end_minute <= 24 * 60:
            raise ValueError("work schedule must fit within one simulated day")
        if work_salary_cents <= 0:
            raise ValueError("work salary must be positive")
        self._initial_money_cents = initial_money_cents
        self._initial_food_units = initial_food_units
        self._work_start_minute = work_start_minute
        self._work_end_minute = work_end_minute
        self._work_salary_cents = work_salary_cents
        self._engine = create_engine(database_url, connect_args=connect_args)
        Base.metadata.create_all(self._engine)
        self._migrate_agent_state()
        self._migrate_social_relationship_state()

    def _migrate_agent_state(self) -> None:
        """Apply additive agent-state columns to existing SQLite worlds."""

        if self._engine.dialect.name != "sqlite":
            return
        columns = {column["name"] for column in inspect(self._engine).get_columns("agents")}
        additions = {
            "hunger": "FLOAT NOT NULL DEFAULT 20.0",
            "energy": "FLOAT NOT NULL DEFAULT 80.0",
            "mood": "FLOAT NOT NULL DEFAULT 0.0",
            "mood_baseline": "FLOAT NOT NULL DEFAULT 0.0",
            "mood_updated_at": "FLOAT NOT NULL DEFAULT 0.0",
            "mood_version": "INTEGER NOT NULL DEFAULT 1",
            "money_cents": (
                f"INTEGER NOT NULL DEFAULT {self._initial_money_cents}"
            ),
            "food_units": f"INTEGER NOT NULL DEFAULT {self._initial_food_units}",
            "housing_cost_cents": "INTEGER NOT NULL DEFAULT 0",
            "housing_comfort": "FLOAT NOT NULL DEFAULT 50.0",
            "basic_expense_cents": "INTEGER NOT NULL DEFAULT 0",
            "recurring_expense_period_days": "INTEGER NOT NULL DEFAULT 7",
            "economy_started_at": "FLOAT NOT NULL DEFAULT 0.0",
            "last_recurring_expense_period": "INTEGER NOT NULL DEFAULT 0",
            "total_income_cents": "INTEGER NOT NULL DEFAULT 0",
            "total_food_expense_cents": "INTEGER NOT NULL DEFAULT 0",
            "total_recurring_expense_cents": "INTEGER NOT NULL DEFAULT 0",
            "total_moving_expense_cents": "INTEGER NOT NULL DEFAULT 0",
            "missed_recurring_expense_count": "INTEGER NOT NULL DEFAULT 0",
            "financial_reserve_low": "BOOLEAN NOT NULL DEFAULT 0",
            "housing_mobility_started_at": "FLOAT NOT NULL DEFAULT 0.0",
            "last_housing_evaluation_period": "INTEGER NOT NULL DEFAULT 0",
            "housing_stable_periods": "INTEGER NOT NULL DEFAULT 0",
            "housing_pressure_periods": "INTEGER NOT NULL DEFAULT 0",
            "housing_evaluation_income_baseline_cents": (
                "INTEGER NOT NULL DEFAULT 0"
            ),
            "housing_evaluation_food_expense_baseline_cents": (
                "INTEGER NOT NULL DEFAULT 0"
            ),
            "housing_evaluation_recurring_expense_baseline_cents": (
                "INTEGER NOT NULL DEFAULT 0"
            ),
            "housing_evaluation_missed_baseline": "INTEGER NOT NULL DEFAULT 0",
            "home_change_count": "INTEGER NOT NULL DEFAULT 0",
            "last_housing_evaluation_json": "TEXT",
            "last_home_change_json": "TEXT",
            "economy_version": "INTEGER NOT NULL DEFAULT 0",
            "sociability": "INTEGER NOT NULL DEFAULT 50",
            "ambition": "INTEGER NOT NULL DEFAULT 50",
            "responsibility": "INTEGER NOT NULL DEFAULT 50",
            "impulsivity": "INTEGER NOT NULL DEFAULT 50",
            "generosity": "INTEGER NOT NULL DEFAULT 50",
            "profession": "VARCHAR(80) NOT NULL DEFAULT 'Funcionário'",
            "workplace_id": "VARCHAR(40) NOT NULL DEFAULT 'workplace'",
            "work_start_minute": (
                f"INTEGER NOT NULL DEFAULT {self._work_start_minute}"
            ),
            "work_end_minute": f"INTEGER NOT NULL DEFAULT {self._work_end_minute}",
            "salary_cents": f"INTEGER NOT NULL DEFAULT {self._work_salary_cents}",
            "employment_version": "INTEGER NOT NULL DEFAULT 1",
            "current_work_day": "INTEGER",
            "last_paid_work_day": "INTEGER NOT NULL DEFAULT 0",
            "current_action": "VARCHAR(32) NOT NULL DEFAULT 'WANDER'",
            "action_status": "VARCHAR(32) NOT NULL DEFAULT 'MOVING_TO_TARGET'",
            "action_started_at": "FLOAT NOT NULL DEFAULT 0.0",
            "action_execution_started_at": "FLOAT",
            "action_duration_minutes": "FLOAT",
            "action_progress": "FLOAT NOT NULL DEFAULT 0.0",
            "action_effect_applied": "BOOLEAN NOT NULL DEFAULT 0",
            "social_partner_id": "VARCHAR(40)",
            "social_interaction_id": "VARCHAR(120)",
            "social_cooldown_until": "FLOAT NOT NULL DEFAULT 0.0",
            "goal_id": "VARCHAR(80)",
            "goal_type": "VARCHAR(40)",
            "goal_status": "VARCHAR(20)",
            "goal_started_at": "FLOAT",
            "goal_updated_at": "FLOAT",
            "goal_minimum_duration_until": "FLOAT",
            "goal_deadline_at": "FLOAT",
            "goal_last_progress_at": "FLOAT",
            "goal_progress": "FLOAT",
            "goal_target": "FLOAT",
            "goal_tracked_agent_ids_json": "TEXT NOT NULL DEFAULT '[]'",
            "goal_ended_at": "FLOAT",
            "goal_end_reason": "VARCHAR(32)",
            "goal_version": "INTEGER NOT NULL DEFAULT 1",
            "goal_selection_count": "INTEGER NOT NULL DEFAULT 0",
            "goal_available_at": "FLOAT NOT NULL DEFAULT 0.0",
            "goal_cooldowns_json": "TEXT NOT NULL DEFAULT '{}'",
        }
        personality_columns = {trait.value for trait in PersonalityTrait}
        missing_personality_columns = sorted(personality_columns - columns)
        with self._engine.begin() as connection:
            for name, definition in additions.items():
                if name not in columns:
                    connection.exec_driver_sql(
                        f"ALTER TABLE agents ADD COLUMN {name} {definition}"
                    )
            if missing_personality_columns:
                seed = connection.exec_driver_sql(
                    "SELECT seed FROM world_state WHERE id = 1"
                ).scalar_one_or_none()
                agent_ids = [
                    row[0]
                    for row in connection.exec_driver_sql(
                        "SELECT id FROM agents ORDER BY id"
                    ).fetchall()
                ]
                if seed is not None and agent_ids:
                    personalities = generate_personalities(int(seed), agent_ids)
                    assignments = ", ".join(
                        f"{name} = ?" for name in missing_personality_columns
                    )
                    for agent_id in agent_ids:
                        profile = personalities[agent_id]
                        values = tuple(
                            getattr(profile, name)
                            for name in missing_personality_columns
                        )
                        connection.exec_driver_sql(
                            f"UPDATE agents SET {assignments} WHERE id = ?",
                            (*values, agent_id),
                        )
            connection.exec_driver_sql("PRAGMA optimize")

    def _migrate_social_relationship_state(self) -> None:
        """Add versioned formal-bond fields without rewriting legacy worlds."""

        if self._engine.dialect.name != "sqlite":
            return
        columns = {
            column["name"]
            for column in inspect(self._engine).get_columns("social_relationships")
        }
        additions = {
            "state": "VARCHAR(16) NOT NULL DEFAULT 'NEUTRAL'",
            "first_interaction_at": "FLOAT",
            "state_changed_at": "FLOAT",
            "last_state_change_interaction_id": "VARCHAR(120)",
            # Version 1 marks rows whose bond state still needs conservative
            # derivation from the bounded memories already persisted.
            "relationship_version": "INTEGER NOT NULL DEFAULT 1",
        }
        with self._engine.begin() as connection:
            for name, definition in additions.items():
                if name not in columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE social_relationships "
                        f"ADD COLUMN {name} {definition}"
                    )
            connection.exec_driver_sql("PRAGMA optimize")

    def load(self, recent_event_limit: int = 80) -> PersistedWorld | None:
        with Session(self._engine) as session:
            world = session.get(WorldStateRow, 1)
            if world is None:
                return None
            agent_rows = session.scalars(select(AgentRow).order_by(AgentRow.id)).all()
            event_rows = session.scalars(
                select(EventRow).order_by(EventRow.sequence.desc()).limit(recent_event_limit)
            ).all()
            agents = [self._agent_from_row(row) for row in agent_rows]
            agents_by_id = {agent.id: agent for agent in agents}
            memory_rows = session.scalars(
                select(SocialMemoryRow).order_by(
                    SocialMemoryRow.agent_id,
                    SocialMemoryRow.world_timestamp.desc(),
                )
            ).all()
            for row in memory_rows:
                agent = agents_by_id.get(row.agent_id)
                if agent is not None:
                    agent.social_memories.append(self._memory_from_row(row))
            relationship_rows = session.scalars(
                select(SocialRelationshipRow).order_by(
                    SocialRelationshipRow.agent_a,
                    SocialRelationshipRow.agent_b,
                )
            ).all()
            interaction_rows = session.scalars(
                select(SocialInteractionRow).order_by(SocialInteractionRow.id)
            ).all()
            romantic_rows = session.scalars(
                select(RomanticInterestRow).order_by(
                    RomanticInterestRow.source_agent_id,
                    RomanticInterestRow.target_agent_id,
                )
            ).all()
            romantic_relationship_rows = session.scalars(
                select(RomanticRelationshipRow).order_by(
                    RomanticRelationshipRow.agent_a,
                    RomanticRelationshipRow.agent_b,
                )
            ).all()
            event_scoring_row = session.get(EventScoringStateRow, 1)
            return PersistedWorld(
                seed=world.seed,
                total_minutes=world.total_minutes,
                event_sequence=world.event_sequence,
                agents=agents,
                relationships=[
                    self._relationship_from_row(row) for row in relationship_rows
                ],
                romantic_interests=[
                    self._romantic_interest_from_row(row) for row in romantic_rows
                ],
                romantic_relationships=[
                    self._romantic_relationship_from_row(row)
                    for row in romantic_relationship_rows
                ],
                active_social_interactions=[
                    self._interaction_from_row(row) for row in interaction_rows
                ],
                events=[self._event_from_row(row) for row in reversed(event_rows)],
                event_scoring_state=(
                    EventScoringState.model_validate_json(event_scoring_row.state_json)
                    if event_scoring_row is not None
                    else None
                ),
            )

    def save(
        self,
        *,
        seed: int,
        total_minutes: float,
        event_sequence: int,
        agents: Sequence[AgentState],
        new_events: Sequence[WorldEvent],
        relationships: Sequence[SocialRelationship] = (),
        romantic_interests: Sequence[RomanticInterest] = (),
        romantic_relationships: Sequence[RomanticRelationship] = (),
        active_social_interactions: Sequence[SocialInteraction] = (),
        event_scoring_state: EventScoringState | None = None,
    ) -> None:
        with Session(self._engine) as session, session.begin():
            world = session.get(WorldStateRow, 1)
            if world is None:
                world = WorldStateRow(id=1, seed=seed, total_minutes=total_minutes)
                session.add(world)
            world.seed = seed
            world.total_minutes = total_minutes
            world.event_sequence = event_sequence

            for agent in agents:
                row = session.get(AgentRow, agent.id)
                if row is None:
                    row = AgentRow(id=agent.id)
                    session.add(row)
                self._copy_agent(agent, row)

            for event in new_events:
                if session.get(EventRow, event.id) is None:
                    session.add(self._event_to_row(event))

            if event_scoring_state is not None:
                scoring_row = session.get(EventScoringStateRow, 1)
                if scoring_row is None:
                    scoring_row = EventScoringStateRow(id=1, state_json="{}")
                    session.add(scoring_row)
                scoring_row.state_json = event_scoring_state.model_dump_json()

            session.execute(delete(SocialMemoryRow))
            session.execute(delete(SocialInteractionRow))
            session.execute(delete(RomanticRelationshipRow))
            session.execute(delete(RomanticInterestRow))
            session.execute(delete(SocialRelationshipRow))
            for relationship in relationships:
                session.add(self._relationship_to_row(relationship))
            for interest in romantic_interests:
                session.add(self._romantic_interest_to_row(interest))
            self._validate_romantic_relationships(romantic_relationships)
            for romantic_relationship in romantic_relationships:
                session.add(
                    self._romantic_relationship_to_row(romantic_relationship)
                )
            for interaction in active_social_interactions:
                session.add(self._interaction_to_row(interaction))
            for agent in agents:
                for memory in agent.social_memories:
                    session.add(self._memory_to_row(agent.id, memory))

    def clear(self) -> None:
        with Session(self._engine) as session, session.begin():
            session.execute(delete(EventScoringStateRow))
            session.execute(delete(SocialMemoryRow))
            session.execute(delete(SocialInteractionRow))
            session.execute(delete(RomanticRelationshipRow))
            session.execute(delete(RomanticInterestRow))
            session.execute(delete(SocialRelationshipRow))
            session.execute(delete(EventRow))
            session.execute(delete(AgentRow))
            session.execute(delete(WorldStateRow))

    def close(self) -> None:
        self._engine.dispose()

    @staticmethod
    def _copy_agent(agent: AgentState, row: AgentRow) -> None:
        row.name = agent.name
        row.age = agent.age
        row.x = agent.x
        row.y = agent.y
        row.target_x = agent.target_x
        row.target_y = agent.target_y
        row.speed = agent.speed
        row.color = agent.color
        row.activity = agent.activity
        row.destination_id = agent.destination_id
        row.home_id = agent.home_id
        row.journey_index = agent.journey_index
        row.hunger = agent.hunger
        row.energy = agent.energy
        row.mood = agent.mood
        row.mood_baseline = agent.mood_baseline
        row.mood_updated_at = agent.mood_updated_at
        row.mood_version = agent.mood_version
        row.money_cents = agent.money_cents
        row.food_units = agent.food_units
        row.housing_cost_cents = agent.housing_cost_cents
        row.housing_comfort = agent.housing_comfort
        row.basic_expense_cents = agent.basic_expense_cents
        row.recurring_expense_period_days = agent.recurring_expense_period_days
        row.economy_started_at = agent.economy_started_at
        row.last_recurring_expense_period = agent.last_recurring_expense_period
        row.total_income_cents = agent.total_income_cents
        row.total_food_expense_cents = agent.total_food_expense_cents
        row.total_recurring_expense_cents = agent.total_recurring_expense_cents
        row.total_moving_expense_cents = agent.total_moving_expense_cents
        row.missed_recurring_expense_count = agent.missed_recurring_expense_count
        row.financial_reserve_low = agent.financial_reserve_low
        row.housing_mobility_started_at = agent.housing_mobility_started_at
        row.last_housing_evaluation_period = agent.last_housing_evaluation_period
        row.housing_stable_periods = agent.housing_stable_periods
        row.housing_pressure_periods = agent.housing_pressure_periods
        row.housing_evaluation_income_baseline_cents = (
            agent.housing_evaluation_income_baseline_cents
        )
        row.housing_evaluation_food_expense_baseline_cents = (
            agent.housing_evaluation_food_expense_baseline_cents
        )
        row.housing_evaluation_recurring_expense_baseline_cents = (
            agent.housing_evaluation_recurring_expense_baseline_cents
        )
        row.housing_evaluation_missed_baseline = (
            agent.housing_evaluation_missed_baseline
        )
        row.home_change_count = agent.home_change_count
        row.last_housing_evaluation_json = (
            agent.last_housing_evaluation.model_dump_json()
            if agent.last_housing_evaluation is not None
            else None
        )
        row.last_home_change_json = (
            agent.last_home_change.model_dump_json()
            if agent.last_home_change is not None
            else None
        )
        row.economy_version = agent.economy_version
        row.sociability = agent.personality.sociability
        row.ambition = agent.personality.ambition
        row.responsibility = agent.personality.responsibility
        row.impulsivity = agent.personality.impulsivity
        row.generosity = agent.personality.generosity
        row.profession = agent.profession
        row.workplace_id = agent.workplace_id
        row.work_start_minute = agent.work_start_minute
        row.work_end_minute = agent.work_end_minute
        row.salary_cents = agent.salary_cents
        row.employment_version = agent.employment_version
        row.current_work_day = agent.current_work_day
        row.last_paid_work_day = agent.last_paid_work_day
        row.current_action = agent.current_action.value
        row.action_status = agent.action_status.value
        row.action_started_at = agent.action_started_at
        row.action_execution_started_at = agent.action_execution_started_at
        row.action_duration_minutes = agent.action_duration_minutes
        row.action_progress = agent.action_progress
        row.action_effect_applied = agent.action_effect_applied
        row.social_partner_id = agent.social_partner_id
        row.social_interaction_id = agent.social_interaction_id
        row.social_cooldown_until = agent.social_cooldown_until
        row.goal_selection_count = agent.goal_selection_count
        row.goal_available_at = agent.goal_available_at
        row.goal_cooldowns_json = json.dumps(
            {
                goal_type.value: available_at
                for goal_type, available_at in agent.goal_cooldowns.items()
            }
        )
        goal = agent.personal_goal
        if goal is None:
            row.goal_id = None
            row.goal_type = None
            row.goal_status = None
            row.goal_started_at = None
            row.goal_updated_at = None
            row.goal_minimum_duration_until = None
            row.goal_deadline_at = None
            row.goal_last_progress_at = None
            row.goal_progress = None
            row.goal_target = None
            row.goal_tracked_agent_ids_json = "[]"
            row.goal_ended_at = None
            row.goal_end_reason = None
            row.goal_version = 1
        else:
            row.goal_id = goal.id
            row.goal_type = goal.type.value
            row.goal_status = goal.status.value
            row.goal_started_at = goal.started_at
            row.goal_updated_at = goal.updated_at
            row.goal_minimum_duration_until = goal.minimum_duration_until
            row.goal_deadline_at = goal.deadline_at
            row.goal_last_progress_at = goal.last_progress_at
            row.goal_progress = goal.progress
            row.goal_target = goal.target
            row.goal_tracked_agent_ids_json = json.dumps(goal.tracked_agent_ids)
            row.goal_ended_at = goal.ended_at
            row.goal_end_reason = (
                goal.end_reason.value if goal.end_reason is not None else None
            )
            row.goal_version = goal.version

    @staticmethod
    def _agent_from_row(row: AgentRow) -> AgentState:
        return AgentState(
            id=row.id,
            name=row.name,
            age=row.age,
            x=row.x,
            y=row.y,
            target_x=row.target_x,
            target_y=row.target_y,
            speed=row.speed,
            color=row.color,
            activity=row.activity,
            destination_id=row.destination_id,
            home_id=row.home_id,
            journey_index=row.journey_index,
            hunger=row.hunger,
            energy=row.energy,
            mood=row.mood,
            mood_baseline=row.mood_baseline,
            mood_updated_at=row.mood_updated_at,
            mood_version=row.mood_version,
            money_cents=row.money_cents,
            food_units=row.food_units,
            housing_cost_cents=row.housing_cost_cents,
            housing_comfort=row.housing_comfort,
            basic_expense_cents=row.basic_expense_cents,
            recurring_expense_period_days=row.recurring_expense_period_days,
            economy_started_at=row.economy_started_at,
            last_recurring_expense_period=row.last_recurring_expense_period,
            total_income_cents=row.total_income_cents,
            total_food_expense_cents=row.total_food_expense_cents,
            total_recurring_expense_cents=row.total_recurring_expense_cents,
            total_moving_expense_cents=row.total_moving_expense_cents,
            missed_recurring_expense_count=row.missed_recurring_expense_count,
            financial_reserve_low=row.financial_reserve_low,
            housing_mobility_started_at=row.housing_mobility_started_at,
            last_housing_evaluation_period=row.last_housing_evaluation_period,
            housing_stable_periods=row.housing_stable_periods,
            housing_pressure_periods=row.housing_pressure_periods,
            housing_evaluation_income_baseline_cents=(
                row.housing_evaluation_income_baseline_cents
            ),
            housing_evaluation_food_expense_baseline_cents=(
                row.housing_evaluation_food_expense_baseline_cents
            ),
            housing_evaluation_recurring_expense_baseline_cents=(
                row.housing_evaluation_recurring_expense_baseline_cents
            ),
            housing_evaluation_missed_baseline=(
                row.housing_evaluation_missed_baseline
            ),
            home_change_count=row.home_change_count,
            last_housing_evaluation=(
                HousingEvaluation.model_validate_json(
                    row.last_housing_evaluation_json
                )
                if row.last_housing_evaluation_json is not None
                else None
            ),
            last_home_change=(
                HousingEvaluation.model_validate_json(row.last_home_change_json)
                if row.last_home_change_json is not None
                else None
            ),
            economy_version=row.economy_version,
            personality=Personality(
                sociability=row.sociability,
                ambition=row.ambition,
                responsibility=row.responsibility,
                impulsivity=row.impulsivity,
                generosity=row.generosity,
            ),
            profession=row.profession,
            workplace_id=row.workplace_id,
            work_start_minute=row.work_start_minute,
            work_end_minute=row.work_end_minute,
            salary_cents=row.salary_cents,
            employment_version=row.employment_version,
            current_work_day=row.current_work_day,
            last_paid_work_day=row.last_paid_work_day,
            current_action=ActionType(row.current_action),
            action_status=ActionStatus(row.action_status),
            action_started_at=row.action_started_at,
            action_execution_started_at=row.action_execution_started_at,
            action_duration_minutes=row.action_duration_minutes,
            action_progress=row.action_progress,
            action_effect_applied=row.action_effect_applied,
            social_partner_id=row.social_partner_id,
            social_interaction_id=row.social_interaction_id,
            social_cooldown_until=row.social_cooldown_until,
            personal_goal=WorldRepository._goal_from_row(row),
            goal_selection_count=row.goal_selection_count,
            goal_available_at=row.goal_available_at,
            goal_cooldowns={
                PersonalGoalType(goal_type): float(available_at)
                for goal_type, available_at in json.loads(
                    row.goal_cooldowns_json
                ).items()
            },
        )

    @staticmethod
    def _goal_from_row(row: AgentRow) -> PersonalGoal | None:
        if row.goal_id is None:
            return None
        if (
            row.goal_type is None
            or row.goal_status is None
            or row.goal_started_at is None
            or row.goal_updated_at is None
            or row.goal_minimum_duration_until is None
            or row.goal_deadline_at is None
            or row.goal_last_progress_at is None
            or row.goal_progress is None
            or row.goal_target is None
        ):
            raise ValueError(f"persisted goal {row.goal_id} is incomplete")
        return PersonalGoal(
            id=row.goal_id,
            type=PersonalGoalType(str(row.goal_type)),
            status=PersonalGoalStatus(str(row.goal_status)),
            started_at=float(row.goal_started_at),
            updated_at=float(row.goal_updated_at),
            minimum_duration_until=float(row.goal_minimum_duration_until),
            deadline_at=float(row.goal_deadline_at),
            last_progress_at=float(row.goal_last_progress_at),
            progress=float(row.goal_progress),
            target=float(row.goal_target),
            tracked_agent_ids=[
                str(agent_id)
                for agent_id in json.loads(row.goal_tracked_agent_ids_json)
            ],
            ended_at=row.goal_ended_at,
            end_reason=(
                PersonalGoalEndReason(row.goal_end_reason)
                if row.goal_end_reason is not None
                else None
            ),
            version=row.goal_version,
        )

    @staticmethod
    def _relationship_to_row(
        relationship: SocialRelationship,
    ) -> SocialRelationshipRow:
        return SocialRelationshipRow(
            agent_a=relationship.agent_a,
            agent_b=relationship.agent_b,
            affinity=relationship.affinity,
            interaction_count=relationship.interaction_count,
            state=relationship.state.value,
            first_interaction_at=relationship.first_interaction_at,
            last_interaction_at=relationship.last_interaction_at,
            last_interaction_id=relationship.last_interaction_id,
            state_changed_at=relationship.state_changed_at,
            last_state_change_interaction_id=(
                relationship.last_state_change_interaction_id
            ),
            relationship_version=relationship.relationship_version,
        )

    @staticmethod
    def _relationship_from_row(
        row: SocialRelationshipRow,
    ) -> SocialRelationship:
        return SocialRelationship(
            agent_a=row.agent_a,
            agent_b=row.agent_b,
            affinity=row.affinity,
            interaction_count=row.interaction_count,
            state=RelationshipState(row.state),
            first_interaction_at=row.first_interaction_at,
            last_interaction_at=row.last_interaction_at,
            last_interaction_id=row.last_interaction_id,
            state_changed_at=row.state_changed_at,
            last_state_change_interaction_id=row.last_state_change_interaction_id,
            relationship_version=row.relationship_version,
        )

    @staticmethod
    def _romantic_interest_to_row(
        interest: RomanticInterest,
    ) -> RomanticInterestRow:
        return RomanticInterestRow(
            source_agent_id=interest.source_agent_id,
            target_agent_id=interest.target_agent_id,
            attraction=interest.attraction,
            state=interest.state.value,
            interaction_count=interest.interaction_count,
            first_interaction_at=interest.first_interaction_at,
            last_interaction_at=interest.last_interaction_at,
            last_evaluated_interaction_id=interest.last_evaluated_interaction_id,
            state_changed_at=interest.state_changed_at,
            last_state_change_interaction_id=(
                interest.last_state_change_interaction_id
            ),
            mutual_interest_started_at=interest.mutual_interest_started_at,
            last_mutual_transition_interaction_id=(
                interest.last_mutual_transition_interaction_id
            ),
            last_compatibility=interest.last_compatibility,
            last_recent_consistency=interest.last_recent_consistency,
            last_attraction_delta=interest.last_attraction_delta,
            romantic_version=interest.romantic_version,
        )

    @staticmethod
    def _romantic_interest_from_row(
        row: RomanticInterestRow,
    ) -> RomanticInterest:
        return RomanticInterest(
            source_agent_id=row.source_agent_id,
            target_agent_id=row.target_agent_id,
            attraction=row.attraction,
            state=RomanticInterestState(row.state),
            interaction_count=row.interaction_count,
            first_interaction_at=row.first_interaction_at,
            last_interaction_at=row.last_interaction_at,
            last_evaluated_interaction_id=row.last_evaluated_interaction_id,
            state_changed_at=row.state_changed_at,
            last_state_change_interaction_id=(
                row.last_state_change_interaction_id
            ),
            mutual_interest_started_at=row.mutual_interest_started_at,
            last_mutual_transition_interaction_id=(
                row.last_mutual_transition_interaction_id
            ),
            last_compatibility=row.last_compatibility,
            last_recent_consistency=row.last_recent_consistency,
            last_attraction_delta=row.last_attraction_delta,
            romantic_version=row.romantic_version,
        )

    @staticmethod
    def _validate_romantic_relationships(
        relationships: Sequence[RomanticRelationship],
    ) -> None:
        claimed: set[str] = set()
        pair_keys: set[tuple[str, str]] = set()
        for relationship in relationships:
            key = (relationship.agent_a, relationship.agent_b)
            if key in pair_keys:
                raise ValueError("duplicate romantic relationship pair")
            pair_keys.add(key)
            if relationship.state != RomanticRelationshipState.DATING:
                continue
            participants = {relationship.agent_a, relationship.agent_b}
            if participants & claimed:
                raise ValueError("an agent cannot have multiple active relationships")
            claimed.update(participants)

    @staticmethod
    def _romantic_relationship_to_row(
        relationship: RomanticRelationship,
    ) -> RomanticRelationshipRow:
        return RomanticRelationshipRow(
            agent_a=relationship.agent_a,
            agent_b=relationship.agent_b,
            state=relationship.state.value,
            stability=relationship.stability,
            started_at=relationship.started_at,
            ended_at=relationship.ended_at,
            last_duration_minutes=relationship.last_duration_minutes,
            last_interaction_at=relationship.last_interaction_at,
            active_interaction_count=relationship.active_interaction_count,
            low_stability_interactions=relationship.low_stability_interactions,
            relationship_count=relationship.relationship_count,
            last_evaluated_interaction_id=(
                relationship.last_evaluated_interaction_id
            ),
            last_transition_interaction_id=(
                relationship.last_transition_interaction_id
            ),
            last_transition_reason=(
                relationship.last_transition_reason.value
                if relationship.last_transition_reason is not None
                else None
            ),
            last_quality_target=relationship.last_quality_target,
            last_positive_ratio=relationship.last_positive_ratio,
            last_negative_ratio=relationship.last_negative_ratio,
            last_interaction_gap_minutes=(
                relationship.last_interaction_gap_minutes
            ),
            last_attraction_a_to_b=relationship.last_attraction_a_to_b,
            last_attraction_b_to_a=relationship.last_attraction_b_to_a,
            last_affinity=relationship.last_affinity,
            romantic_relationship_version=(
                relationship.romantic_relationship_version
            ),
        )

    @staticmethod
    def _romantic_relationship_from_row(
        row: RomanticRelationshipRow,
    ) -> RomanticRelationship:
        return RomanticRelationship(
            agent_a=row.agent_a,
            agent_b=row.agent_b,
            state=RomanticRelationshipState(row.state),
            stability=row.stability,
            started_at=row.started_at,
            ended_at=row.ended_at,
            last_duration_minutes=row.last_duration_minutes,
            last_interaction_at=row.last_interaction_at,
            active_interaction_count=row.active_interaction_count,
            low_stability_interactions=row.low_stability_interactions,
            relationship_count=row.relationship_count,
            last_evaluated_interaction_id=row.last_evaluated_interaction_id,
            last_transition_interaction_id=row.last_transition_interaction_id,
            last_transition_reason=(
                RomanticRelationshipTransitionReason(row.last_transition_reason)
                if row.last_transition_reason is not None
                else None
            ),
            last_quality_target=row.last_quality_target,
            last_positive_ratio=row.last_positive_ratio,
            last_negative_ratio=row.last_negative_ratio,
            last_interaction_gap_minutes=row.last_interaction_gap_minutes,
            last_attraction_a_to_b=row.last_attraction_a_to_b,
            last_attraction_b_to_a=row.last_attraction_b_to_a,
            last_affinity=row.last_affinity,
            romantic_relationship_version=row.romantic_relationship_version,
        )

    @staticmethod
    def _interaction_to_row(
        interaction: SocialInteraction,
    ) -> SocialInteractionRow:
        return SocialInteractionRow(
            id=interaction.id,
            initiator_id=interaction.initiator_id,
            partner_id=interaction.partner_id,
            phase=interaction.phase.value,
            reserved_at=interaction.reserved_at,
            conversation_started_at=interaction.conversation_started_at,
            duration_minutes=interaction.duration_minutes,
            rendezvous_x=interaction.rendezvous_x,
            rendezvous_y=interaction.rendezvous_y,
            location_id=interaction.location_id,
        )

    @staticmethod
    def _interaction_from_row(row: SocialInteractionRow) -> SocialInteraction:
        return SocialInteraction(
            id=row.id,
            initiator_id=row.initiator_id,
            partner_id=row.partner_id,
            phase=SocialInteractionPhase(row.phase),
            reserved_at=row.reserved_at,
            conversation_started_at=row.conversation_started_at,
            duration_minutes=row.duration_minutes,
            rendezvous_x=row.rendezvous_x,
            rendezvous_y=row.rendezvous_y,
            location_id=row.location_id,
        )

    @staticmethod
    def _memory_to_row(agent_id: str, memory: SocialMemory) -> SocialMemoryRow:
        return SocialMemoryRow(
            id=memory.id,
            agent_id=agent_id,
            other_agent_id=memory.other_agent_id,
            event_type=memory.event_type.value,
            world_timestamp=memory.world_timestamp,
            affinity_delta=memory.affinity_delta,
            significance=memory.significance,
        )

    @staticmethod
    def _memory_from_row(row: SocialMemoryRow) -> SocialMemory:
        return SocialMemory(
            id=row.id,
            other_agent_id=row.other_agent_id,
            event_type=SocialMemoryType(row.event_type),
            world_timestamp=row.world_timestamp,
            affinity_delta=row.affinity_delta,
            significance=row.significance,
        )

    @staticmethod
    def _event_to_row(event: WorldEvent) -> EventRow:
        return EventRow(
            id=event.id,
            sequence=event.sequence,
            type=event.type.value,
            total_minutes=event.world_time.total_minutes,
            agent_ids_json=json.dumps(event.agent_ids),
            location_id=event.location_id,
            metadata_json=json.dumps(event.metadata, ensure_ascii=False),
            importance=event.importance,
        )

    @staticmethod
    def _event_from_row(row: EventRow) -> WorldEvent:
        total_minutes = row.total_minutes
        whole_minutes = int(total_minutes)
        minute_of_day = whole_minutes % (24 * 60)
        return WorldEvent(
            id=row.id,
            sequence=row.sequence,
            type=EventType(row.type),
            world_time=WorldTime(
                day=whole_minutes // (24 * 60) + 1,
                hour=minute_of_day // 60,
                minute=minute_of_day % 60,
                total_minutes=total_minutes,
            ),
            agent_ids=json.loads(row.agent_ids_json),
            location_id=row.location_id,
            metadata=json.loads(row.metadata_json),
            importance=row.importance,
        )
