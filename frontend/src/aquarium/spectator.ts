import type { AgentState, EventType, WorldEvent, WorldTime } from '../types';

export type InterfaceMode = 'spectator' | 'debug';
export type DayPhase = 'dawn' | 'day' | 'dusk' | 'night';
export type EventCardTone = 'positive' | 'negative' | 'romantic' | 'goal' | 'home' | 'warning';

export interface AmbientPresentation {
  phase: DayPhase;
  label: string;
  color: string;
  opacity: number;
}

export interface ImportantEventCard {
  id: string;
  eventType: EventType;
  icon: string;
  title: string;
  tone: EventCardTone;
  agentIds: string[];
}

export interface CameraFocus {
  x: number;
  y: number;
  zoom: number;
}

export interface TemporaryIndicator {
  symbol: string;
  color: string;
  durationMs: number;
}

const IMPORTANT_EVENT_TYPES = new Set<EventType>([
  'FRIENDSHIP_FORMED',
  'FRIENDSHIP_ENDED',
  'RIVALRY_FORMED',
  'RIVALRY_ENDED',
  'ROMANTIC_INTEREST_FORMED',
  'MUTUAL_ROMANTIC_INTEREST_FORMED',
  'ROMANTIC_RELATIONSHIP_STARTED',
  'ROMANTIC_RELATIONSHIP_ENDED',
  'GOAL_COMPLETED',
  'HOME_CHANGED',
  'RECURRING_EXPENSE_MISSED',
  'FINANCIAL_RESERVE_LOW',
]);

const AMBIENT_KEYFRAMES = [
  { minute: 0, color: [8, 25, 49] as const, opacity: 0.42 },
  { minute: 300, color: [14, 35, 61] as const, opacity: 0.38 },
  { minute: 420, color: [244, 154, 102] as const, opacity: 0.13 },
  { minute: 540, color: [255, 244, 213] as const, opacity: 0.02 },
  { minute: 1020, color: [255, 244, 213] as const, opacity: 0.02 },
  { minute: 1200, color: [112, 74, 126] as const, opacity: 0.2 },
  { minute: 1320, color: [8, 25, 49] as const, opacity: 0.4 },
  { minute: 1440, color: [8, 25, 49] as const, opacity: 0.42 },
] as const;

function clamp(value: number, minimum: number, maximum: number): number {
  return Math.min(maximum, Math.max(minimum, value));
}

function interpolate(start: number, end: number, progress: number): number {
  return start + (end - start) * progress;
}

function metadataName(event: WorldEvent, key: string, fallback: string): string {
  return String(event.metadata[key] ?? fallback);
}

function pairNames(event: WorldEvent): [string, string] {
  return [
    metadataName(event, 'agent_a_name', metadataName(event, 'initiator_name', 'Um morador')),
    metadataName(event, 'agent_b_name', metadataName(event, 'partner_name', 'outro morador')),
  ];
}

export function toggleInterfaceMode(mode: InterfaceMode): InterfaceMode {
  return mode === 'spectator' ? 'debug' : 'spectator';
}

export function ambientPresentation(time: WorldTime): AmbientPresentation {
  const minute = clamp(time.hour * 60 + time.minute, 0, 1439);
  const nextIndex = AMBIENT_KEYFRAMES.findIndex((frame) => frame.minute >= minute);
  const rightIndex = Math.max(1, nextIndex);
  const left = AMBIENT_KEYFRAMES[rightIndex - 1];
  const right = AMBIENT_KEYFRAMES[rightIndex];
  const progress = (minute - left.minute) / Math.max(1, right.minute - left.minute);
  const color = left.color.map((channel, index) => Math.round(
    interpolate(channel, right.color[index] as number, progress),
  ));
  const phase: DayPhase = minute < 300 || minute >= 1260
    ? 'night'
    : minute < 480
      ? 'dawn'
      : minute < 1080
        ? 'day'
        : 'dusk';
  const labels: Record<DayPhase, string> = {
    dawn: 'Amanhecer', day: 'Dia', dusk: 'Entardecer', night: 'Noite',
  };
  return {
    phase,
    label: labels[phase],
    color: `rgb(${color.join(' ')})`,
    opacity: Number(interpolate(left.opacity, right.opacity, progress).toFixed(3)),
  };
}

