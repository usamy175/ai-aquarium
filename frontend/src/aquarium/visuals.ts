import type {
  ActionStatus,
  ActionType,
  EventType,
  Location,
  PersonalGoal,
  PersonalGoalType,
} from '../types';

export type HairStyle = 'crop' | 'wave' | 'tuft' | 'bun';
export type Accessory = 'none' | 'glasses' | 'headband' | 'cap' | 'scarf';
export type OutfitStyle = 'plain' | 'stripe' | 'vest' | 'apron' | 'sash';
export type AgentVisualState =
  | 'IDLE'
  | 'WALK'
  | 'EAT'
  | 'REST'
  | 'SLEEP'
  | 'WORK'
  | 'BUY_FOOD'
  | 'SOCIALIZE';

export interface AgentAppearance {
  skin: string;
  hair: string;
  shirt: string;
  trousers: string;
  accent: string;
  hairStyle: HairStyle;
  accessory: Accessory;
  outfitStyle: OutfitStyle;
}

export interface VisualStateInput {
  current_action: ActionType;
  action_status: ActionStatus;
  x: number;
  y: number;
  target_x: number;
  target_y: number;
}

export type EventCategory = 'world' | 'movement' | 'needs' | 'economy' | 'social' | 'mood' | 'goal';
export type LocationVisualStyle =
  | 'home'
  | 'atelier'
  | 'market'
  | 'bank'
  | 'park'
  | 'cafe'
  | 'office'
  | 'workshop';

const AGENT_APPEARANCE_CATALOG: readonly AgentAppearance[] = [
  { skin: '#e8b98d', hair: '#2f211d', shirt: '#e46166', trousers: '#263b53', accent: '#f6cf63', hairStyle: 'wave', accessory: 'headband', outfitStyle: 'stripe' },
  { skin: '#ca8f68', hair: '#51352a', shirt: '#4e9fa8', trousers: '#334f4a', accent: '#f38a7f', hairStyle: 'crop', accessory: 'glasses', outfitStyle: 'vest' },
  { skin: '#f6d0ad', hair: '#b36f3d', shirt: '#557fc2', trousers: '#3e4b68', accent: '#75d7c0', hairStyle: 'tuft', accessory: 'scarf', outfitStyle: 'sash' },
  { skin: '#9b6249', hair: '#263447', shirt: '#e99b45', trousers: '#5a463d', accent: '#91b8ed', hairStyle: 'bun', accessory: 'none', outfitStyle: 'apron' },
  { skin: '#734634', hair: '#2f211d', shirt: '#8165b6', trousers: '#263b53', accent: '#f6cf63', hairStyle: 'crop', accessory: 'cap', outfitStyle: 'stripe' },
  { skin: '#e8b98d', hair: '#d1a45d', shirt: '#4f9a68', trousers: '#4d405b', accent: '#d9a3e8', hairStyle: 'bun', accessory: 'glasses', outfitStyle: 'plain' },
  { skin: '#ca8f68', hair: '#7a4d32', shirt: '#ca638f', trousers: '#334f4a', accent: '#75d7c0', hairStyle: 'wave', accessory: 'scarf', outfitStyle: 'vest' },
  { skin: '#f6d0ad', hair: '#263447', shirt: '#e99b45', trousers: '#3e4b68', accent: '#f38a7f', hairStyle: 'tuft', accessory: 'cap', outfitStyle: 'apron' },
  { skin: '#9b6249', hair: '#51352a', shirt: '#557fc2', trousers: '#5a463d', accent: '#f6cf63', hairStyle: 'crop', accessory: 'headband', outfitStyle: 'sash' },
  { skin: '#734634', hair: '#d1a45d', shirt: '#4e9fa8', trousers: '#4d405b', accent: '#91b8ed', hairStyle: 'bun', accessory: 'none', outfitStyle: 'stripe' },
] as const;

