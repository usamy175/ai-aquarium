import sqlite3
from pathlib import Path

from ai_aquarium.clock import WorldClock
from ai_aquarium.config import Settings
from ai_aquarium.domain import EventType, RelationshipState, SocialRelationship
from ai_aquarium.employment import EMPLOYMENT_VERSION, generate_employment
from ai_aquarium.event_scoring import EventScoringSystem
from ai_aquarium.events import EventFactory
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.personality import generate_personalities
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.world import create_agents, create_locations


def test_repository_round_trip(tmp_path: Path) -> None:
    repository = WorldRepository(f"sqlite:///{(tmp_path / 'round-trip.db').as_posix()}")
    locations = create_locations()
    agents = create_agents(42, locations)
    agents[0].money_cents = 4_321
    agents[0].food_units = 2
    agents[0].mood = -36.5
    agents[0].mood_updated_at = 300
    agents[0].profession = "Artesão"
    agents[0].salary_cents = 1_500
    agents[0].last_paid_work_day = 3
    agents[0].housing_cost_cents = 650
    agents[0].housing_comfort = 72
    agents[0].basic_expense_cents = 250
    agents[0].economy_started_at = 360
    agents[0].last_recurring_expense_period = 2
    agents[0].total_income_cents = 12_000
    agents[0].total_food_expense_cents = 3_600
    agents[0].total_recurring_expense_cents = 1_800
    agents[0].missed_recurring_expense_count = 1
    agents[0].financial_reserve_low = True
    agents[0].economy_version = 1
    event = EventFactory().create(
        EventType.WORLD_STARTED,
        WorldClock().snapshot(),
        metadata={"message": "Aquário iniciado"},
        importance=55,
    )

    repository.save(
        seed=42,
        total_minutes=365,
        event_sequence=1,
        agents=agents,
        new_events=[event],
    )
    loaded = repository.load()

    assert loaded is not None
    assert loaded.seed == 42
    assert loaded.total_minutes == 365
    assert loaded.agents[0] == agents[0]
    assert loaded.events == [event]


def test_repository_round_trip_preserves_event_scoring_state(tmp_path: Path) -> None:
    repository = WorldRepository(f"sqlite:///{(tmp_path / 'scoring.db').as_posix()}")
    agents = create_agents(42, create_locations())
    factory = EventFactory()
    scorer = EventScoringSystem()
    interest = factory.create(
        EventType.ROMANTIC_INTEREST_FORMED,
        WorldClock(1_000).snapshot(),
        agent_ids=[agents[0].id, agents[1].id],
        metadata={"attraction_after": 31.0},
    )
    scorer.score(interest)

    repository.save(
        seed=42,
        total_minutes=1_000,
        event_sequence=factory.sequence,
        agents=agents,
        new_events=[interest],
        event_scoring_state=scorer.state(),
    )
    loaded = repository.load()

    assert loaded is not None
    assert loaded.event_scoring_state == scorer.state()
    restored = EventScoringSystem(loaded.event_scoring_state)
    mutual = factory.create(
        EventType.MUTUAL_ROMANTIC_INTEREST_FORMED,
        WorldClock(2_000).snapshot(),
        agent_ids=[agents[1].id, agents[0].id],
    )
    scored = restored.score(mutual)
    assert scored.components.continuity > 0
    assert scored.story_thread_id == f"romance:{agents[0].id}:{agents[1].id}"


def test_repository_round_trip_preserves_formal_relationship_state(
    tmp_path: Path,
) -> None:
    repository = WorldRepository(f"sqlite:///{(tmp_path / 'bonds.db').as_posix()}")
    agents = create_agents(42, create_locations())
    relationship = SocialRelationship(
        agent_a=agents[0].id,
        agent_b=agents[1].id,
        affinity=14.5,
        interaction_count=8,
        state=RelationshipState.FRIEND,
        first_interaction_at=1_000,
        last_interaction_at=12_000,
        last_interaction_id="social-8",
        state_changed_at=11_500,
        last_state_change_interaction_id="social-7",
    )

    repository.save(
        seed=42,
        total_minutes=12_000,
        event_sequence=0,
        agents=agents,
        new_events=[],
        relationships=[relationship],
    )
    loaded = repository.load()

    assert loaded is not None
    assert loaded.relationships == [relationship]