export function moodPresentation(value: number): { icon: string; face: string; label: string } {
  if (value >= 60) return { icon: '🙂', face: '⌣', label: 'Muito bem' };
  if (value >= 20) return { icon: '🙂', face: '⌣', label: 'Bem' };
  if (value > -20) return { icon: '😐', face: '·', label: 'Neutro' };
  if (value > -60) return { icon: '😕', face: '⌢', label: 'Mal' };
  return { icon: '😠', face: '⌢', label: 'Muito mal' };
}

export function isSpectatorEvent(event: WorldEvent): boolean {
  return IMPORTANT_EVENT_TYPES.has(event.type);
}

export function importantEventCard(event: WorldEvent, scoredFallback = false): ImportantEventCard | null {
  const [first, second] = pairNames(event);
  const agentName = metadataName(event, 'agent_name', 'Um morador');
  switch (event.type) {
    case 'FRIENDSHIP_FORMED':
      return { id: event.id, eventType: event.type, icon: '🤝', title: `${first} e ${second} se tornaram amigos`, tone: 'positive', agentIds: event.agent_ids };
    case 'FRIENDSHIP_ENDED':
      return { id: event.id, eventType: event.type, icon: '🍂', title: `A amizade entre ${first} e ${second} esfriou`, tone: 'warning', agentIds: event.agent_ids };
    case 'RIVALRY_FORMED':
      return { id: event.id, eventType: event.type, icon: '⚔️', title: `${first} e ${second} se tornaram rivais`, tone: 'negative', agentIds: event.agent_ids };
    case 'RIVALRY_ENDED':
      return { id: event.id, eventType: event.type, icon: '🕊️', title: `A rivalidade entre ${first} e ${second} perdeu força`, tone: 'positive', agentIds: event.agent_ids };
    case 'ROMANTIC_INTEREST_FORMED':
      return {
        id: event.id, eventType: event.type, icon: '💕', tone: 'romantic', agentIds: event.agent_ids,
        title: `${metadataName(event, 'source_agent_name', first)} começou a se interessar por ${metadataName(event, 'target_agent_name', second)}`,
      };
    case 'ROMANTIC_INTEREST_ENDED':
      return {
        id: event.id, eventType: event.type, icon: '💭', tone: 'warning', agentIds: event.agent_ids,
        title: `O interesse de ${metadataName(event, 'source_agent_name', first)} por ${metadataName(event, 'target_agent_name', second)} diminuiu`,
      };
    case 'MUTUAL_ROMANTIC_INTEREST_FORMED':
      return { id: event.id, eventType: event.type, icon: '💞', title: `${first} e ${second} descobriram um interesse mútuo`, tone: 'romantic', agentIds: event.agent_ids };
    case 'MUTUAL_ROMANTIC_INTEREST_ENDED':
      return { id: event.id, eventType: event.type, icon: '💭', title: `O interesse mútuo entre ${first} e ${second} deixou de existir`, tone: 'warning', agentIds: event.agent_ids };
    case 'ROMANTIC_RELATIONSHIP_STARTED':
      return { id: event.id, eventType: event.type, icon: '❤️', title: `${first} e ${second} começaram um relacionamento`, tone: 'romantic', agentIds: event.agent_ids };
    case 'ROMANTIC_RELATIONSHIP_ENDED':
      return { id: event.id, eventType: event.type, icon: '💔', title: `${first} e ${second} terminaram o relacionamento`, tone: 'negative', agentIds: event.agent_ids };
    case 'GOAL_COMPLETED':
      return { id: event.id, eventType: event.type, icon: '🎯', title: `${agentName} concluiu um objetivo importante`, tone: 'goal', agentIds: event.agent_ids };
    case 'GOAL_ABANDONED':
      return { id: event.id, eventType: event.type, icon: '🧭', title: `${agentName} decidiu encerrar um objetivo`, tone: 'warning', agentIds: event.agent_ids };
    case 'HOME_CHANGED':
      return {
        id: event.id, eventType: event.type, icon: '🏠', tone: 'home', agentIds: event.agent_ids,
        title: event.metadata.direction === 'UPGRADE'
          ? `${agentName} mudou para uma casa mais confortável`
          : `${agentName} mudou para uma casa de menor custo`,
      };
    case 'RECURRING_EXPENSE_MISSED':
      return { id: event.id, eventType: event.type, icon: '⚠️', title: `${agentName} não conseguiu cobrir as despesas`, tone: 'warning', agentIds: event.agent_ids };
    case 'FINANCIAL_RESERVE_LOW':
      return { id: event.id, eventType: event.type, icon: '💰', title: `${agentName} está com a reserva financeira baixa`, tone: 'warning', agentIds: event.agent_ids };
    case 'MONEY_LOW':
      return { id: event.id, eventType: event.type, icon: '🪙', title: `${agentName} está com pouco dinheiro`, tone: 'warning', agentIds: event.agent_ids };
    case 'FOOD_PURCHASE_FAILED':
      return { id: event.id, eventType: event.type, icon: '🛒', title: `${agentName} não conseguiu comprar comida`, tone: 'warning', agentIds: event.agent_ids };
    case 'HUNGER_HIGH':
      return { id: event.id, eventType: event.type, icon: '🍽️', title: `${agentName} está com muita fome`, tone: 'warning', agentIds: event.agent_ids };
    case 'ENERGY_LOW':
      return { id: event.id, eventType: event.type, icon: '🌙', title: `${agentName} está com pouca energia`, tone: 'warning', agentIds: event.agent_ids };
    default:
      return scoredFallback
        ? {
            id: event.id,
            eventType: event.type,
            icon: '✦',
            title: `${agentName} viveu um acontecimento relevante`,
            tone: 'positive',
            agentIds: event.agent_ids,
          }
        : null;
  }
}

