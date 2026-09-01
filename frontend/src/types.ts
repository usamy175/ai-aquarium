export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected';
export type LocationKind =
  | 'HOME'
  | 'WORKPLACE'
  | 'MARKET'
  | 'BANK'
  | 'PARK'
  | 'CAFE'
  | 'OFFICE'
  | 'WORKSHOP';
export type LocationCategory =
  | 'RESIDENCE'
  | 'COMMERCE'
  | 'OFFICE'
  | 'WORKSHOP'
  | 'SOCIAL'
  | 'SERVICE';
export type LocationFunction =
  | 'RESIDENCE'
  | 'WORKPLACE'
  | 'FOOD_RETAIL'
  | 'SOCIAL'
  | 'SERVICE';
export type ActionType = 'WANDER' | 'WORK' | 'BUY_FOOD' | 'EAT' | 'REST' | 'SLEEP' | 'SOCIALIZE';
export type ActionStatus = 'MOVING_TO_TARGET' | 'WAITING_TO_START' | 'IN_PROGRESS';
export type SocialInteractionPhase = 'APPROACHING' | 'CONVERSING';
export type SocialMemoryType =
  | 'CONVERSATION'
  | 'ROMANTIC_RELATIONSHIP_STARTED'
  | 'ROMANTIC_RELATIONSHIP_ENDED';
export type RelationshipState = 'NEUTRAL' | 'FRIEND' | 'RIVAL';
export type RomanticInterestState = 'NONE' | 'INTERESTED';
export type RomanticRelationshipState = 'NONE' | 'DATING';
export type RomanticRelationshipTransitionReason =
  | 'CONSISTENT_MUTUAL_HISTORY'
  | 'MUTUAL_INTEREST_LOST'
  | 'PERSISTENT_NEGATIVE_HISTORY'
  | 'RIVALRY'
  | 'PROLONGED_DISCONNECTION'
  | 'COMBINED_DETERIORATION';
export type PersonalGoalType =
  | 'BUILD_SAVINGS'
  | 'SOCIAL_CONNECTION'
  | 'WORK_STABILITY'
  | 'PERSONAL_WELLBEING'
  | 'EXPLORE_SOCIAL_NETWORK';
export type PersonalGoalStatus = 'ACTIVE' | 'COMPLETED' | 'ABANDONED';
export type PersonalGoalEndReason = 'TARGET_REACHED' | 'STALLED' | 'DEADLINE_REACHED';
export type HousingDecision = 'STAY' | 'UPGRADE' | 'DOWNGRADE';
export type StoryCategory =
  | 'world'
  | 'routine'
  | 'survival'
  | 'economy'
  | 'housing'
  | 'social'
  | 'romance'
  | 'personal_goal';
export type PersonalityTrait =
  | 'sociability'
  | 'ambition'
  | 'responsibility'
  | 'impulsivity'
  | 'generosity';
export type DecisionUnavailableReason =
  | 'NO_FOOD'
  | 'FOOD_ALREADY_AVAILABLE'
  | 'INSUFFICIENT_FUNDS'
  | 'OUTSIDE_WORK_WINDOW'
  | 'NO_SOCIAL_PARTNER';

export interface DecisionConsideration {
  name: string;
  score: number;
  weight: number;
}

export interface ActionDecisionEvaluation {
  action: ActionType;
  available: boolean;
  base_score: number | null;
  score: number | null;
  considerations: DecisionConsideration[];
  personality_modifiers: PersonalityModifier[];
  personality_adjustment: number;
  personality_scale: number;
  mood_adjustment: number;
  mood_scale: number;
  goal_adjustment: number;
  goal_scale: number;
  target_agent_id: string | null;
  unavailable_reason: DecisionUnavailableReason | null;
}

export interface PersonalityModifier {
  trait: PersonalityTrait;
  effect: number;
}

export interface Personality {
  sociability: number;
  ambition: number;
  responsibility: number;
  impulsivity: number;
  generosity: number;
}

export interface SocialMemory {
  id: string;
  other_agent_id: string;
  event_type: SocialMemoryType;
  world_timestamp: number;
  affinity_delta: number;
  significance: number;
}

export interface PersonalGoal {
  id: string;
  type: PersonalGoalType;
  status: PersonalGoalStatus;
  started_at: number;
  updated_at: number;
  minimum_duration_until: number;
  deadline_at: number;
  last_progress_at: number;
  progress: number;
  target: number;
  tracked_agent_ids: string[];
  ended_at: number | null;
  end_reason: PersonalGoalEndReason | null;
  version: number;
}

