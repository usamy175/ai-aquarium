export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected';
export type LocationKind = 'HOME' | 'WORKPLACE' | 'MARKET' | 'BANK' | 'PARK';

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
}

export type EventType =
  | 'WORLD_STARTED'
  | 'WORLD_RESUMED'
  | 'DESTINATION_CHOSEN'
  | 'AGENT_MOVED'
  | 'HUNGER_HIGH'
  | 'ENERGY_LOW';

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