export function mergeEventCardQueue(
  current: ImportantEventCard[],
  incoming: ImportantEventCard[],
  maximum = 4,
): ImportantEventCard[] {
  const known = new Set(current.map((card) => card.id));
  const merged = [...current];
  for (const card of incoming) {
    if (!known.has(card.id)) {
      merged.push(card);
      known.add(card.id);
    }
  }
  return merged.slice(0, maximum);
}

export function selectedAgentFrom(
  agents: readonly AgentState[],
  selectedAgentId: string | null,
): AgentState | null {
  return agents.find((agent) => agent.id === selectedAgentId) ?? null;
}

export function cameraFocusForPoints(
  points: readonly { x: number; y: number }[],
  minimumZoom: number,
): CameraFocus | null {
  if (points.length === 0) return null;
  const xValues = points.map((point) => point.x);
  const yValues = points.map((point) => point.y);
  const minimumX = Math.min(...xValues);
  const maximumX = Math.max(...xValues);
  const minimumY = Math.min(...yValues);
  const maximumY = Math.max(...yValues);
  const span = Math.max(maximumX - minimumX, maximumY - minimumY);
  return {
    x: (minimumX + maximumX) / 2,
    y: (minimumY + maximumY) / 2,
    zoom: clamp(1.8 - span / 650, minimumZoom, 1.8),
  };
}

export function temporaryIndicatorForEvent(event: WorldEvent): TemporaryIndicator | null {
  if (event.type === 'AFFINITY_CHANGED') {
    const positive = Number(event.metadata.affinity_delta ?? 0) >= 0;
    return { symbol: positive ? '💬  🙂' : '💬  😠', color: positive ? '#2d9479' : '#c65353', durationMs: 1_700 };
  }
  if (event.type === 'FRIENDSHIP_FORMED') return { symbol: '🤝', color: '#2d9479', durationMs: 2_000 };
  if (event.type === 'RIVALRY_FORMED') return { symbol: '⚔', color: '#c65353', durationMs: 2_000 };
  if (event.type === 'ROMANTIC_INTEREST_FORMED' || event.type === 'MUTUAL_ROMANTIC_INTEREST_FORMED') {
    return { symbol: '💕', color: '#c45c86', durationMs: 2_100 };
  }
  if (event.type === 'ROMANTIC_RELATIONSHIP_STARTED') return { symbol: '♥', color: '#c45c86', durationMs: 2_300 };
  if (event.type === 'ROMANTIC_RELATIONSHIP_ENDED') return { symbol: '♡', color: '#9b6075', durationMs: 2_300 };
  return null;
}
