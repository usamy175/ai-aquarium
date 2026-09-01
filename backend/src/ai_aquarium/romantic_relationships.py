from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ai_aquarium.domain import (
    AgentState,
    RelationshipState,
    RomanticInterest,
    RomanticInterestState,
    RomanticRelationship,
    RomanticRelationshipState,
    RomanticRelationshipTransitionReason,
    SocialMemory,
    SocialMemoryType,
    SocialRelationship,
)
from ai_aquarium.social import pair_key

ROMANTIC_RELATIONSHIP_VERSION = 1


@dataclass(frozen=True)
class RomanticRelationshipParameters:
    recent_memory_limit: int = 8
    formation_minimum_mutual_minutes: float = 14 * 24 * 60.0
    formation_minimum_attraction: float = 35.0
    formation_minimum_interactions: int = 14
    formation_minimum_affinity: float = 5.0
    formation_positive_memories: int = 4
    formation_positive_ratio: float = 2 / 3
    stability_learning_rate: float = 0.22
    stability_delta_limit: float = 6.0
    low_quality_target: float = 42.0
    release_stability: float = 32.0
    release_low_interactions: int = 3
    minimum_relationship_duration_minutes: float = 21 * 24 * 60.0
    release_negative_memories: int = 3
    release_negative_ratio: float = 0.50
    prolonged_disconnection_minutes: float = 21 * 24 * 60.0


@dataclass(frozen=True)
class RomanticRelationshipEvidence:
    observation_count: int
    positive_count: int
    neutral_count: int
    negative_count: int
    positive_ratio: float
    negative_ratio: float
    net_affinity_delta: float
    history_quality: float


@dataclass(frozen=True)
class RomanticRelationshipTransition:
    previous_state: RomanticRelationshipState
    current_state: RomanticRelationshipState
    changed_at: float
    interaction_id: str
    reason: RomanticRelationshipTransitionReason
    attraction_a_to_b: float
    attraction_b_to_a: float
    affinity: float
    mutual_interest_duration_minutes: float | None
    relationship_duration_minutes: float | None
    stability_before: float
    stability_after: float
    quality_target: float
    evidence: RomanticRelationshipEvidence


@dataclass(frozen=True)
class RomanticRelationshipOutcome:
    applied: bool
    relationship: RomanticRelationship
    transition: RomanticRelationshipTransition | None


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


