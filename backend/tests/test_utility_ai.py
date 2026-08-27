from pathlib import Path

import pytest

from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import (
    DecisionContext,
    UtilityDecisionEngine,
    available_evaluation,
    consideration,
)
from ai_aquarium.domain import (
    ActionDecisionEvaluation,
    ActionType,
    AgentState,
    DecisionUnavailableReason,
    WorldTime,
)
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


def make_agent(
    *,
    hunger: float = 20,
    energy: float = 80,
    money_cents: int = 7_200,
    food_units: int = 1,
) -> AgentState:
    return AgentState(
        id="utility-agent",
        name="Utilidade",
        age=30,
        x=100,
        y=100,
        target_x=200,
        target_y=200,
        speed=25,
        color="#fff",
        activity="Passeando",
        home_id="home-1",
        hunger=hunger,
        energy=energy,
        money_cents=money_cents,
        food_units=food_units,
    )


def context(
    *,
    hour: int = 12,
    food_available: bool = True,
    can_afford_food: bool = True,
    work_available: bool = False,
    work_urgency: float = 0,
) -> DecisionContext:
    total_minutes = 24 * 60 + hour * 60
    return DecisionContext(
        world_time=WorldTime(
            day=2,
            hour=hour,
            minute=0,
            total_minutes=total_minutes,
        ),
        food_available=food_available,
        can_afford_food=can_afford_food,
        work_available=work_available,
        work_urgency=work_urgency,
        food_package_price_cents=3_600,
    )


def evaluation_by_action(
    evaluation_actions: list[ActionDecisionEvaluation], action: ActionType
) -> ActionDecisionEvaluation:
    return next(item for item in evaluation_actions if item.action == action)


def test_evaluation_has_all_candidates_and_normalized_scores() -> None:
    evaluation = UtilityDecisionEngine().evaluate(make_agent(), context())

    assert {item.action for item in evaluation.actions} == set(ActionType)
    for action in evaluation.actions:
        if action.available:
            assert action.score is not None
            assert 0 <= action.score <= 1
            assert len(action.considerations) >= 2
            assert all(0 <= item.score <= 1 for item in action.considerations)
            assert all(item.weight > 0 for item in action.considerations)
        else:
            assert action.score is None
            assert action.unavailable_reason is not None


def test_impossible_actions_are_explicit_and_never_selected() -> None:
    evaluation = UtilityDecisionEngine().evaluate(
        make_agent(hunger=95, money_cents=0, food_units=0),
        context(food_available=False, can_afford_food=False),
    )

    eat = evaluation_by_action(evaluation.actions, ActionType.EAT)
    buy = evaluation_by_action(evaluation.actions, ActionType.BUY_FOOD)
    work = evaluation_by_action(evaluation.actions, ActionType.WORK)
    assert eat.unavailable_reason == DecisionUnavailableReason.NO_FOOD
    assert buy.unavailable_reason == DecisionUnavailableReason.INSUFFICIENT_FUNDS
    assert work.unavailable_reason == DecisionUnavailableReason.OUTSIDE_WORK_WINDOW
    assert evaluation.chosen_action not in {
        ActionType.EAT,
        ActionType.BUY_FOOD,
        ActionType.WORK,
    }


@pytest.mark.parametrize(
    ("resident", "decision_context", "expected"),
    [
        (make_agent(hunger=95, energy=85), context(), ActionType.EAT),
        (
            make_agent(hunger=95, energy=85, food_units=0),
            context(food_available=False),
            ActionType.BUY_FOOD,
        ),
        (make_agent(hunger=20, energy=5), context(), ActionType.SLEEP),
        (make_agent(hunger=20, energy=40), context(), ActionType.REST),
        (
            make_agent(hunger=20, energy=90, money_cents=0, food_units=0),
            context(
                hour=7,
                food_available=False,
                can_afford_food=False,
                work_available=True,
                work_urgency=0.8,
            ),
            ActionType.WORK,
        ),
        (make_agent(hunger=10, energy=95), context(), ActionType.WANDER),
    ],
)
def test_controlled_states_select_expected_action(
    resident: AgentState,
    decision_context: DecisionContext,
    expected: ActionType,
) -> None:
    assert UtilityDecisionEngine().select(resident, decision_context) == expected


def test_same_state_is_deterministic_and_evaluation_is_pure() -> None:
    resident = make_agent(hunger=73, energy=58)
    state_before = resident.model_dump(mode="json")
    engine = UtilityDecisionEngine()

    first = engine.evaluate(resident, context(hour=23))
    second = engine.evaluate(resident, context(hour=23))

    assert first == second
    assert resident.model_dump(mode="json") == state_before


def test_ties_use_stable_candidate_order() -> None:
    class FixedCandidate:
        def __init__(self, action: ActionType) -> None:
            self.action = action

        def evaluate(
            self,
            agent: AgentState,
            decision_context: DecisionContext,
            parameters: object,
        ) -> ActionDecisionEvaluation:
            return available_evaluation(
                self.action, [consideration("fixed", 0.5, 1)]
            )

    engine = UtilityDecisionEngine()
    engine.candidates = tuple(
        FixedCandidate(action)
        for action in (
            ActionType.REST,
            ActionType.EAT,
            ActionType.SLEEP,
            ActionType.BUY_FOOD,
            ActionType.WORK,
            ActionType.WANDER,
            ActionType.SOCIALIZE,
        )
    )

    assert engine.select(make_agent(), context()) == ActionType.REST


@pytest.mark.asyncio
async def test_timed_action_keeps_decision_commitment_until_completion(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'commitment.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    resident = engine.agents[0]
    resident.hunger = 95
    resident.energy = 90
    resident.food_units = 1

    started = await engine.step(0.2)
    decision = started.agents[0].last_decision
    continued = await engine.step(1)

    assert decision is not None
    assert decision.chosen_action == ActionType.EAT
    assert continued.agents[0].current_action == ActionType.EAT
    assert continued.agents[0].last_decision == decision
    await engine.stop()


@pytest.mark.asyncio
async def test_decision_debug_state_is_transient_across_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'transient.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    engine.agents[0].hunger = 95
    engine.agents[0].food_units = 1
    await engine.step(0.2)
    assert engine.agents[0].last_decision is not None
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))

    assert resumed.agents[0].last_decision is None
    assert resumed.agents[0].current_action == ActionType.EAT
    await resumed.stop()