export interface SocialRelationship {
  agent_a: string;
  agent_b: string;
  affinity: number;
  interaction_count: number;
  state: RelationshipState;
  first_interaction_at: number | null;
  last_interaction_at: number | null;
  last_interaction_id: string | null;
  state_changed_at: number | null;
  last_state_change_interaction_id: string | null;
  relationship_version: number;
}

export interface RomanticInterest {
  source_agent_id: string;
  target_agent_id: string;
  attraction: number;
  state: RomanticInterestState;
  interaction_count: number;
  first_interaction_at: number | null;
  last_interaction_at: number | null;
  last_evaluated_interaction_id: string | null;
  state_changed_at: number | null;
  last_state_change_interaction_id: string | null;
  mutual_interest_started_at: number | null;
  last_mutual_transition_interaction_id: string | null;
  last_compatibility: number;
  last_recent_consistency: number;
  last_attraction_delta: number;
  romantic_version: number;
}

export interface RomanticRelationship {
  agent_a: string;
  agent_b: string;
  state: RomanticRelationshipState;
  stability: number;
  started_at: number | null;
  ended_at: number | null;
  last_duration_minutes: number | null;
  last_interaction_at: number | null;
  active_interaction_count: number;
  low_stability_interactions: number;
  relationship_count: number;
  last_evaluated_interaction_id: string | null;
  last_transition_interaction_id: string | null;
  last_transition_reason: RomanticRelationshipTransitionReason | null;
  last_quality_target: number;
  last_positive_ratio: number;
  last_negative_ratio: number;
  last_interaction_gap_minutes: number | null;
  last_attraction_a_to_b: number;
  last_attraction_b_to_a: number;
  last_affinity: number;
  romantic_relationship_version: number;
}

export interface SocialInteraction {
  id: string;
  initiator_id: string;
  partner_id: string;
  phase: SocialInteractionPhase;
  reserved_at: number;
  conversation_started_at: number | null;
  duration_minutes: number;
  rendezvous_x: number;
  rendezvous_y: number;
  location_id: string | null;
}

export interface DecisionEvaluation {
  evaluated_at: number;
  actions: ActionDecisionEvaluation[];
  chosen_action: ActionType;
}

export interface WorldTime {
  day: number;
  hour: number;
  minute: number;
}

export interface Location {
  id: string;
  name: string;
  kind: LocationKind;
  category: LocationCategory;
  functions: LocationFunction[];
  x: number;
  y: number;
  width: number;
  height: number;
  color: string;
  housing_cost_cents: number | null;
  housing_comfort: number | null;
}

export interface HousingEvaluation {
  evaluated_at: number;
  evaluation_period: number;
  decision: HousingDecision;
  current_home_id: string;
  candidate_home_id: string | null;
  reason_codes: string[];
  recent_income_cents: number;
  recent_expense_cents: number;
  recent_missed_expense_count: number;
  current_recurring_cost_cents: number;
  projected_recurring_cost_cents: number;
  expected_expense_change_cents: number;
  projected_surplus_cents: number;
  projected_coverage_ratio: number;
  reserve_before_days: number;
  reserve_after_days: number;
  money_before_cents: number;
  money_after_moving_cost_cents: number;
  moving_cost_cents: number;
  stable_periods: number;
  pressure_periods: number;
  cooldown_until: number;
  active_goal_type: PersonalGoalType | null;
}

export interface AgentState {
  id: string;
  name: string;
  age: number;
  x: number;
  y: number;
  target_x: number;
  target_y: number;
  speed: number;
  color: string;
  activity: string;
  destination_id: string | null;
  home_id: string;
  journey_index: number;
  hunger: number;
  energy: number;
  mood: number;
  mood_baseline: number;
  mood_updated_at: number;
  mood_version: number;
  money_cents: number;
  food_units: number;
  housing_cost_cents: number;
  housing_comfort: number;
  basic_expense_cents: number;
  recurring_expense_period_days: number;
  economy_started_at: number;
  last_recurring_expense_period: number;
  total_income_cents: number;
  total_food_expense_cents: number;
  total_recurring_expense_cents: number;
  total_moving_expense_cents: number;
  missed_recurring_expense_count: number;
  financial_reserve_low: boolean;
  housing_mobility_started_at: number;
  last_housing_evaluation_period: number;
  housing_stable_periods: number;
  housing_pressure_periods: number;
  housing_evaluation_income_baseline_cents: number;
  housing_evaluation_food_expense_baseline_cents: number;
  housing_evaluation_recurring_expense_baseline_cents: number;
  housing_evaluation_missed_baseline: number;
  home_change_count: number;
  last_housing_evaluation: HousingEvaluation | null;
  last_home_change: HousingEvaluation | null;
  economy_version: number;
  recurring_expense_cents: number;
  total_expense_cents: number;
  financial_reserve_days: number;
  net_worth_cents: number;
  profession: string;
  workplace_id: string;
  work_start_minute: number;
  work_end_minute: number;
  salary_cents: number;
  employment_version: number;
  current_work_day: number | null;
  last_paid_work_day: number;
  current_action: ActionType;
  action_status: ActionStatus;
  action_started_at: number;
  action_execution_started_at: number | null;
  action_duration_minutes: number | null;
  action_progress: number;
  action_effect_applied: boolean;
  social_partner_id: string | null;
  social_interaction_id: string | null;
  social_cooldown_until: number;
  social_memories: SocialMemory[];
  personal_goal: PersonalGoal | null;
  goal_selection_count: number;
  goal_available_at: number;
  goal_cooldowns: Partial<Record<PersonalGoalType, number>>;
  personality: Personality;
  last_decision: DecisionEvaluation | null;
}

