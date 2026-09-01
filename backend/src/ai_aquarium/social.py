import hashlib
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    RelationshipState,
    SocialInteraction,
    SocialInteractionPhase,
    SocialMemory,
    SocialMemoryType,
    SocialRelationship,
)

COMPATIBILITY_NEUTRAL_BASELINE = 0.342
RELATIONSHIP_VERSION = 2


@dataclass(frozen=True)
class SocialParameters:
    perception_radius: float = 220.0
    conversation_distance: float = 20.0
    conversation_duration_minutes: float = 30.0
    general_cooldown_minutes: float = 180.0
    pair_cooldown_minutes: float = 12 * 60.0
    memory_limit: int = 12
    available_hour_start: int = 6
    available_hour_end: int = 22
    partner_hunger_limit: float = 75.0
    partner_energy_limit: float = 30.0
    affinity_delta_limit: float = 4.0
    friend_formation_affinity: float = 10.0
    rival_formation_affinity: float = -10.0
    bond_minimum_interactions: int = 6
    bond_minimum_age_minutes: float = 7 * 24 * 60.0
    bond_recent_memory_limit: int = 6
    bond_minimum_directional_memories: int = 3
    bond_consistency_ratio: float = 2 / 3
    bond_minimum_recent_net_delta: float = 1.5
    friend_release_affinity: float = 4.0
    rival_release_affinity: float = -4.0
    bond_minimum_duration_minutes: float = 2 * 24 * 60.0
    bond_release_opposing_memories: int = 2
    bond_release_consistency_ratio: float = 0.5
    bond_release_net_delta: float = 0.75
    friend_partner_bonus: float = 0.06
    rival_partner_penalty: float = 0.04
    romantic_partner_bonus: float = 0.04
    dating_partner_bonus: float = 0.075


@dataclass(frozen=True)
class SocialOpportunity:
    target_agent_id: str
    score: float
    distance_score: float
    affinity_score: float
    novelty_score: float
    relationship_state: RelationshipState
    bond_modifier: float
    romantic_modifier: float


@dataclass(frozen=True)
class BondEvidence:
    observation_count: int
    positive_count: int
    neutral_count: int
    negative_count: int
    net_affinity_delta: float
    earliest_at: float | None
    latest_at: float | None


@dataclass(frozen=True)
class RelationshipTransition:
    previous_state: RelationshipState
    current_state: RelationshipState
    changed_at: float
    interaction_id: str
    evidence: BondEvidence
    previous_state_changed_at: float | None


@dataclass(frozen=True)
class SocialOutcome:
    applied: bool
    interaction: SocialInteraction
    affinity_before: float
    affinity_delta: float
    affinity_after: float
    compatibility: float
    mood_component: float
    significance: int
    relationship_state_before: RelationshipState
    relationship_state_after: RelationshipState
    transition: RelationshipTransition | None


def _stable_unit(value: str) -> float:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    integer = int.from_bytes(digest[:8], byteorder="big")
    return integer / (2**64 - 1)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def pair_key(first_id: str, second_id: str) -> tuple[str, str]:
    if first_id == second_id:
        raise ValueError("a social relationship requires two distinct agents")
    return tuple(sorted((first_id, second_id)))  # type: ignore[return-value]


def _similarity(first: int, second: int, tolerance: float) -> float:
    return _clamp(1.0 - abs(first - second) / tolerance, -1.0, 1.0)


def social_compatibility(first: AgentState, second: AgentState) -> float:
    """Return compatibility relative to a typical generated personality pair."""

    social_rhythm = _similarity(
        first.personality.sociability, second.personality.sociability, 38
    )
    responsibility_fit = _similarity(
        first.personality.responsibility,
        second.personality.responsibility,
        42,
    )
    ambition_fit = _similarity(
        first.personality.ambition, second.personality.ambition, 40
    )
    impulsivity_difference = abs(
        first.personality.impulsivity - second.personality.impulsivity
    )
    spontaneity_balance = _clamp(
        1.0 - abs(impulsivity_difference - 24) / 34,
        -1.0,
        1.0,
    )
    generosity_tone = (
        (first.personality.generosity + second.personality.generosity) / 2 - 50
    ) / 50
    raw_compatibility = (
        0.30 * social_rhythm
        + 0.20 * responsibility_fit
        + 0.15 * ambition_fit
        + 0.20 * spontaneity_balance
        + 0.15 * generosity_tone
    )
    return _clamp(
        raw_compatibility - COMPATIBILITY_NEUTRAL_BASELINE,
        -1.0,
        1.0,
    )