class RomanticRelationshipSystem:
    """Owns exclusive symmetric DATING state over directional interest."""

    def __init__(
        self,
        *,
        relationships: Iterable[RomanticRelationship] = (),
        parameters: RomanticRelationshipParameters | None = None,
    ) -> None:
        self.parameters = parameters or RomanticRelationshipParameters()
        self.relationships = {
            pair_key(item.agent_a, item.agent_b): item.model_copy(deep=True)
            for item in relationships
        }
        self.validate_active_exclusivity()

    def relationship_between(
        self, first_agent_id: str, second_agent_id: str
    ) -> RomanticRelationship:
        key = pair_key(first_agent_id, second_agent_id)
        existing = self.relationships.get(key)
        if existing is not None:
            return existing
        return RomanticRelationship(agent_a=key[0], agent_b=key[1])

    def snapshots(self) -> list[RomanticRelationship]:
        self.validate_active_exclusivity()
        return [
            relationship.model_copy(deep=True)
            for _, relationship in sorted(self.relationships.items())
        ]

    def active_partner(self, agent_id: str) -> str | None:
        for relationship in self.relationships.values():
            if relationship.state != RomanticRelationshipState.DATING:
                continue
            if relationship.agent_a == agent_id:
                return relationship.agent_b
            if relationship.agent_b == agent_id:
                return relationship.agent_a
        return None

    def validate_active_exclusivity(self) -> None:
        claimed: dict[str, str] = {}
        for relationship in self.relationships.values():
            if relationship.state != RomanticRelationshipState.DATING:
                continue
            pair_label = f"{relationship.agent_a}:{relationship.agent_b}"
            for agent_id in (relationship.agent_a, relationship.agent_b):
                previous = claimed.get(agent_id)
                if previous is not None:
                    raise ValueError(
                        "an agent cannot have multiple active romantic relationships: "
                        f"{agent_id} belongs to {previous} and {pair_label}"
                    )
                claimed[agent_id] = pair_label

    def record_conversation(
        self,
        first: AgentState,
        second: AgentState,
        social_relationship: SocialRelationship,
        first_interest: RomanticInterest,
        second_interest: RomanticInterest,
        *,
        interaction_id: str,
        world_minutes: float,
        mood_component: float,
    ) -> RomanticRelationshipOutcome:
        ordered_agents = tuple(sorted((first, second), key=lambda agent: agent.id))
        interests_by_direction = {
            (first_interest.source_agent_id, first_interest.target_agent_id): (
                first_interest
            ),
            (second_interest.source_agent_id, second_interest.target_agent_id): (
                second_interest
            ),
        }
        interest_a_to_b = interests_by_direction[
            (ordered_agents[0].id, ordered_agents[1].id)
        ]
        interest_b_to_a = interests_by_direction[
            (ordered_agents[1].id, ordered_agents[0].id)
        ]
        relationship = self.relationship_between(
            ordered_agents[0].id, ordered_agents[1].id
        )
        if relationship.last_evaluated_interaction_id == interaction_id:
            return RomanticRelationshipOutcome(
                applied=False,
                relationship=relationship.model_copy(deep=True),
                transition=None,
            )

        evidence = self._evidence(ordered_agents[0], ordered_agents[1])
        previous_interaction_at = relationship.last_interaction_at
        interaction_gap = (
            world_minutes - previous_interaction_at
            if previous_interaction_at is not None
            else None
        )
        quality_target = self._quality_target(
            social_relationship,
            interest_a_to_b,
            interest_b_to_a,
            evidence,
            interaction_gap_minutes=interaction_gap,
            mood_component=mood_component,
        )
        stability_before = relationship.stability
        relationship.last_evaluated_interaction_id = interaction_id
        relationship.last_interaction_at = world_minutes
        relationship.last_quality_target = quality_target
        relationship.last_positive_ratio = evidence.positive_ratio
        relationship.last_negative_ratio = evidence.negative_ratio
        relationship.last_interaction_gap_minutes = interaction_gap
        relationship.last_attraction_a_to_b = interest_a_to_b.attraction
        relationship.last_attraction_b_to_a = interest_b_to_a.attraction
        relationship.last_affinity = social_relationship.affinity
        relationship.romantic_relationship_version = ROMANTIC_RELATIONSHIP_VERSION

        transition: RomanticRelationshipTransition | None = None
        mutual_duration = self._mutual_interest_duration(
            interest_a_to_b,
            interest_b_to_a,
            world_minutes,
        )
        if relationship.state == RomanticRelationshipState.NONE:
            if self._can_form(
                relationship,
                social_relationship,
                interest_a_to_b,
                interest_b_to_a,
                evidence,
                mutual_duration,
            ):
                relationship.state = RomanticRelationshipState.DATING
                relationship.stability = round(max(60.0, quality_target), 2)
                relationship.started_at = world_minutes
                relationship.active_interaction_count = 1
                relationship.low_stability_interactions = 0
                relationship.relationship_count += 1
                relationship.last_transition_interaction_id = interaction_id
                relationship.last_transition_reason = (
                    RomanticRelationshipTransitionReason.CONSISTENT_MUTUAL_HISTORY
                )
                transition = self._transition(
                    relationship,
                    previous_state=RomanticRelationshipState.NONE,
                    changed_at=world_minutes,
                    interaction_id=interaction_id,
                    reason=(
                        RomanticRelationshipTransitionReason.CONSISTENT_MUTUAL_HISTORY
                    ),
                    stability_before=stability_before,
                    quality_target=quality_target,
                    evidence=evidence,
                    mutual_duration=mutual_duration,
                    relationship_duration=None,
                )
        else:
            relationship.active_interaction_count += 1
            requested_delta = (
                (quality_target - relationship.stability)
                * self.parameters.stability_learning_rate
            )
            bounded_delta = _clamp(
                requested_delta,
                -self.parameters.stability_delta_limit,
                self.parameters.stability_delta_limit,
            )
            relationship.stability = round(
                _clamp(relationship.stability + bounded_delta, 0.0, 100.0),
                2,
            )
            if self._is_low_quality(
                social_relationship,
                interest_a_to_b,
                interest_b_to_a,
                evidence,
                quality_target,
                interaction_gap,
            ):
                relationship.low_stability_interactions += 1
            else:
                relationship.low_stability_interactions = max(
                    0, relationship.low_stability_interactions - 1
                )
            end_reason = self._end_reason(
                relationship,
                social_relationship,
                interest_a_to_b,
                interest_b_to_a,
                evidence,
                interaction_gap,
                world_minutes,
            )
            if end_reason is not None:
                started_at = relationship.started_at
                duration = (
                    world_minutes - started_at if started_at is not None else None
                )
                relationship.state = RomanticRelationshipState.NONE
                relationship.ended_at = world_minutes
                relationship.last_duration_minutes = duration
                relationship.last_transition_interaction_id = interaction_id
                relationship.last_transition_reason = end_reason
                transition = self._transition(
                    relationship,
                    previous_state=RomanticRelationshipState.DATING,
                    changed_at=world_minutes,
                    interaction_id=interaction_id,
                    reason=end_reason,
                    stability_before=stability_before,
                    quality_target=quality_target,
                    evidence=evidence,
                    mutual_duration=mutual_duration,
                    relationship_duration=duration,
                )

        self.relationships[pair_key(first.id, second.id)] = relationship
        self.validate_active_exclusivity()
        return RomanticRelationshipOutcome(
            applied=True,
            relationship=relationship.model_copy(deep=True),
            transition=transition,
        )

    def _can_form(
        self,
        relationship: RomanticRelationship,
        social_relationship: SocialRelationship,
        interest_a_to_b: RomanticInterest,
        interest_b_to_a: RomanticInterest,
        evidence: RomanticRelationshipEvidence,
        mutual_duration: float | None,
    ) -> bool:
        if mutual_duration is None:
            return False
        if (
            relationship.last_transition_interaction_id
            == relationship.last_evaluated_interaction_id
        ):
            return False
        if social_relationship.state == RelationshipState.RIVAL:
            return False
        if self.active_partner(relationship.agent_a) is not None:
            return False
        if self.active_partner(relationship.agent_b) is not None:
            return False
        return (
            mutual_duration >= self.parameters.formation_minimum_mutual_minutes
            and interest_a_to_b.attraction
            >= self.parameters.formation_minimum_attraction
            and interest_b_to_a.attraction
            >= self.parameters.formation_minimum_attraction
            and social_relationship.interaction_count
            >= self.parameters.formation_minimum_interactions
            and social_relationship.affinity
            >= self.parameters.formation_minimum_affinity
            and evidence.positive_count
            >= self.parameters.formation_positive_memories
            and evidence.positive_ratio >= self.parameters.formation_positive_ratio
        )

    def _end_reason(
        self,
        relationship: RomanticRelationship,
        social_relationship: SocialRelationship,
        interest_a_to_b: RomanticInterest,
        interest_b_to_a: RomanticInterest,
        evidence: RomanticRelationshipEvidence,
        interaction_gap: float | None,
        world_minutes: float,
    ) -> RomanticRelationshipTransitionReason | None:
        started_at = relationship.started_at
        if started_at is None:
            return None
        if (
            world_minutes - started_at
            < self.parameters.minimum_relationship_duration_minutes
        ):
            return None
        if relationship.stability > self.parameters.release_stability:
            return None
        if (
            relationship.low_stability_interactions
            < self.parameters.release_low_interactions
        ):
            return None
        if social_relationship.state == RelationshipState.RIVAL:
            return RomanticRelationshipTransitionReason.RIVALRY
        mutual_lost = (
            interest_a_to_b.state != RomanticInterestState.INTERESTED
            or interest_b_to_a.state != RomanticInterestState.INTERESTED
            or min(interest_a_to_b.attraction, interest_b_to_a.attraction)
            <= 18.0
        )
        if mutual_lost:
            return RomanticRelationshipTransitionReason.MUTUAL_INTEREST_LOST
        if (
            evidence.negative_count >= self.parameters.release_negative_memories
            and evidence.negative_ratio >= self.parameters.release_negative_ratio
        ):
            return RomanticRelationshipTransitionReason.PERSISTENT_NEGATIVE_HISTORY
        if (
            interaction_gap is not None
            and interaction_gap >= self.parameters.prolonged_disconnection_minutes
        ):
            return RomanticRelationshipTransitionReason.PROLONGED_DISCONNECTION
        if relationship.last_quality_target <= self.parameters.low_quality_target:
            return RomanticRelationshipTransitionReason.COMBINED_DETERIORATION
        return None

    def _is_low_quality(
        self,
        social_relationship: SocialRelationship,
        interest_a_to_b: RomanticInterest,
        interest_b_to_a: RomanticInterest,
        evidence: RomanticRelationshipEvidence,
        quality_target: float,
        interaction_gap: float | None,
    ) -> bool:
        return (
            quality_target <= self.parameters.low_quality_target
            or interest_a_to_b.state != RomanticInterestState.INTERESTED
            or interest_b_to_a.state != RomanticInterestState.INTERESTED
            or evidence.negative_ratio >= self.parameters.release_negative_ratio
            or social_relationship.state == RelationshipState.RIVAL
            or (
                interaction_gap is not None
                and interaction_gap
                >= self.parameters.prolonged_disconnection_minutes
            )
        )

    def _quality_target(
        self,
        social_relationship: SocialRelationship,
        interest_a_to_b: RomanticInterest,
        interest_b_to_a: RomanticInterest,
        evidence: RomanticRelationshipEvidence,
        *,
        interaction_gap_minutes: float | None,
        mood_component: float,
    ) -> float:
        minimum_attraction = min(
            interest_a_to_b.attraction, interest_b_to_a.attraction
        ) / 100.0
        mean_attraction = (
            interest_a_to_b.attraction + interest_b_to_a.attraction
        ) / 200.0
        affinity_component = _clamp((social_relationship.affinity + 20.0) / 70.0)
        frequency_component = self._frequency_component(interaction_gap_minutes)
        mood_context = 0.5 + 0.5 * _clamp(mood_component / 0.35, -1.0, 1.0)
        quality = 100.0 * (
            minimum_attraction * 0.30
            + mean_attraction * 0.15
            + affinity_component * 0.20
            + evidence.history_quality * 0.25
            + frequency_component * 0.07
            + mood_context * 0.03
        )
        return round(_clamp(quality, 0.0, 100.0), 2)

    def _frequency_component(self, interaction_gap_minutes: float | None) -> float:
        if interaction_gap_minutes is None:
            return 0.7
        three_days = 3 * 24 * 60.0
        if interaction_gap_minutes <= three_days:
            return 1.0
        limit = self.parameters.prolonged_disconnection_minutes
        return _clamp(1.0 - (interaction_gap_minutes - three_days) / limit)

    @staticmethod
    def _mutual_interest_duration(
        interest_a_to_b: RomanticInterest,
        interest_b_to_a: RomanticInterest,
        world_minutes: float,
    ) -> float | None:
        if (
            interest_a_to_b.state != RomanticInterestState.INTERESTED
            or interest_b_to_a.state != RomanticInterestState.INTERESTED
        ):
            return None
        first_started = interest_a_to_b.mutual_interest_started_at
        second_started = interest_b_to_a.mutual_interest_started_at
        if first_started is None or second_started is None:
            return None
        return max(0.0, world_minutes - max(first_started, second_started))

    def _evidence(
        self, first: AgentState, second: AgentState
    ) -> RomanticRelationshipEvidence:
        ordered = sorted((first, second), key=lambda agent: agent.id)
        memories_by_agent = [
            [
                memory
                for memory in agent.social_memories
                if memory.other_agent_id == other.id
                and memory.event_type == SocialMemoryType.CONVERSATION
            ]
            for agent, other in ((ordered[0], ordered[1]), (ordered[1], ordered[0]))
        ]
        source: Sequence[SocialMemory] = max(
            memories_by_agent,
            key=len,
        )
        recent = sorted(
            source,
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
        return RomanticRelationshipEvidence(
            observation_count=count,
            positive_count=positive,
            neutral_count=neutral,
            negative_count=negative,
            positive_ratio=round(positive_ratio, 4),
            negative_ratio=round(negative_ratio, 4),
            net_affinity_delta=round(sum(deltas), 2),
            history_quality=round(history_quality, 4),
        )

    @staticmethod
    def _transition(
        relationship: RomanticRelationship,
        *,
        previous_state: RomanticRelationshipState,
        changed_at: float,
        interaction_id: str,
        reason: RomanticRelationshipTransitionReason,
        stability_before: float,
        quality_target: float,
        evidence: RomanticRelationshipEvidence,
        mutual_duration: float | None,
        relationship_duration: float | None,
    ) -> RomanticRelationshipTransition:
        return RomanticRelationshipTransition(
            previous_state=previous_state,
            current_state=relationship.state,
            changed_at=changed_at,
            interaction_id=interaction_id,
            reason=reason,
            attraction_a_to_b=relationship.last_attraction_a_to_b,
            attraction_b_to_a=relationship.last_attraction_b_to_a,
            affinity=relationship.last_affinity,
            mutual_interest_duration_minutes=mutual_duration,
            relationship_duration_minutes=relationship_duration,
            stability_before=round(stability_before, 2),
            stability_after=relationship.stability,
            quality_target=quality_target,
            evidence=evidence,
        )
