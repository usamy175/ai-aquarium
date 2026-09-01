import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ai_aquarium.domain import (
    AgentState,
    RelationshipState,
    RomanticInterest,
    RomanticInterestState,
    SocialMemory,
    SocialMemoryType,
    SocialRelationship,
)

ROMANTIC_VERSION = 1


@dataclass(frozen=True)
class RomanticParameters:
    adult_age: int = 18
    recent_memory_limit: int = 6
    attraction_learning_rate: float = 0.14
    attraction_delta_limit: float = 4.0
    interpretation_noise_limit: float = 0.5
    interest_formation_attraction: float = 27.0
    interest_release_attraction: float = 18.0
    interest_minimum_interactions: int = 8
    interest_minimum_age_minutes: float = 14 * 24 * 60.0
    interest_positive_memories: int = 3
    interest_positive_ratio: float = 0.60
    interest_minimum_duration_minutes: float = 7 * 24 * 60.0
    release_negative_memories: int = 2
    release_negative_ratio: float = 0.50


@dataclass(frozen=True)
class RomanticPreferenceProfile:
    """Seeded trait ideals; future preference types can implement this boundary."""

    sociability: float
    ambition: float
    responsibility: float
    impulsivity: float
    generosity: float
    weights: tuple[float, float, float, float, float]


@dataclass(frozen=True)
class RomanticEvidence:
    observation_count: int
    positive_count: int
    neutral_count: int
    negative_count: int
    positive_ratio: float
    negative_ratio: float
    net_affinity_delta: float
    history_quality: float


@dataclass(frozen=True)
class RomanticStateTransition:
    source_agent_id: str
    target_agent_id: str
    previous_state: RomanticInterestState
    current_state: RomanticInterestState
    changed_at: float
    interaction_id: str


@dataclass(frozen=True)
class MutualRomanticTransition:
    agent_a: str
    agent_b: str
    formed: bool
    changed_at: float
    interaction_id: str


@dataclass(frozen=True)
class DirectionalAttractionUpdate:
    source_agent_id: str
    target_agent_id: str
    attraction_before: float
    attraction_delta: float
    attraction_after: float
    compatibility: float
    recent_consistency: float
    desired_attraction: float
    state_before: RomanticInterestState
    state_after: RomanticInterestState
    transition: RomanticStateTransition | None


@dataclass(frozen=True)
class RomanticOutcome:
    applied: bool
    interaction_id: str
    directional_updates: tuple[DirectionalAttractionUpdate, ...]
    mutual_transition: MutualRomanticTransition | None


def _stable_unit(value: str) -> float:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    integer = int.from_bytes(digest[:8], byteorder="big")
    return integer / (2**64 - 1)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def directional_key(source_agent_id: str, target_agent_id: str) -> tuple[str, str]:
    if source_agent_id == target_agent_id:
        raise ValueError("romantic interest requires two distinct agents")
    return source_agent_id, target_agent_id


def romantic_preference_profile(seed: int, source_agent_id: str) -> RomanticPreferenceProfile:
    trait_names = (
        "sociability",
        "ambition",
        "responsibility",
        "impulsivity",
        "generosity",
    )
    ideals = [
        25.0 + 50.0 * _stable_unit(f"{seed}:romantic-ideal:{source_agent_id}:{trait}")
        for trait in trait_names
    ]
    raw_weights = [
        0.8 + 0.4 * _stable_unit(f"{seed}:romantic-weight:{source_agent_id}:{trait}")
        for trait in trait_names
    ]
    total_weight = sum(raw_weights)
    weights = tuple(value / total_weight for value in raw_weights)
    return RomanticPreferenceProfile(
        sociability=ideals[0],
        ambition=ideals[1],
        responsibility=ideals[2],
        impulsivity=ideals[3],
        generosity=ideals[4],
        weights=weights,  # type: ignore[arg-type]
    )


def romantic_compatibility(seed: int, source: AgentState, target: AgentState) -> float:
    """Return a bounded directional predisposition, not an attraction decision."""

    preference = romantic_preference_profile(seed, source.id)
    ideals = (
        preference.sociability,
        preference.ambition,
        preference.responsibility,
        preference.impulsivity,
        preference.generosity,
    )
    values = (
        target.personality.sociability,
        target.personality.ambition,
        target.personality.responsibility,
        target.personality.impulsivity,
        target.personality.generosity,
    )
    weighted_fit = sum(
        weight * _clamp(1.0 - abs(value - ideal) / 75.0)
        for weight, value, ideal in zip(preference.weights, values, ideals, strict=True)
    )
    return round(_clamp((weighted_fit - 0.35) / 0.65), 4)