class SocialSystem:
    """Owns symmetric relationships and coordinated two-agent interactions."""

    def __init__(
        self,
        seed: int,
        *,
        relationships: Iterable[SocialRelationship] = (),
        active_interactions: Iterable[SocialInteraction] = (),
        parameters: SocialParameters | None = None,
    ) -> None:
        self.seed = seed
        self.parameters = parameters or SocialParameters()
        self.relationships = {
            pair_key(item.agent_a, item.agent_b): item.model_copy(deep=True)
            for item in relationships
        }
        self.active_interactions = {
            item.id: item.model_copy(deep=True) for item in active_interactions
        }

    def relationship_between(
        self, first_id: str, second_id: str
    ) -> SocialRelationship:
        key = pair_key(first_id, second_id)
        existing = self.relationships.get(key)
        if existing is not None:
            return existing
        return SocialRelationship(agent_a=key[0], agent_b=key[1])

    def relationship_snapshots(self) -> list[SocialRelationship]:
        return [
            relationship.model_copy(deep=True)
            for _, relationship in sorted(self.relationships.items())
        ]

    def interaction_snapshots(self) -> list[SocialInteraction]:
        return [
            interaction.model_copy(deep=True)
            for _, interaction in sorted(self.active_interactions.items())
        ]

    def migrate_legacy_relationships(
        self,
        agents: Sequence[AgentState],
        world_minutes: float,
    ) -> None:
        """Derive conservative V2 bond state from bounded persisted history."""

        agents_by_id = {agent.id: agent for agent in agents}
        for relationship in self.relationships.values():
            if relationship.relationship_version >= RELATIONSHIP_VERSION:
                continue
            first = agents_by_id.get(relationship.agent_a)
            second = agents_by_id.get(relationship.agent_b)
            if first is None or second is None:
                relationship.relationship_version = RELATIONSHIP_VERSION
                continue
            evidence = self._bond_evidence(first, second)
            relationship.first_interaction_at = (
                evidence.earliest_at
                if evidence.earliest_at is not None
                else relationship.last_interaction_at
            )
            evaluation_time = relationship.last_interaction_at or world_minutes
            relationship.state = self._formation_state(
                relationship,
                evidence,
                evaluation_time,
            )
            if relationship.state != RelationshipState.NEUTRAL:
                relationship.state_changed_at = evaluation_time
                relationship.last_state_change_interaction_id = (
                    relationship.last_interaction_id
                )
            relationship.relationship_version = RELATIONSHIP_VERSION

    def choose_partner(
        self,
        initiator: AgentState,
        agents: Sequence[AgentState],
        *,
        world_minutes: float,
        world_hour: int,
        unavailable_agent_ids: set[str] | None = None,
        interested_target_ids: set[str] | None = None,
        dating_partner_ids: set[str] | None = None,
    ) -> SocialOpportunity | None:
        if not self._can_seek_socially(initiator, world_minutes, world_hour):
            return None
        unavailable = unavailable_agent_ids or set()
        interested_targets = interested_target_ids or set()
        dating_targets = dating_partner_ids or set()
        opportunities: list[SocialOpportunity] = []
        for candidate in agents:
            if candidate.id == initiator.id or candidate.id in unavailable:
                continue
            if not self._can_join_socially(candidate, world_minutes):
                continue
            distance = math.hypot(candidate.x - initiator.x, candidate.y - initiator.y)
            if distance > self.parameters.perception_radius:
                continue
            relationship = self.relationship_between(initiator.id, candidate.id)
            last_interaction = relationship.last_interaction_at
            if (
                last_interaction is not None
                and world_minutes - last_interaction
                < self.parameters.pair_cooldown_minutes
            ):
                continue
            distance_score = 1.0 - distance / self.parameters.perception_radius
            affinity_score = (relationship.affinity + 100) / 200
            if last_interaction is None:
                recency = 1.0
            else:
                recency = _clamp(
                    (world_minutes - last_interaction)
                    / max(1.0, self.parameters.pair_cooldown_minutes * 3),
                    0.0,
                    1.0,
                )
            variety = 1.0 / (1.0 + relationship.interaction_count * 0.25)
            novelty_score = 0.55 * recency + 0.45 * variety
            bond_modifier = self._partner_bond_modifier(
                relationship.state,
                novelty_score=novelty_score,
                recency_score=recency,
            )
            relationship_preference_factor = 0.35 + 0.65 * novelty_score
            if candidate.id in dating_targets:
                dating_bonus = (
                    self.parameters.dating_partner_bonus
                    * relationship_preference_factor
                )
                romantic_modifier = max(0.0, dating_bonus - max(0.0, bond_modifier))
            elif candidate.id in interested_targets:
                romantic_modifier = (
                    self.parameters.romantic_partner_bonus
                    * relationship_preference_factor
                )
            else:
                romantic_modifier = 0.0
            time_bucket = int(
                world_minutes / max(1.0, self.parameters.general_cooldown_minutes)
            )
            tie_breaker = _stable_unit(
                f"{self.seed}:partner:{initiator.id}:{candidate.id}:{time_bucket}"
            )
            score = (
                0.35 * distance_score
                + 0.20 * affinity_score
                + 0.30 * novelty_score
                + 0.15 * tie_breaker
                + bond_modifier
                + romantic_modifier
            )
            opportunities.append(
                SocialOpportunity(
                    target_agent_id=candidate.id,
                    score=_clamp(score, 0.0, 1.0),
                    distance_score=_clamp(distance_score, 0.0, 1.0),
                    affinity_score=_clamp(affinity_score, 0.0, 1.0),
                    novelty_score=_clamp(novelty_score, 0.0, 1.0),
                    relationship_state=relationship.state,
                    bond_modifier=bond_modifier,
                    romantic_modifier=romantic_modifier,
                )
            )
        if not opportunities:
            return None
        return max(opportunities, key=lambda item: (item.score, item.target_agent_id))

    def reserve(
        self,
        initiator: AgentState,
        partner: AgentState,
        *,
        world_minutes: float,
        location_id: str | None,
    ) -> SocialInteraction | None:
        if not self._can_join_socially(initiator, world_minutes):
            return None
        if not self._can_join_socially(partner, world_minutes):
            return None
        relationship = self.relationship_between(initiator.id, partner.id)
        if (
            relationship.last_interaction_at is not None
            and world_minutes - relationship.last_interaction_at
            < self.parameters.pair_cooldown_minutes
        ):
            return None
        rendezvous_x = (initiator.x + partner.x) / 2
        rendezvous_y = (initiator.y + partner.y) / 2
        interaction_id = (
            f"social-{int(world_minutes * 1000):012d}-{initiator.id}-{partner.id}"
        )
        interaction = SocialInteraction(
            id=interaction_id,
            initiator_id=initiator.id,
            partner_id=partner.id,
            reserved_at=world_minutes,
            duration_minutes=self.parameters.conversation_duration_minutes,
            rendezvous_x=rendezvous_x,
            rendezvous_y=rendezvous_y,
            location_id=location_id,
        )
        self.active_interactions[interaction.id] = interaction
        self._apply_approach_state(initiator, partner, interaction)
        return interaction

    def start_conversation(
        self,
        interaction: SocialInteraction,
        initiator: AgentState,
        partner: AgentState,
        world_minutes: float,
    ) -> bool:
        if interaction.phase != SocialInteractionPhase.APPROACHING:
            return False
        interaction.phase = SocialInteractionPhase.CONVERSING
        interaction.conversation_started_at = world_minutes
        for agent, other in ((initiator, partner), (partner, initiator)):
            agent.current_action = ActionType.SOCIALIZE
            agent.action_status = ActionStatus.IN_PROGRESS
            agent.action_execution_started_at = world_minutes
            agent.action_duration_minutes = interaction.duration_minutes
            agent.action_progress = 0.0
            agent.action_effect_applied = False
            agent.social_partner_id = other.id
            agent.social_interaction_id = interaction.id
            agent.target_x = agent.x
            agent.target_y = agent.y
            agent.activity = f"Conversando com {other.name}"
        return True

    @staticmethod
    def advance_conversation(
        interaction: SocialInteraction,
        first: AgentState,
        second: AgentState,
        interval_end: float,
    ) -> bool:
        started_at = interaction.conversation_started_at
        if started_at is None:
            return False
        progress = _clamp(
            (interval_end - started_at) / interaction.duration_minutes,
            0.0,
            1.0,
        )
        first.action_progress = progress
        second.action_progress = progress
        return progress >= 1.0

    def complete(
        self,
        interaction: SocialInteraction,
        first: AgentState,
        second: AgentState,
        world_minutes: float,
    ) -> SocialOutcome:
        relationship = self.relationship_between(first.id, second.id)
        if relationship.last_interaction_id == interaction.id:
            return SocialOutcome(
                applied=False,
                interaction=interaction.model_copy(deep=True),
                affinity_before=relationship.affinity,
                affinity_delta=0.0,
                affinity_after=relationship.affinity,
                compatibility=round(social_compatibility(first, second), 4),
                mood_component=0.0,
                significance=0,
                relationship_state_before=relationship.state,
                relationship_state_after=relationship.state,
                transition=None,
            )
        relationship_state_before = relationship.state
        affinity_before = relationship.affinity
        compatibility = social_compatibility(first, second)
        mood_component = self._mood_component(first, second)
        delta = self._affinity_delta(
            first,
            second,
            interaction,
            compatibility=compatibility,
            mood_component=mood_component,
            previous_affinity=affinity_before,
            interaction_count=relationship.interaction_count,
        )
        affinity_after = _clamp(affinity_before + delta, -100.0, 100.0)
        actual_delta = round(affinity_after - affinity_before, 2)
        relationship.affinity = round(affinity_after, 2)
        relationship.interaction_count += 1
        if relationship.first_interaction_at is None:
            relationship.first_interaction_at = world_minutes
        relationship.last_interaction_at = world_minutes
        relationship.last_interaction_id = interaction.id
        relationship.relationship_version = RELATIONSHIP_VERSION
        self.relationships[pair_key(first.id, second.id)] = relationship
        significance = min(
            100,
            round(20 + abs(actual_delta) * 14 + abs(compatibility) * 12),
        )
        self._remember(
            first,
            second.id,
            interaction.id,
            world_minutes,
            actual_delta,
            significance,
        )
        self._remember(
            second,
            first.id,
            interaction.id,
            world_minutes,
            actual_delta,
            significance,
        )
        transition = self.update_relationship_state(
            relationship,
            first,
            second,
            world_minutes=world_minutes,
            interaction_id=interaction.id,
        )
        cooldown_until = world_minutes + self.parameters.general_cooldown_minutes
        first.social_cooldown_until = cooldown_until
        second.social_cooldown_until = cooldown_until
        first.action_effect_applied = True
        second.action_effect_applied = True
        self.active_interactions.pop(interaction.id, None)
        return SocialOutcome(
            applied=True,
            interaction=interaction.model_copy(deep=True),
            affinity_before=affinity_before,
            affinity_delta=actual_delta,
            affinity_after=relationship.affinity,
            compatibility=round(compatibility, 4),
            mood_component=mood_component,
            significance=significance,
            relationship_state_before=relationship_state_before,
            relationship_state_after=relationship.state,
            transition=transition,
        )

    def remember_romantic_transition(
        self,
        first: AgentState,
        second: AgentState,
        *,
        event_type: SocialMemoryType,
        interaction_id: str,
        world_minutes: float,
        significance: int,
    ) -> None:
        if event_type not in {
            SocialMemoryType.ROMANTIC_RELATIONSHIP_STARTED,
            SocialMemoryType.ROMANTIC_RELATIONSHIP_ENDED,
        }:
            raise ValueError("romantic transition memory requires a lifecycle type")
        for agent, other in ((first, second), (second, first)):
            self._remember(
                agent,
                other.id,
                interaction_id,
                world_minutes,
                0.0,
                significance,
                event_type=event_type,
            )

    def normalize(self, agents: Sequence[AgentState], world_minutes: float) -> set[str]:
        """Repair partial persisted reservations and return agents that need reset."""

        agents_by_id = {agent.id: agent for agent in agents}
        claimed: set[str] = set()
        reset_ids: set[str] = set()
        valid: dict[str, SocialInteraction] = {}
        for interaction_id, interaction in sorted(self.active_interactions.items()):
            first = agents_by_id.get(interaction.initiator_id)
            second = agents_by_id.get(interaction.partner_id)
            participant_ids = {interaction.initiator_id, interaction.partner_id}
            if (
                first is None
                or second is None
                or participant_ids & claimed
            ):
                reset_ids.update(participant_ids & set(agents_by_id))
                continue
            claimed.update(participant_ids)
            valid[interaction_id] = interaction
            self._restore_interaction_state(first, second, interaction, world_minutes)
        self.active_interactions = valid
        for agent in agents:
            if agent.current_action == ActionType.SOCIALIZE and agent.id not in claimed:
                reset_ids.add(agent.id)
        return reset_ids

    def _restore_interaction_state(
        self,
        first: AgentState,
        second: AgentState,
        interaction: SocialInteraction,
        world_minutes: float,
    ) -> None:
        if interaction.phase == SocialInteractionPhase.APPROACHING:
            self._apply_approach_state(first, second, interaction)
            return
        started_at = interaction.conversation_started_at or world_minutes
        interaction.conversation_started_at = started_at
        for agent, other in ((first, second), (second, first)):
            agent.current_action = ActionType.SOCIALIZE
            agent.action_status = ActionStatus.IN_PROGRESS
            agent.action_started_at = interaction.reserved_at
            agent.action_execution_started_at = started_at
            agent.action_duration_minutes = interaction.duration_minutes
            agent.action_progress = _clamp(
                (world_minutes - started_at) / interaction.duration_minutes,
                0.0,
                1.0,
            )
            agent.action_effect_applied = False
            agent.social_partner_id = other.id
            agent.social_interaction_id = interaction.id
            agent.target_x = agent.x
            agent.target_y = agent.y
            agent.activity = f"Conversando com {other.name}"

    @staticmethod
    def _apply_approach_state(
        first: AgentState,
        second: AgentState,
        interaction: SocialInteraction,
    ) -> None:
        for agent, other in ((first, second), (second, first)):
            agent.current_action = ActionType.SOCIALIZE
            agent.action_status = ActionStatus.MOVING_TO_TARGET
            agent.action_started_at = interaction.reserved_at
            agent.action_execution_started_at = None
            agent.action_duration_minutes = interaction.duration_minutes
            agent.action_progress = 0.0
            agent.action_effect_applied = False
            agent.social_partner_id = other.id
            agent.social_interaction_id = interaction.id
            agent.target_x = interaction.rendezvous_x
            agent.target_y = interaction.rendezvous_y
            agent.destination_id = interaction.location_id
            agent.activity = f"Indo conversar com {other.name}"

    def _can_seek_socially(
        self, agent: AgentState, world_minutes: float, world_hour: int
    ) -> bool:
        return (
            self.parameters.available_hour_start
            <= world_hour
            < self.parameters.available_hour_end
            and self._can_join_socially(agent, world_minutes)
        )

    def _can_join_socially(self, agent: AgentState, world_minutes: float) -> bool:
        return (
            agent.current_action == ActionType.WANDER
            and agent.social_interaction_id is None
            and world_minutes >= agent.social_cooldown_until
            and agent.hunger < self.parameters.partner_hunger_limit
            and agent.energy > self.parameters.partner_energy_limit
        )

    def _partner_bond_modifier(
        self,
        state: RelationshipState,
        *,
        novelty_score: float,
        recency_score: float,
    ) -> float:
        if state == RelationshipState.FRIEND:
            diminishing_factor = 0.35 + 0.65 * novelty_score
            return self.parameters.friend_partner_bonus * diminishing_factor
        if state == RelationshipState.RIVAL:
            reconciliation_factor = 1.0 - 0.65 * recency_score
            return -self.parameters.rival_partner_penalty * reconciliation_factor
        return 0.0

    def _bond_evidence(
        self,
        first: AgentState,
        second: AgentState,
    ) -> BondEvidence:
        ordered = sorted((first, second), key=lambda agent: agent.id)
        first_memories = [
            memory
            for memory in ordered[0].social_memories
            if memory.other_agent_id == ordered[1].id
            and memory.event_type == SocialMemoryType.CONVERSATION
        ]
        second_memories = [
            memory
            for memory in ordered[1].social_memories
            if memory.other_agent_id == ordered[0].id
            and memory.event_type == SocialMemoryType.CONVERSATION
        ]
        source = (
            first_memories
            if len(first_memories) >= len(second_memories)
            else second_memories
        )
        recent = sorted(
            source,
            key=lambda memory: (memory.world_timestamp, memory.id),
            reverse=True,
        )[: self.parameters.bond_recent_memory_limit]
        timestamps = [memory.world_timestamp for memory in recent]
        deltas = [memory.affinity_delta for memory in recent]
        return BondEvidence(
            observation_count=len(recent),
            positive_count=sum(delta > 0 for delta in deltas),
            neutral_count=sum(delta == 0 for delta in deltas),
            negative_count=sum(delta < 0 for delta in deltas),
            net_affinity_delta=round(sum(deltas), 2),
            earliest_at=min(timestamps) if timestamps else None,
            latest_at=max(timestamps) if timestamps else None,
        )

    def _formation_state(
        self,
        relationship: SocialRelationship,
        evidence: BondEvidence,
        world_minutes: float,
    ) -> RelationshipState:
        first_interaction_at = relationship.first_interaction_at
        if first_interaction_at is None:
            return RelationshipState.NEUTRAL
        if relationship.interaction_count < self.parameters.bond_minimum_interactions:
            return RelationshipState.NEUTRAL
        if (
            world_minutes - first_interaction_at
            < self.parameters.bond_minimum_age_minutes
        ):
            return RelationshipState.NEUTRAL
        if evidence.observation_count == 0:
            return RelationshipState.NEUTRAL
        positive_ratio = evidence.positive_count / evidence.observation_count
        negative_ratio = evidence.negative_count / evidence.observation_count
        if (
            relationship.affinity >= self.parameters.friend_formation_affinity
            and evidence.positive_count
            >= self.parameters.bond_minimum_directional_memories
            and positive_ratio >= self.parameters.bond_consistency_ratio
            and evidence.net_affinity_delta
            >= self.parameters.bond_minimum_recent_net_delta
        ):
            return RelationshipState.FRIEND
        if (
            relationship.affinity <= self.parameters.rival_formation_affinity
            and evidence.negative_count
            >= self.parameters.bond_minimum_directional_memories
            and negative_ratio >= self.parameters.bond_consistency_ratio
            and evidence.net_affinity_delta
            <= -self.parameters.bond_minimum_recent_net_delta
        ):
            return RelationshipState.RIVAL
        return RelationshipState.NEUTRAL

    def update_relationship_state(
        self,
        relationship: SocialRelationship,
        first: AgentState,
        second: AgentState,
        *,
        world_minutes: float,
        interaction_id: str,
    ) -> RelationshipTransition | None:
        """Evaluate one completed interaction against centralized bond rules."""

        if relationship.last_state_change_interaction_id == interaction_id:
            return None
        evidence = self._bond_evidence(first, second)
        previous_state = relationship.state
        previous_state_changed_at = relationship.state_changed_at
        current_state = previous_state
        if previous_state == RelationshipState.NEUTRAL:
            current_state = self._formation_state(
                relationship,
                evidence,
                world_minutes,
            )
        elif self._bond_can_dissolve(relationship, evidence, world_minutes):
            current_state = RelationshipState.NEUTRAL
        if current_state == previous_state:
            return None
        relationship.state = current_state
        relationship.state_changed_at = world_minutes
        relationship.last_state_change_interaction_id = interaction_id
        return RelationshipTransition(
            previous_state=previous_state,
            current_state=current_state,
            changed_at=world_minutes,
            interaction_id=interaction_id,
            evidence=evidence,
            previous_state_changed_at=previous_state_changed_at,
        )

    def _bond_can_dissolve(
        self,
        relationship: SocialRelationship,
        evidence: BondEvidence,
        world_minutes: float,
    ) -> bool:
        state_changed_at = relationship.state_changed_at
        if state_changed_at is None:
            return False
        if (
            world_minutes - state_changed_at
            < self.parameters.bond_minimum_duration_minutes
        ):
            return False
        if evidence.observation_count == 0:
            return False
        if relationship.state == RelationshipState.FRIEND:
            opposing_ratio = evidence.negative_count / evidence.observation_count
            return (
                relationship.affinity <= self.parameters.friend_release_affinity
                and evidence.negative_count
                >= self.parameters.bond_release_opposing_memories
                and opposing_ratio
                >= self.parameters.bond_release_consistency_ratio
                and evidence.net_affinity_delta
                <= -self.parameters.bond_release_net_delta
            )
        if relationship.state == RelationshipState.RIVAL:
            opposing_ratio = evidence.positive_count / evidence.observation_count
            return (
                relationship.affinity >= self.parameters.rival_release_affinity
                and evidence.positive_count
                >= self.parameters.bond_release_opposing_memories
                and opposing_ratio
                >= self.parameters.bond_release_consistency_ratio
                and evidence.net_affinity_delta
                >= self.parameters.bond_release_net_delta
            )
        return False

    def _affinity_delta(
        self,
        first: AgentState,
        second: AgentState,
        interaction: SocialInteraction,
        *,
        compatibility: float,
        mood_component: float,
        previous_affinity: float,
        interaction_count: int,
    ) -> float:
        generosity_tone = (
            (first.personality.generosity + second.personality.generosity) / 2 - 50
        ) / 50
        sociability_tone = (
            (first.personality.sociability + second.personality.sociability) / 2 - 50
        ) / 50
        prior_tone = previous_affinity / 100
        noise = (
            _stable_unit(
                f"{self.seed}:conversation:{interaction.id}:{interaction_count + 1}"
            )
            * 2
            - 1
        ) * 2.0
        raw_delta = (
            compatibility * 2.0
            + mood_component
            + generosity_tone * 0.5
            + sociability_tone * 0.3
            + prior_tone * 0.4
            + noise
        )
        bounded = _clamp(
            raw_delta,
            -self.parameters.affinity_delta_limit,
            self.parameters.affinity_delta_limit,
        )
        return 0.0 if abs(bounded) < 0.35 else round(bounded, 2)

    @staticmethod
    def _mood_component(first: AgentState, second: AgentState) -> float:
        """Keep shared emotional tone small relative to personality and noise."""

        pair_valence = (first.mood + second.mood) / 200.0
        return round(_clamp(pair_valence * 0.35, -0.35, 0.35), 4)

    def _remember(
        self,
        agent: AgentState,
        other_agent_id: str,
        interaction_id: str,
        world_minutes: float,
        affinity_delta: float,
        significance: int,
        *,
        event_type: SocialMemoryType = SocialMemoryType.CONVERSATION,
    ) -> None:
        memory_hash = hashlib.sha256(
            f"{interaction_id}:{agent.id}".encode()
        ).hexdigest()[:24]
        memory = SocialMemory(
            id=f"memory-{memory_hash}",
            other_agent_id=other_agent_id,
            event_type=event_type,
            world_timestamp=world_minutes,
            affinity_delta=affinity_delta,
            significance=significance,
        )
        retained = [item for item in agent.social_memories if item.id != memory.id]
        retained.append(memory)
        retained.sort(key=lambda item: (item.world_timestamp, item.id), reverse=True)
        agent.social_memories = retained[: self.parameters.memory_limit]