export type EventType =
  | 'WORLD_STARTED'
  | 'WORLD_RESUMED'
  | 'DESTINATION_CHOSEN'
  | 'AGENT_MOVED'
  | 'HUNGER_HIGH'
  | 'ENERGY_LOW'
  | 'FOOD_PURCHASE_STARTED'
  | 'FOOD_PURCHASED'
  | 'FOOD_PURCHASE_FAILED'
  | 'FOOD_CONSUMED'
  | 'MONEY_LOW'
  | 'FOOD_LOW'
  | 'WORK_COMMUTE_STARTED'
  | 'WORK_STARTED'
  | 'WORK_FINISHED'
  | 'SALARY_RECEIVED'
  | 'EATING_STARTED'
  | 'AGENT_ATE'
  | 'EATING_FINISHED'
  | 'REST_STARTED'
  | 'REST_FINISHED'
  | 'SLEEP_STARTED'
  | 'SLEEP_FINISHED'
  | 'SOCIAL_APPROACH_STARTED'
  | 'CONVERSATION_STARTED'
  | 'CONVERSATION_FINISHED'
  | 'AFFINITY_CHANGED'
  | 'FRIENDSHIP_FORMED'
  | 'FRIENDSHIP_ENDED'
  | 'RIVALRY_FORMED'
  | 'RIVALRY_ENDED'
  | 'MOOD_CHANGED'
  | 'GOAL_STARTED'
  | 'GOAL_COMPLETED'
  | 'GOAL_ABANDONED'
  | 'RECURRING_EXPENSE_PAID'
  | 'RECURRING_EXPENSE_MISSED'
  | 'FINANCIAL_RESERVE_LOW'
  | 'HOME_CHANGED'
  | 'ROMANTIC_INTEREST_FORMED'
  | 'ROMANTIC_INTEREST_ENDED'
  | 'MUTUAL_ROMANTIC_INTEREST_FORMED'
  | 'MUTUAL_ROMANTIC_INTEREST_ENDED'
  | 'ROMANTIC_RELATIONSHIP_STARTED'
  | 'ROMANTIC_RELATIONSHIP_ENDED';

export interface WorldEvent {
  id: string;
  sequence: number;
  type: EventType;
  world_time: WorldTime;
  agent_ids: string[];
  location_id: string | null;
  metadata: Record<string, string | number | boolean | null>;
  importance: number;
}

export interface EventScoreComponents {
  base: number;
  rarity: number;
  repetition: number;
  magnitude: number;
  continuity: number;
}

export interface ScoredEvent {
  event_id: string;
  event_sequence: number;
  event_type: EventType;
  category: StoryCategory;
  participant_ids: string[];
  world_timestamp: number;
  score: number;
  components: EventScoreComponents;
  semantic_key: string;
  story_thread_id: string | null;
}

export interface StoryThread {
  id: string;
  category: StoryCategory;
  participant_ids: string[];
  started_at: number;
  last_event_at: number;
  event_count: number;
  cumulative_score: number;
  peak_score: number;
  last_event_type: EventType;
  active: boolean;
}

export interface WorldSnapshot {
  version: string;
  seed: number;
  time: WorldTime;
  map_width: number;
  map_height: number;
  locations: Location[];
  agents: AgentState[];
  relationships: SocialRelationship[];
  romantic_interests: RomanticInterest[];
  romantic_relationships: RomanticRelationship[];
  active_social_interactions: SocialInteraction[];
  events: WorldEvent[];
  scored_events: ScoredEvent[];
  story_threads: StoryThread[];
}

export interface WorldEnvelope {
  type: 'world_update';
  data: WorldSnapshot;
}
