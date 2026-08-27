export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected';
export type LocationKind = 'HOME' | 'WORKPLACE' | 'MARKET' | 'BANK' | 'PARK';
export type ActionType = 'WANDER' | 'WORK' | 'BUY_FOOD' | 'EAT' | 'REST' | 'SLEEP';
export type ActionStatus = 'MOVING_TO_TARGET' | 'WAITING_TO_START' | 'IN_PROGRESS';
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
  | 'OUTSIDE_WORK_WINDOW';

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
  x: number;
  y: number;
  width: number;
  height: number;
  color: string;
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
  money_cents: number;
  food_units: number;
  profession: string;
  workplace_id: string;
  work_start_minute: number;
  work_end_minute: number;
  salary_cents: number;
  current_work_day: number | null;
  last_paid_work_day: number;
  current_action: ActionType;
  action_status: ActionStatus;
  action_started_at: number;
  action_execution_started_at: number | null;
  action_duration_minutes: number | null;
  action_progress: number;
  action_effect_applied: boolean;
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
  | 'SLEEP_FINISHED';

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

export interface WorldSnapshot {
  version: string;
  seed: number;
  time: WorldTime;
  map_width: number;
  map_height: number;
  locations: Location[];
  agents: AgentState[];
  events: WorldEvent[];
}

export interface WorldEnvelope {
  type: 'world_update';
  data: WorldSnapshot;
}