export function stableVisualHash(value: string): number {
  let hash = 0x811c9dc5;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

export function residentSpriteColumn(seed: number, agentId: string): number {
  const match = /^agent-(\d{2})$/.exec(agentId);
  const number = match ? Number(match[1]) : 0;
  return number >= 1 && number <= 10 ? number - 1 : stableVisualHash(`${seed}:${agentId}:visual-v2`) % 10;
}

export function residentAnimationFrame(state: AgentVisualState, elapsedMs: number): number {
  if (state === 'WALK') return Math.floor(Math.max(0, elapsedMs) / 160) % 4;
  return 1;
}

export function appearanceForAgent(seed: number, agentId: string): AgentAppearance {
  const catalogMatch = /^agent-(\d{2})$/.exec(agentId);
  const catalogNumber = catalogMatch ? Number(catalogMatch[1]) : 0;
  const index = catalogNumber >= 1 && catalogNumber <= AGENT_APPEARANCE_CATALOG.length
    ? catalogNumber - 1
    : stableVisualHash(`${seed}:${agentId}:visual-v2`) % AGENT_APPEARANCE_CATALOG.length;
  return { ...AGENT_APPEARANCE_CATALOG[index] as AgentAppearance };
}

export function visualStateForAgent(agent: VisualStateInput): AgentVisualState {
  const distance = Math.hypot(agent.target_x - agent.x, agent.target_y - agent.y);
  if (agent.action_status === 'MOVING_TO_TARGET' && distance > 3) return 'WALK';
  if (agent.current_action === 'WANDER') return distance > 3 ? 'WALK' : 'IDLE';
  return agent.current_action;
}

export function eventCategory(type: EventType): EventCategory {
  if (type.startsWith('GOAL_')) return 'goal';
  if (type.includes('EXPENSE') || type === 'FINANCIAL_RESERVE_LOW' || type.startsWith('HOME_')) return 'economy';
  if (type === 'MOOD_CHANGED') return 'mood';
  if (
    type.startsWith('CONVERSATION')
    || type.startsWith('SOCIAL')
    || type.startsWith('FRIENDSHIP')
    || type.startsWith('RIVALRY')
    || type.includes('ROMANTIC_')
    || type === 'AFFINITY_CHANGED'
  ) {
    return 'social';
  }
  if (type.includes('WORK') || type.includes('SALARY') || type.includes('FOOD_PURCHASE') || type === 'MONEY_LOW') {
    return 'economy';
  }
  if (type.includes('HUNGER') || type.includes('ENERGY') || type.includes('EAT') || type.includes('SLEEP') || type.includes('REST') || type === 'FOOD_CONSUMED' || type === 'FOOD_LOW') {
    return 'needs';
  }
  if (type === 'DESTINATION_CHOSEN' || type === 'AGENT_MOVED') return 'movement';
  return 'world';
}

export function goalLabel(type: PersonalGoalType): string {
  const labels: Record<PersonalGoalType, string> = {
    BUILD_SAVINGS: 'Construir reserva',
    SOCIAL_CONNECTION: 'Fortalecer conexões',
    WORK_STABILITY: 'Consolidar rotina de trabalho',
    PERSONAL_WELLBEING: 'Cuidar do bem-estar',
    EXPLORE_SOCIAL_NETWORK: 'Ampliar a rede social',
  };
  return labels[type];
}

export function goalProgressText(goal: PersonalGoal): string {
  if (goal.type === 'BUILD_SAVINGS') {
    const money = (value: number) => new Intl.NumberFormat('pt-BR', {
      style: 'currency', currency: 'BRL', maximumFractionDigits: 0,
    }).format(value / 100);
    return `${money(goal.progress)} / ${money(goal.target)}`;
  }
  if (goal.type === 'WORK_STABILITY') {
    return `${Math.floor(goal.progress)} / ${Math.floor(goal.target)} jornadas`;
  }
  if (goal.type === 'PERSONAL_WELLBEING') {
    const days = (value: number) => (value / (24 * 60)).toFixed(1).replace('.', ',');
    return `${days(goal.progress)} / ${days(goal.target)} dias saudáveis`;
  }
  if (goal.type === 'EXPLORE_SOCIAL_NETWORK') {
    return `${Math.floor(goal.progress)} / ${Math.floor(goal.target)} pessoas`;
  }
  return `${Math.floor(goal.progress)} / ${Math.floor(goal.target)} conversas`;
}

export function moodLabel(value: number): string {
  if (value >= 60) return 'Muito bem';
  if (value >= 20) return 'Bem';
  if (value > -20) return 'Neutro';
  if (value > -60) return 'Mal';
  return 'Muito mal';
}

export function moodTendency(value: number, baseline = 0): string {
  if (Math.abs(value - baseline) < 1) return 'estável';
  return value > baseline ? '↓ voltando ao neutro' : '↑ voltando ao neutro';
}

export function locationVisualStyle(
  location: Pick<Location, 'kind' | 'category'>,
): LocationVisualStyle {
  if (location.kind === 'HOME') return 'home';
  if (location.kind === 'MARKET') return 'market';
  if (location.kind === 'BANK') return 'bank';
  if (location.kind === 'PARK') return 'park';
  if (location.kind === 'CAFE') return 'cafe';
  if (location.kind === 'OFFICE' || location.category === 'OFFICE') return 'office';
  if (location.kind === 'WORKSHOP') return 'workshop';
  return 'atelier';
}

export function visualStateLabel(state: AgentVisualState): string {
  const labels: Record<AgentVisualState, string> = {
    IDLE: 'Observando',
    WALK: 'Caminhando',
    EAT: 'Comendo',
    REST: 'Descansando',
    SLEEP: 'Dormindo',
    WORK: 'Trabalhando',
    BUY_FOOD: 'Comprando',
    SOCIALIZE: 'Conversando',
  };
  return labels[state];
}