class RomanticSystem:
    """Owns gradual directional attraction derived from completed social history."""

    def __init__(
        self,
        seed: int,
        *,
        interests: Iterable[RomanticInterest] = (),
        parameters: RomanticParameters | None = None,
    ) -> None:
        self.seed = seed
        self.parameters = parameters or RomanticParameters()
        self.interests = {
            directional_key(item.source_agent_id, item.target_agent_id): (
                item.model_copy(deep=True)
            )
            for item in interests
        }

    def interest_between(
        self, source_agent_id: str, target_agent_id: str
    ) -> RomanticInterest:
        key = directional_key(source_agent_id, target_agent_id)
        existing = self.interests.get(key)
        if existing is not None:
            return existing
        return RomanticInterest(
            source_agent_id=source_agent_id,
            target_agent_id=target_agent_id,
        )

    def snapshots(self) -> list[RomanticInterest]:
        return [
            interest.model_copy(deep=True)
            for _, interest in sorted(self.interests.items())
        ]

    def interested_targets(self, source_agent_id: str) -> set[str]:
        return {
            target_id
            for (source_id, target_id), interest in self.interests.items()
            if source_id == source_agent_id
            and interest.state == RomanticInterestState.INTERESTED
        }

    def record_conversation(
        self,
        first: AgentState,
        second: AgentState,
        relationship: SocialRelationship,
        *,
        interaction_id: str,
        world_minutes: float,
        mood_component: float,
    ) -> RomanticOutcome:
        ordered_agents = tuple(sorted((first, second), key=lambda agent: agent.id))
        if any(agent.age < self.parameters.adult_age for agent in ordered_agents):
            return RomanticOutcome(False, interaction_id, (), None)

        records = (
            self.interest_between(ordered_agents[0].id, ordered_agents[1].id),
            self.interest_between(ordered_agents[1].id, ordered_agents[0].id),
        )
        if all(
            record.last_evaluated_interaction_id == interaction_id
            for record in records
        ):
            return RomanticOutcome(False, interaction_id, (), None)

        was_mutual = all(
            record.state == RomanticInterestState.INTERESTED for record in records
        )
        updates: list[DirectionalAttractionUpdate] = []
        for source, target, record in (
            (ordered_agents[0], ordered_agents[1], records[0]),
            (ordered_agents[1], ordered_agents[0], records[1]),
        ):
            update = self._update_direction(
                source,
                target,
                record,
                relationship,
                interaction_id=interaction_id,
                world_minutes=world_minutes,
                mood_component=mood_component,
            )
            updates.append(update)
            self.interests[directional_key(source.id, target.id)] = record

        is_mutual = all(
            record.state == RomanticInterestState.INTERESTED for record in records
        )
        mutual_transition: MutualRomanticTransition | None = None
        if is_mutual != was_mutual:
            for record in records:
                record.mutual_interest_started_at = world_minutes if is_mutual else None
                record.last_mutual_transition_interaction_id = interaction_id
            mutual_transition = MutualRomanticTransition(
                agent_a=ordered_agents[0].id,
                agent_b=ordered_agents[1].id,
                formed=is_mutual,
                changed_at=world_minutes,
                interaction_id=interaction_id,
            )
        return RomanticOutcome(
            applied=True,
            interaction_id=interaction_id,
            directional_updates=tuple(updates),
            mutual_transition=mutual_transition,
        )

    def _update_direction(
        self,
        source: AgentState,
        target: AgentState,
        interest: RomanticInterest,
        relationship: SocialRelationship,
        *,
        interaction_id: str,
        world_minutes: float,
        mood_component: float,
    ) -> DirectionalAttractionUpdate:
        state_before = interest.state
        attraction_before = interest.attraction
        if interest.last_evaluated_interaction_id == interaction_id:
            return DirectionalAttractionUpdate(
                source_agent_id=source.id,
                target_agent_id=target.id,
                attraction_before=attraction_before,
                attraction_delta=0.0,
                attraction_after=attraction_before,
                compatibility=interest.last_compatibility,
                recent_consistency=interest.last_recent_consistency,
                desired_attraction=attraction_before,
                state_before=state_before,
                state_after=state_before,
                transition=None,
            )

        first_at = interest.first_interaction_at
        if first_at is None:
            first_at = world_minutes
            interest.first_interaction_at = world_minutes
        interaction_count = interest.interaction_count + 1
        evidence = self._evidence(source.social_memories, target.id)
        compatibility = romantic_compatibility(self.seed, source, target)
        relationship_age = max(0.0, world_minutes - first_at)
        maturity = min(
            1.0,
            interaction_count / self.parameters.interest_minimum_interactions,
            relationship_age / self.parameters.interest_minimum_age_minutes,
        )
        affinity_component = _clamp((relationship.affinity + 15.0) / 65.0)
        bond_component = (
            0.05
            if relationship.state == RelationshipState.FRIEND
            else (-0.32 if relationship.state == RelationshipState.RIVAL else 0.0)
        )
        emotional_context = _clamp(mood_component / 0.35, -1.0, 1.0) * 0.03
        historical_score = (
            affinity_component * 0.46
            + compatibility * 0.24
            + evidence.history_quality * 0.20
            + bond_component
            + emotional_context
        )
        desired_attraction = (
            100.0 * _clamp(historical_score) * (0.15 + 0.85 * maturity)
        )
        interpretation = (
            _stable_unit(
                f"{self.seed}:romantic-experience:{source.id}:{target.id}:{interaction_id}"
            )
            * 2.0
            - 1.0
        ) * self.parameters.interpretation_noise_limit
        raw_delta = (
            (desired_attraction - attraction_before)
            * self.parameters.attraction_learning_rate
            + interpretation
        )
        bounded_delta = _clamp(
            raw_delta,
            -self.parameters.attraction_delta_limit,
            self.parameters.attraction_delta_limit,
        )
        attraction_after = _clamp(attraction_before + bounded_delta, 0.0, 100.0)
        actual_delta = round(attraction_after - attraction_before, 2)
        interest.attraction = round(attraction_after, 2)
        interest.interaction_count = interaction_count
        interest.last_interaction_at = world_minutes
        interest.last_evaluated_interaction_id = interaction_id
        interest.last_compatibility = compatibility
        interest.last_recent_consistency = round(evidence.positive_ratio, 4)
        interest.last_attraction_delta = actual_delta
        interest.romantic_version = ROMANTIC_VERSION

        state_after = self._next_state(
            interest,
            relationship,
            evidence,
            world_minutes=world_minutes,
        )
        transition: RomanticStateTransition | None = None
        if state_after != state_before:
            interest.state = state_after
            interest.state_changed_at = world_minutes
            interest.last_state_change_interaction_id = interaction_id
            transition = RomanticStateTransition(
                source_agent_id=source.id,
                target_agent_id=target.id,
                previous_state=state_before,
                current_state=state_after,
                changed_at=world_minutes,
                interaction_id=interaction_id,
            )
        return DirectionalAttractionUpdate(
            source_agent_id=source.id,
            target_agent_id=target.id,
            attraction_before=round(attraction_before, 2),
            attraction_delta=actual_delta,
            attraction_after=interest.attraction,
            compatibility=compatibility,
            recent_consistency=interest.last_recent_consistency,
            desired_attraction=round(desired_attraction, 2),
            state_before=state_before,
            state_after=interest.state,
            transition=transition,
        )

    def _next_state(
        self,
        interest: RomanticInterest,
        relationship: SocialRelationship,
        evidence: RomanticEvidence,
        *,
        world_minutes: float,
    ) -> RomanticInterestState:
        first_at = interest.first_interaction_at
        if first_at is None:
            return RomanticInterestState.NONE
        if interest.state == RomanticInterestState.NONE:
            if relationship.state == RelationshipState.RIVAL:
                return RomanticInterestState.NONE
            if (
                interest.attraction >= self.parameters.interest_formation_attraction
                and interest.interaction_count
                >= self.parameters.interest_minimum_interactions
                and world_minutes - first_at
                >= self.parameters.interest_minimum_age_minutes
                and evidence.positive_count
                >= self.parameters.interest_positive_memories
                and evidence.positive_ratio >= self.parameters.interest_positive_ratio
            ):
                return RomanticInterestState.INTERESTED
            return RomanticInterestState.NONE

        state_changed_at = interest.state_changed_at
        if state_changed_at is None:
            return RomanticInterestState.INTERESTED
        old_enough = (
            world_minutes - state_changed_at
            >= self.parameters.interest_minimum_duration_minutes
        )
        contrary_history = (
            evidence.negative_count >= self.parameters.release_negative_memories
            and evidence.negative_ratio >= self.parameters.release_negative_ratio
        )
        if (
            old_enough
            and interest.attraction <= self.parameters.interest_release_attraction
            and (contrary_history or relationship.state == RelationshipState.RIVAL)
        ):
            return RomanticInterestState.NONE
        return RomanticInterestState.INTERESTED

    def _evidence(
        self, memories: Sequence[SocialMemory], target_agent_id: str
    ) -> RomanticEvidence:
        recent = sorted(
            (
                memory
                for memory in memories
                if memory.other_agent_id == target_agent_id
                and memory.event_type == SocialMemoryType.CONVERSATION
            ),
            key=lambda memory: (memory.world_timestamp, memory.id),
            reverse=True,
        )[: self.parameters.recent_memory_limit]
        deltas = [memory.affinity_delta for memory in recent]
        count = len(deltas)
        positive = sum(delta > 0 for delta in deltas)
        negative = sum(delta < 0 for delta in deltas)
        neutral = count - positive - negative
        positive_ratio = positive / count if count else 0.0
        negative_ratio = negative / count if count else 0.0
        balance = (positive - negative) / count if count else 0.0
        mean_delta = sum(deltas) / (count * 4.0) if count else 0.0
        history_quality = _clamp(0.5 + 0.35 * balance + 0.15 * mean_delta)
        return RomanticEvidence(
            observation_count=count,
            positive_count=positive,
            neutral_count=neutral,
            negative_count=negative,
            positive_ratio=round(positive_ratio, 4),
            negative_ratio=round(negative_ratio, 4),
            net_affinity_delta=round(sum(deltas), 2),
            history_quality=round(history_quality, 4),
        )