def test_repository_migrates_legacy_social_relationship_table(tmp_path: Path) -> None:
    database_path = tmp_path / "legacy-social.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE social_relationships (
            agent_a VARCHAR(40) NOT NULL,
            agent_b VARCHAR(40) NOT NULL,
            affinity FLOAT NOT NULL DEFAULT 0.0,
            interaction_count INTEGER NOT NULL DEFAULT 0,
            last_interaction_at FLOAT,
            last_interaction_id VARCHAR(120),
            PRIMARY KEY (agent_a, agent_b)
        )
        """
    )
    connection.execute(
        """
        INSERT INTO social_relationships VALUES (
            'agent-01', 'agent-02', 12.0, 7, 9000.0, 'legacy-social-7'
        )
        """
    )
    connection.commit()
    connection.close()

    repository = WorldRepository(f"sqlite:///{database_path.as_posix()}")
    repository.close()

    migrated = sqlite3.connect(database_path)
    columns = {
        row[1] for row in migrated.execute("PRAGMA table_info(social_relationships)")
    }
    state = migrated.execute(
        """
        SELECT state, first_interaction_at, state_changed_at,
               last_state_change_interaction_id, relationship_version
        FROM social_relationships
        """
    ).fetchone()
    migrated.close()

    assert {
        "state",
        "first_interaction_at",
        "state_changed_at",
        "last_state_change_interaction_id",
        "relationship_version",
    }.issubset(columns)
    assert state == ("NEUTRAL", None, None, None, 1)


def test_repository_migrates_milestone_one_agent_table(tmp_path: Path) -> None:
    database_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE agents (
            id VARCHAR(40) PRIMARY KEY,
            name VARCHAR(80) NOT NULL,
            age INTEGER NOT NULL,
            x FLOAT NOT NULL,
            y FLOAT NOT NULL,
            target_x FLOAT NOT NULL,
            target_y FLOAT NOT NULL,
            speed FLOAT NOT NULL,
            color VARCHAR(16) NOT NULL,
            activity VARCHAR(160) NOT NULL,
            destination_id VARCHAR(40),
            home_id VARCHAR(40) NOT NULL,
            journey_index INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    connection.commit()
    connection.close()

    WorldRepository(f"sqlite:///{database_path.as_posix()}")

    migrated = sqlite3.connect(database_path)
    columns = {row[1] for row in migrated.execute("PRAGMA table_info(agents)")}
    tables = {
        row[0]
        for row in migrated.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    migrated.close()
    assert "event_scoring_state" in tables
    assert {
        "hunger",
        "energy",
        "mood",
        "mood_baseline",
        "mood_updated_at",
        "mood_version",
        "goal_id",
        "goal_type",
        "goal_status",
        "goal_progress",
        "goal_target",
        "goal_selection_count",
        "goal_available_at",
        "goal_cooldowns_json",
        "money_cents",
        "food_units",
        "housing_cost_cents",
        "housing_comfort",
        "basic_expense_cents",
        "recurring_expense_period_days",
        "economy_started_at",
        "last_recurring_expense_period",
        "total_income_cents",
        "total_food_expense_cents",
        "total_recurring_expense_cents",
        "total_moving_expense_cents",
        "missed_recurring_expense_count",
        "financial_reserve_low",
        "housing_mobility_started_at",
        "last_housing_evaluation_period",
        "housing_stable_periods",
        "housing_pressure_periods",
        "housing_evaluation_income_baseline_cents",
        "housing_evaluation_food_expense_baseline_cents",
        "housing_evaluation_recurring_expense_baseline_cents",
        "housing_evaluation_missed_baseline",
        "home_change_count",
        "last_housing_evaluation_json",
        "last_home_change_json",
        "economy_version",
        "profession",
        "workplace_id",
        "work_start_minute",
        "work_end_minute",
        "salary_cents",
        "employment_version",
        "current_work_day",
        "last_paid_work_day",
        "current_action",
        "action_status",
        "action_started_at",
        "action_execution_started_at",
        "action_duration_minutes",
        "action_progress",
        "action_effect_applied",
        "sociability",
        "ambition",
        "responsibility",
        "impulsivity",
        "generosity",
    }.issubset(columns)


def test_legacy_resource_defaults_are_configurable(tmp_path: Path) -> None:
    database_path = tmp_path / "legacy-resources.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE agents (
            id VARCHAR(40) PRIMARY KEY,
            name VARCHAR(80) NOT NULL,
            age INTEGER NOT NULL,
            x FLOAT NOT NULL,
            y FLOAT NOT NULL,
            target_x FLOAT NOT NULL,
            target_y FLOAT NOT NULL,
            speed FLOAT NOT NULL,
            color VARCHAR(16) NOT NULL,
            activity VARCHAR(160) NOT NULL,
            destination_id VARCHAR(40),
            home_id VARCHAR(40) NOT NULL,
            journey_index INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    connection.execute(
        """
        INSERT INTO agents VALUES (
            'legacy', 'Legacy', 30, 1, 1, 1, 1, 25, '#fff', 'Parado', NULL,
            'home-1', 0
        )
        """
    )
    connection.commit()
    connection.close()

    repository = WorldRepository(
        f"sqlite:///{database_path.as_posix()}",
        initial_money_cents=8_765,
        initial_food_units=2,
        work_start_minute=9 * 60,
        work_end_minute=17 * 60,
        work_salary_cents=1_800,
    )
    repository.close()

    migrated = sqlite3.connect(database_path)
    resources = migrated.execute(
        """
        SELECT money_cents, food_units, work_start_minute, work_end_minute,
               salary_cents, last_paid_work_day
        FROM agents WHERE id = 'legacy'
        """
    ).fetchone()
    migrated.close()
    assert resources == (8_765, 2, 9 * 60, 17 * 60, 1_800, 0)


def test_legacy_agents_receive_seeded_personalities_on_migration(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "legacy-personality.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE world_state (
            id INTEGER PRIMARY KEY,
            seed INTEGER NOT NULL,
            total_minutes FLOAT NOT NULL,
            event_sequence INTEGER NOT NULL
        )
        """
    )
    connection.execute("INSERT INTO world_state VALUES (1, 77, 0, 0)")
    connection.execute(
        """
        CREATE TABLE agents (
            id VARCHAR(40) PRIMARY KEY,
            name VARCHAR(80) NOT NULL,
            age INTEGER NOT NULL,
            x FLOAT NOT NULL,
            y FLOAT NOT NULL,
            target_x FLOAT NOT NULL,
            target_y FLOAT NOT NULL,
            speed FLOAT NOT NULL,
            color VARCHAR(16) NOT NULL,
            activity VARCHAR(160) NOT NULL,
            destination_id VARCHAR(40),
            home_id VARCHAR(40) NOT NULL,
            journey_index INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    for agent_id in ["agent-03", "agent-01", "agent-02"]:
        connection.execute(
            """
            INSERT INTO agents VALUES (?, ?, 30, 1, 1, 1, 1, 25, '#fff',
                                       'Parado', NULL, 'home-1', 0)
            """,
            (agent_id, agent_id),
        )
    connection.commit()
    connection.close()

    repository = WorldRepository(f"sqlite:///{database_path.as_posix()}")
    repository.close()

    migrated = sqlite3.connect(database_path)
    rows = migrated.execute(
        """
        SELECT id, sociability, ambition, responsibility, impulsivity, generosity
        FROM agents ORDER BY id
        """
    ).fetchall()
    migrated.close()
    expected = generate_personalities(77, [row[0] for row in rows])
    assert rows == [
        (
            agent_id,
            expected[agent_id].sociability,
            expected[agent_id].ambition,
            expected[agent_id].responsibility,
            expected[agent_id].impulsivity,
            expected[agent_id].generosity,
        )
        for agent_id, *_ in rows
    ]

    engine = SimulationEngine(
        Settings(database_url=f"sqlite:///{database_path.as_posix()}"),
        WorldRepository(f"sqlite:///{database_path.as_posix()}"),
    )
    jobs = generate_employment(77, [agent.id for agent in engine.agents])
    assert all(agent.employment_version == EMPLOYMENT_VERSION for agent in engine.agents)
    assert all(
        (
            agent.profession,
            agent.workplace_id,
            agent.work_start_minute,
            agent.work_end_minute,
            agent.salary_cents,
        )
        == (
            jobs[agent.id].profession,
            jobs[agent.id].workplace_id,
            jobs[agent.id].work_start_minute,
            jobs[agent.id].work_end_minute,
            jobs[agent.id].salary_cents,
        )
        for agent in engine.agents
    )
    assert engine.agents[0].personality == expected[engine.agents[0].id]
    engine.repository.close()
