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

const skinTones = ['#f6d0ad', '#e8b98d', '#ca8f68', '#9b6249', '#734634'] as const;
const hairColors = ['#2f211d', '#51352a', '#7a4d32', '#b36f3d', '#d1a45d', '#263447'] as const;
const shirtColors = ['#e46166', '#e99b45', '#4e9fa8', '#557fc2', '#8165b6', '#4f9a68', '#ca638f'] as const;
const trouserColors = ['#263b53', '#334f4a', '#4d405b', '#5a463d', '#3e4b68'] as const;
const accentColors = ['#f6cf63', '#75d7c0', '#f38a7f', '#91b8ed', '#d9a3e8'] as const;
const hairStyles: readonly HairStyle[] = ['crop', 'wave', 'tuft', 'bun'];
const accessories: readonly Accessory[] = ['none', 'glasses', 'headband', 'cap', 'scarf'];

export function stableVisualHash(value: string): number {
  let hash = 0x811c9dc5;
  for (let index = 0; index < value.length; index += 1) {
    hash ^= value.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

function pick<T>(values: readonly T[], hash: number, shift: number): T {
  return values[(hash >>> shift) % values.length] as T;
}

export function appearanceForAgent(seed: number, agentId: string): AgentAppearance {
  const hash = stableVisualHash(`${seed}:${agentId}:visual-v1`);
  return {
    skin: pick(skinTones, hash, 0),
    hair: pick(hairColors, hash, 3),
    shirt: pick(shirtColors, hash, 6),
    trousers: pick(trouserColors, hash, 10),
    accent: pick(accentColors, hash, 14),
    hairStyle: pick(hairStyles, hash, 18),
    accessory: pick(accessories, hash, 21),
  };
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
    || type.includes('ROMANTIC_INTEREST')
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
