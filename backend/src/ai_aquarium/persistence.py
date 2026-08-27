import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import Boolean, Float, Integer, String, Text, create_engine, delete, inspect, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventType,
    Personality,
    PersonalityTrait,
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
    money_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=7_200)
    food_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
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


@dataclass(frozen=True)
class PersistedWorld:
    seed: int
    total_minutes: float
    event_sequence: int
    agents: list[AgentState]
    events: list[WorldEvent]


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

    def _migrate_agent_state(self) -> None:
        """Apply additive agent-state columns to existing SQLite worlds."""

        if self._engine.dialect.name != "sqlite":
            return
        columns = {column["name"] for column in inspect(self._engine).get_columns("agents")}
        additions = {
            "hunger": "FLOAT NOT NULL DEFAULT 20.0",
            "energy": "FLOAT NOT NULL DEFAULT 80.0",
            "money_cents": (
                f"INTEGER NOT NULL DEFAULT {self._initial_money_cents}"
            ),
            "food_units": f"INTEGER NOT NULL DEFAULT {self._initial_food_units}",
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
            "current_work_day": "INTEGER",
            "last_paid_work_day": "INTEGER NOT NULL DEFAULT 0",
            "current_action": "VARCHAR(32) NOT NULL DEFAULT 'WANDER'",
            "action_status": "VARCHAR(32) NOT NULL DEFAULT 'MOVING_TO_TARGET'",
            "action_started_at": "FLOAT NOT NULL DEFAULT 0.0",
            "action_execution_started_at": "FLOAT",
            "action_duration_minutes": "FLOAT",
            "action_progress": "FLOAT NOT NULL DEFAULT 0.0",
            "action_effect_applied": "BOOLEAN NOT NULL DEFAULT 0",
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

    def load(self, recent_event_limit: int = 80) -> PersistedWorld | None:
        with Session(self._engine) as session:
            world = session.get(WorldStateRow, 1)
            if world is None:
                return None
            agent_rows = session.scalars(select(AgentRow).order_by(AgentRow.id)).all()
            event_rows = session.scalars(
                select(EventRow).order_by(EventRow.sequence.desc()).limit(recent_event_limit)
            ).all()
            return PersistedWorld(
                seed=world.seed,
                total_minutes=world.total_minutes,
                event_sequence=world.event_sequence,
                agents=[self._agent_from_row(row) for row in agent_rows],
                events=[self._event_from_row(row) for row in reversed(event_rows)],
            )

    def save(
        self,
        *,
        seed: int,
        total_minutes: float,
        event_sequence: int,
        agents: Sequence[AgentState],
        new_events: Sequence[WorldEvent],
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

    def clear(self) -> None:
        with Session(self._engine) as session, session.begin():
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
        row.money_cents = agent.money_cents
        row.food_units = agent.food_units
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
        row.current_work_day = agent.current_work_day
        row.last_paid_work_day = agent.last_paid_work_day
        row.current_action = agent.current_action.value
        row.action_status = agent.action_status.value
        row.action_started_at = agent.action_started_at
        row.action_execution_started_at = agent.action_execution_started_at
        row.action_duration_minutes = agent.action_duration_minutes
        row.action_progress = agent.action_progress
        row.action_effect_applied = agent.action_effect_applied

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
            money_cents=row.money_cents,
            food_units=row.food_units,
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
            current_work_day=row.current_work_day,
            last_paid_work_day=row.last_paid_work_day,
            current_action=ActionType(row.current_action),
            action_status=ActionStatus(row.action_status),
            action_started_at=row.action_started_at,
            action_execution_started_at=row.action_execution_started_at,
            action_duration_minutes=row.action_duration_minutes,
            action_progress=row.action_progress,
            action_effect_applied=row.action_effect_applied,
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
