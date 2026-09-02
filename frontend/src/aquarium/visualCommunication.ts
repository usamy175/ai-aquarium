import type {
  AgentState,
  EventType,
  PersonalGoalType,
  WorldEvent,
  WorldSnapshot,
} from '../types';
import type { PresentationLevel } from './director';

export type VisualCommunicationKind = 'ICON' | 'THOUGHT' | 'SHARED' | 'DIALOGUE';
export type VisualCommunicationTone = 'routine' | 'positive' | 'neutral' | 'negative' | 'romantic' | 'goal' | 'warning';

export interface VisualCommunicationPhase {
  startsAtMs: number;
  endsAtMs: number;
  text: string;
  speakerAgentId: string | null;
}

export interface VisualCommunicationMessage {
  id: string;
  kind: VisualCommunicationKind;
  tone: VisualCommunicationTone;
  symbol: string;
  text: string | null;
  phases: VisualCommunicationPhase[];
  anchorAgentIds: string[];
  sourceEventId: string | null;
  sourceType: EventType | 'AGENT_STATE';
  templateId: string;
  priority: number;
  reason: string;
  startedAtMs: number;
  expiresAtMs: number;
  durationMs: number;
}

export interface VisualCommunicationDirectorContext {
  eventId: string;
  presentationLevel: PresentationLevel;
}

export interface VisualCommunicationDiagnosticItem {
  id: string;
  kind: VisualCommunicationKind;
  sourceType: VisualCommunicationMessage['sourceType'];
  templateId: string;
  priority: number;
  durationMs: number;
  reason: string;
}

export interface VisualCommunicationDiagnostics {
  active: VisualCommunicationDiagnosticItem[];
  presented: number;
  droppedByLimit: number;
  replacedByPriority: number;
}

export function createVisualCommunicationDiagnostics(): VisualCommunicationDiagnostics {
  return { active: [], presented: 0, droppedByLimit: 0, replacedByPriority: 0 };
}

export interface VisualCommunicationParameters {
  maximumTextBubbles: number;
  maximumIconBubbles: number;
  thoughtWindowMinutes: number;
  thoughtCooldownMinutes: number;
  actionDurationMs: number;
  interactionDurationMs: number;
  dialogueDurationMs: number;
  thoughtDurationMs: number;
  importantDurationMs: number;
  maximumTextLength: number;
}

export const VISUAL_COMMUNICATION_PARAMETERS: VisualCommunicationParameters = {
  maximumTextBubbles: 2,
  maximumIconBubbles: 5,
  thoughtWindowMinutes: 90,
  thoughtCooldownMinutes: 180,
  actionDurationMs: 1_600,
  interactionDurationMs: 1_900,
  dialogueDurationMs: 4_200,
  thoughtDurationMs: 3_200,
  importantDurationMs: 3_600,
  maximumTextLength: 36,
};

export const VISUAL_COMMUNICATION_TEMPLATES = {
  conversationPositiveA: ['Foi bom te encontrar.', 'Gostei da conversa.', 'Foi bom conversar.'],
  conversationPositiveB: ['Também gostei.', 'Foi uma boa conversa.', 'Até a próxima.'],
  conversationNeutralA: ['Foi bom conversar.', 'Obrigada pela conversa.', 'A gente se fala.'],
  conversationNeutralB: ['Até a próxima.', 'Tudo bem.', 'Nos vemos por aí.'],
  conversationNegativeA: ['Não estamos nos entendendo.', 'Isso não caiu bem.', 'Melhor dar um tempo.'],
  conversationNegativeB: ['Melhor deixar por hoje.', 'Também acho.', 'Vamos parar por aqui.'],
  interest: ['Gosto de falar com {name}.', 'Quero ver {name} de novo.', 'Gosto da companhia de {name}.'],
  friendship: ['Nova amizade', 'Viraram amigos', 'Uma amizade começou'],
  rivalry: ['Nova rivalidade', 'Agora são rivais', 'A rivalidade começou'],
  mutualInterest: ['Interesse mútuo', 'O interesse é recíproco', 'Os dois têm interesse'],
  datingStarted: ['Começaram a namorar', 'O namoro começou'],
  datingEnded: ['Relacionamento encerrado', 'O namoro terminou'],
  goalCompleted: ['Consegui!', 'Objetivo concluído!', 'Meta alcançada!'],
  homeChanged: ['Casa nova', 'Mudança concluída'],
  expenseMissed: ['Despesa não paga', 'Faltou dinheiro'],
  hungerThought: ['Preciso comer.', 'Estou com fome.'],
  energyThought: ['Preciso descansar.', 'Estou sem energia.'],
  savingsThought: ['Quero aumentar minha reserva.', 'Preciso economizar.'],
  socialGoalThought: ['Quero conhecer mais gente.', 'Quero conversar mais.'],
  workGoalThought: ['Quero manter meu trabalho.', 'Preciso seguir trabalhando.'],
  wellbeingThought: ['Quero cuidar de mim.', 'Preciso ficar bem.'],
  workSoonThought: ['Está quase na hora do trabalho.', 'Meu trabalho começa logo.'],
} as const;

const ACTION_EVENT_PRESENTATION: Partial<Record<EventType, { symbol: string; reason: string }>> = {
  EATING_STARTED: { symbol: '🍴', reason: 'action_started:EAT' },
  WORK_STARTED: { symbol: '💼', reason: 'action_started:WORK' },
  FOOD_PURCHASE_STARTED: { symbol: '🛒', reason: 'action_started:BUY_FOOD' },
  REST_STARTED: { symbol: '◡', reason: 'action_started:REST' },
  SLEEP_STARTED: { symbol: 'Zz', reason: 'action_started:SLEEP' },
  SOCIAL_APPROACH_STARTED: { symbol: '💬', reason: 'action_started:SOCIALIZE' },
  CONVERSATION_STARTED: { symbol: '💬', reason: 'conversation_started' },
};

const IMPORTANT_EVENT_PRIORITY: Partial<Record<EventType, number>> = {
  ROMANTIC_RELATIONSHIP_STARTED: 500,
  ROMANTIC_RELATIONSHIP_ENDED: 500,
  MUTUAL_ROMANTIC_INTEREST_FORMED: 480,
  MUTUAL_ROMANTIC_INTEREST_ENDED: 470,
  ROMANTIC_INTEREST_FORMED: 455,
  ROMANTIC_INTEREST_ENDED: 445,
  FRIENDSHIP_FORMED: 440,
  FRIENDSHIP_ENDED: 430,
  RIVALRY_FORMED: 440,
  RIVALRY_ENDED: 430,
  GOAL_COMPLETED: 420,
  HOME_CHANGED: 415,
  RECURRING_EXPENSE_MISSED: 410,
};

const GOAL_THOUGHTS: Record<PersonalGoalType, readonly string[]> = {
  BUILD_SAVINGS: VISUAL_COMMUNICATION_TEMPLATES.savingsThought,
  SOCIAL_CONNECTION: VISUAL_COMMUNICATION_TEMPLATES.socialGoalThought,
  EXPLORE_SOCIAL_NETWORK: VISUAL_COMMUNICATION_TEMPLATES.socialGoalThought,
  WORK_STABILITY: VISUAL_COMMUNICATION_TEMPLATES.workGoalThought,
  PERSONAL_WELLBEING: VISUAL_COMMUNICATION_TEMPLATES.wellbeingThought,
};

function stableHash(parts: readonly (string | number)[]): number {
  let value = 2_166_136_261;
  for (const character of parts.join('|')) {
    value ^= character.charCodeAt(0);
    value = Math.imul(value, 16_777_619) >>> 0;
  }
  return value;
}

function deterministicTemplate(
  templates: readonly string[],
  identity: readonly (string | number)[],
): { text: string; index: number } {
  const index = stableHash(identity) % templates.length;
  return { text: templates[index] ?? templates[0] ?? '', index };
}

function worldMinutes(snapshot: WorldSnapshot): number {
  return (snapshot.time.day - 1) * 1_440 + snapshot.time.hour * 60 + snapshot.time.minute;
}

function agentName(snapshot: WorldSnapshot, agentId: string): string {
  return snapshot.agents.find((agent) => agent.id === agentId)?.name ?? 'outro morador';
}

function boundedText(text: string, maximum: number): string {
  if (text.length <= maximum) return text;
  const shortened = text.slice(0, Math.max(1, maximum - 1)).trimEnd();
  return `${shortened}…`;
}

function eventIdentity(event: WorldEvent, context: string): (string | number)[] {
  return [event.id, event.type, event.sequence, ...event.agent_ids, context];
}

function meanParticipantMood(event: WorldEvent, snapshot: WorldSnapshot): number {
  const moods = event.agent_ids
    .map((id) => snapshot.agents.find((agent) => agent.id === id)?.mood)
    .filter((mood): mood is number => mood !== undefined);
  return moods.length > 0 ? moods.reduce((total, mood) => total + mood, 0) / moods.length : 0;
}

function message(
  event: WorldEvent,
  nowMs: number,
  kind: VisualCommunicationKind,
  tone: VisualCommunicationTone,
  symbol: string,
  text: string | null,
  templateId: string,
  priority: number,
  reason: string,
  durationMs: number,
  anchorAgentIds = event.agent_ids,
  phases: VisualCommunicationPhase[] = [],
): VisualCommunicationMessage {
  return {
    id: `communication:${event.id}:${kind}`,
    kind,
    tone,
    symbol,
    text,
    phases,
    anchorAgentIds: [...anchorAgentIds],
    sourceEventId: event.id,
    sourceType: event.type,
    templateId,
    priority,
    reason,
    startedAtMs: nowMs,
    expiresAtMs: nowMs + durationMs,
    durationMs,
  };
}

function directorBoost(
  event: WorldEvent,
  director: VisualCommunicationDirectorContext | null,
): number {
  if (director?.eventId !== event.id) return 0;
  return director.presentationLevel === 'HIGHLIGHT' ? 35 : director.presentationLevel === 'FOCUS' ? 25 : 10;
}

function conversationMessage(
  event: WorldEvent,
  snapshot: WorldSnapshot,
  nowMs: number,
  boost: number,
  parameters: VisualCommunicationParameters,
): VisualCommunicationMessage {
  const affinityDelta = Number(event.metadata.affinity_delta ?? 0);
  const tone: VisualCommunicationTone = affinityDelta > 0.25
    ? 'positive'
    : affinityDelta < -0.25
      ? 'negative'
      : 'neutral';
  const symbol = tone === 'positive' ? '💬🙂' : tone === 'negative' ? '💬😠' : '💬';
  const relationshipBefore = String(event.metadata.relationship_state_before ?? 'NEUTRAL');
  const relationshipAfter = String(event.metadata.relationship_state_after ?? 'NEUTRAL');
  const pairHasRomance = snapshot.romantic_interests.some((interest) => (
    event.agent_ids.includes(interest.source_agent_id)
    && event.agent_ids.includes(interest.target_agent_id)
    && interest.state === 'INTERESTED'
  )) || snapshot.romantic_relationships.some((relationship) => (
    relationship.state === 'DATING'
    && event.agent_ids.includes(relationship.agent_a)
    && event.agent_ids.includes(relationship.agent_b)
  ));
  const contextuallyRelevant = relationshipBefore !== 'NEUTRAL'
    || relationshipAfter !== 'NEUTRAL'
    || pairHasRomance
    || boost > 0;
  const materiallySignificant = Math.abs(affinityDelta) >= 1.2;
  const sampled = stableHash(eventIdentity(event, tone)) % 3 === 0;
  if (!contextuallyRelevant && !materiallySignificant && !sampled) {
    return message(
      event, nowMs, 'ICON', tone, symbol, null, `conversation-${tone}-icon`,
      300 + boost, `affinity_delta:${affinityDelta.toFixed(2)}`,
      parameters.interactionDurationMs,
    );
  }

  const mood = meanParticipantMood(event, snapshot);
  const firstTemplates = tone === 'positive'
    ? VISUAL_COMMUNICATION_TEMPLATES.conversationPositiveA
    : tone === 'negative'
      ? VISUAL_COMMUNICATION_TEMPLATES.conversationNegativeA
      : VISUAL_COMMUNICATION_TEMPLATES.conversationNeutralA;
  const secondTemplates = tone === 'positive'
    ? VISUAL_COMMUNICATION_TEMPLATES.conversationPositiveB
    : tone === 'negative'
      ? VISUAL_COMMUNICATION_TEMPLATES.conversationNegativeB
      : VISUAL_COMMUNICATION_TEMPLATES.conversationNeutralB;
  const moodContext = mood < -20 ? 'contained' : mood > 20 ? 'warm' : 'neutral';
  const first = deterministicTemplate(firstTemplates, eventIdentity(event, `${tone}:${moodContext}:a`));
  const second = deterministicTemplate(secondTemplates, eventIdentity(event, `${tone}:${moodContext}:b`));
  const firstAgentId = event.agent_ids[0] ?? null;
  const secondAgentId = event.agent_ids[1] ?? firstAgentId;
  const phases: VisualCommunicationPhase[] = [
    { startsAtMs: 0, endsAtMs: 1_850, text: first.text, speakerAgentId: firstAgentId },
    { startsAtMs: 2_050, endsAtMs: 3_900, text: second.text, speakerAgentId: secondAgentId },
  ];
  return message(
    event, nowMs, 'DIALOGUE', tone, symbol, first.text,
    `conversation-${tone}-${first.index}-${second.index}-${moodContext}`,
    330 + boost,
    `affinity_delta:${affinityDelta.toFixed(2)};context:${contextuallyRelevant};sampled:${sampled}`,
    parameters.dialogueDurationMs,
    event.agent_ids,
    phases,
  );
}

function importantEventMessage(
  event: WorldEvent,
  snapshot: WorldSnapshot,
  nowMs: number,
  boost: number,
  parameters: VisualCommunicationParameters,
): VisualCommunicationMessage | null {
  const priority = (IMPORTANT_EVENT_PRIORITY[event.type] ?? 0) + boost;
  const template = (
    templates: readonly string[],
    context: string,
    kind: VisualCommunicationKind,
    tone: VisualCommunicationTone,
    symbol: string,
    anchorAgentIds = event.agent_ids,
  ): VisualCommunicationMessage => {
    const selected = deterministicTemplate(templates, eventIdentity(event, context));
    return message(
      event, nowMs, kind, tone, symbol,
      boundedText(selected.text, parameters.maximumTextLength),
      `${context}-${selected.index}`, priority, `structured_event:${event.type}`,
      parameters.importantDurationMs, anchorAgentIds,
    );
  };

  switch (event.type) {
    case 'FRIENDSHIP_FORMED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.friendship, 'friendship-formed', 'SHARED', 'positive', '🤝');
    case 'FRIENDSHIP_ENDED':
      return template(['Amizade encerrada', 'A amizade esfriou'], 'friendship-ended', 'SHARED', 'warning', '↘');
    case 'RIVALRY_FORMED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.rivalry, 'rivalry-formed', 'SHARED', 'negative', '⚔');
    case 'RIVALRY_ENDED':
      return template(['Rivalidade encerrada', 'Fizeram as pazes'], 'rivalry-ended', 'SHARED', 'positive', '◇');
    case 'ROMANTIC_INTEREST_FORMED': {
      const sourceId = String(event.metadata.source_agent_id ?? event.agent_ids[0] ?? '');
      const targetId = String(event.metadata.target_agent_id ?? event.agent_ids[1] ?? '');
      const selected = deterministicTemplate(
        VISUAL_COMMUNICATION_TEMPLATES.interest,
        eventIdentity(event, 'interest-formed'),
      );
      const text = selected.text.replace('{name}', agentName(snapshot, targetId));
      return message(
        event, nowMs, 'THOUGHT', 'romantic', '💕',
        boundedText(text, parameters.maximumTextLength),
        `interest-formed-${selected.index}`, priority,
        `directional_interest:${sourceId}->${targetId}`,
        parameters.importantDurationMs, sourceId ? [sourceId] : [],
      );
    }
    case 'ROMANTIC_INTEREST_ENDED': {
      const sourceId = String(event.metadata.source_agent_id ?? event.agent_ids[0] ?? '');
      return template(['Meu interesse mudou', 'Quero seguir em frente'], 'interest-ended', 'THOUGHT', 'warning', '·', sourceId ? [sourceId] : []);
    }
    case 'MUTUAL_ROMANTIC_INTEREST_FORMED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.mutualInterest, 'mutual-interest-formed', 'SHARED', 'romantic', '💕');
    case 'MUTUAL_ROMANTIC_INTEREST_ENDED':
      return template(['O interesse mútuo terminou', 'O interesse deixou de ser mútuo'], 'mutual-interest-ended', 'SHARED', 'warning', '◇');
    case 'ROMANTIC_RELATIONSHIP_STARTED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.datingStarted, 'dating-started', 'SHARED', 'romantic', '♥');
    case 'ROMANTIC_RELATIONSHIP_ENDED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.datingEnded, 'dating-ended', 'SHARED', 'negative', '♡');
    case 'GOAL_COMPLETED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.goalCompleted, 'goal-completed', 'THOUGHT', 'goal', '🎯');
    case 'HOME_CHANGED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.homeChanged, 'home-changed', 'THOUGHT', 'positive', '🏠');
    case 'RECURRING_EXPENSE_MISSED':
      return template(VISUAL_COMMUNICATION_TEMPLATES.expenseMissed, 'expense-missed', 'THOUGHT', 'warning', '💸');
    default:
      return null;
  }
}

export function communicationForEvent(
  event: WorldEvent,
  snapshot: WorldSnapshot,
  nowMs: number,
  director: VisualCommunicationDirectorContext | null = null,
  parameters = VISUAL_COMMUNICATION_PARAMETERS,
): VisualCommunicationMessage | null {
  const boost = directorBoost(event, director);
  if (event.type === 'AFFINITY_CHANGED') {
    return conversationMessage(event, snapshot, nowMs, boost, parameters);
  }
  const important = importantEventMessage(event, snapshot, nowMs, boost, parameters);
  if (important) return important;
  const action = ACTION_EVENT_PRESENTATION[event.type];
  if (!action) return null;
  return message(
    event, nowMs, 'ICON', 'routine', action.symbol, null,
    action.reason, 100 + boost, action.reason, parameters.actionDurationMs,
  );
}

interface ThoughtCandidate {
  text: string;
  templateId: string;
  priority: number;
  reason: string;
}

export function thoughtCandidateForAgent(
  agent: AgentState,
  snapshot: WorldSnapshot,
): ThoughtCandidate | null {
  const candidates: ThoughtCandidate[] = [];
  if (agent.hunger >= 75 && agent.current_action !== 'EAT') {
    const selected = deterministicTemplate(VISUAL_COMMUNICATION_TEMPLATES.hungerThought, [agent.id, 'hunger', Math.floor(agent.hunger / 5)]);
    candidates.push({ text: selected.text, templateId: `thought-hunger-${selected.index}`, priority: 265, reason: `hunger:${agent.hunger.toFixed(1)}` });
  }
  if (agent.energy <= 30 && agent.current_action !== 'REST' && agent.current_action !== 'SLEEP') {
    const selected = deterministicTemplate(VISUAL_COMMUNICATION_TEMPLATES.energyThought, [agent.id, 'energy', Math.floor(agent.energy / 5)]);
    candidates.push({ text: selected.text, templateId: `thought-energy-${selected.index}`, priority: 260, reason: `energy:${agent.energy.toFixed(1)}` });
  }
  const directedInterest = snapshot.romantic_interests.find((interest) => (
    interest.source_agent_id === agent.id
    && interest.target_agent_id === agent.social_partner_id
    && interest.state === 'INTERESTED'
    && agent.current_action === 'SOCIALIZE'
  ));
  if (directedInterest) {
    const selected = deterministicTemplate(VISUAL_COMMUNICATION_TEMPLATES.interest, [agent.id, directedInterest.target_agent_id, 'active-interest']);
    candidates.push({
      text: selected.text.replace('{name}', agentName(snapshot, directedInterest.target_agent_id)),
      templateId: `thought-interest-${selected.index}`,
      priority: 245,
      reason: `active_directional_interest:${agent.id}->${directedInterest.target_agent_id}`,
    });
  }
  if (agent.financial_reserve_low || agent.financial_reserve_days <= 14) {
    const selected = deterministicTemplate(VISUAL_COMMUNICATION_TEMPLATES.savingsThought, [agent.id, 'financial-pressure']);
    candidates.push({ text: selected.text, templateId: `thought-finance-${selected.index}`, priority: 235, reason: `reserve_days:${agent.financial_reserve_days.toFixed(1)}` });
  }
  const minuteOfDay = snapshot.time.hour * 60 + snapshot.time.minute;
  const minutesUntilWork = agent.work_start_minute - minuteOfDay;
  if (minutesUntilWork >= 0 && minutesUntilWork <= 60 && agent.current_action !== 'WORK') {
    const selected = deterministicTemplate(VISUAL_COMMUNICATION_TEMPLATES.workSoonThought, [agent.id, snapshot.time.day, 'work-soon']);
    candidates.push({ text: selected.text, templateId: `thought-work-soon-${selected.index}`, priority: 220, reason: `work_in_minutes:${minutesUntilWork}` });
  }
  if (agent.personal_goal?.status === 'ACTIVE') {
    const selected = deterministicTemplate(GOAL_THOUGHTS[agent.personal_goal.type], [agent.id, agent.personal_goal.id, 'goal']);
    candidates.push({ text: selected.text, templateId: `thought-goal-${agent.personal_goal.type}-${selected.index}`, priority: 210, reason: `active_goal:${agent.personal_goal.type}` });
  }
  return candidates.sort((left, right) => right.priority - left.priority || left.templateId.localeCompare(right.templateId))[0] ?? null;
}

export function visibleCommunicationContent(
  communication: VisualCommunicationMessage,
  nowMs: number,
): { symbol: string; text: string | null; anchorAgentIds: string[] } {
  const elapsed = Math.max(0, nowMs - communication.startedAtMs);
  const phase = communication.phases.find((item) => elapsed >= item.startsAtMs && elapsed < item.endsAtMs);
  if (!phase) {
    return {
      symbol: communication.symbol,
      text: communication.phases.length > 0 ? null : communication.text,
      anchorAgentIds: communication.anchorAgentIds,
    };
  }
  return {
    symbol: communication.symbol,
    text: phase.text,
    anchorAgentIds: phase.speakerAgentId ? [phase.speakerAgentId] : communication.anchorAgentIds,
  };
}

export class VisualCommunicationLayer {
  private readonly parameters: VisualCommunicationParameters;
  private readonly active = new Map<string, VisualCommunicationMessage>();
  private readonly seenEventIds = new Set<string>();
  private readonly seenThoughtWindows = new Set<string>();
  private readonly lastThoughtAt = new Map<string, number>();
  private initialized = false;
  private lastDirectedEventId: string | null = null;
  private presented = 0;
  private droppedByLimit = 0;
  private replacedByPriority = 0;

  constructor(parameters = VISUAL_COMMUNICATION_PARAMETERS) {
    this.parameters = parameters;
  }

  initialize(snapshot: WorldSnapshot, nowMs: number): void {
    if (this.initialized) return;
    for (const event of snapshot.events) this.seenEventIds.add(event.id);
    this.initialized = true;
    this.considerThoughts(snapshot, nowMs);
  }

  ingestSnapshot(
    snapshot: WorldSnapshot,
    nowMs: number,
    director: VisualCommunicationDirectorContext | null = null,
  ): VisualCommunicationMessage[] {
    if (!this.initialized) this.initialize(snapshot, nowMs);
    this.advance(nowMs);
    const newEvents = snapshot.events
      .filter((event) => !this.seenEventIds.has(event.id))
      .sort((left, right) => left.sequence - right.sequence);
    for (const event of newEvents) {
      this.seenEventIds.add(event.id);
      const candidate = communicationForEvent(event, snapshot, nowMs, director, this.parameters);
      if (candidate) this.admit(candidate, nowMs);
    }

    if (director && director.eventId !== this.lastDirectedEventId) {
      this.lastDirectedEventId = director.eventId;
      const event = snapshot.events.find((item) => item.id === director.eventId);
      if (event) {
        const promoted = communicationForEvent(event, snapshot, nowMs, director, this.parameters);
        if (promoted) this.admit(promoted, nowMs);
      }
    }
    if (!director) this.lastDirectedEventId = null;
    this.considerThoughts(snapshot, nowMs);
    this.boundSeenEvents(snapshot.events);
    return this.messages(nowMs);
  }

  advance(nowMs: number): VisualCommunicationMessage[] {
    for (const [id, communication] of this.active) {
      if (communication.expiresAtMs <= nowMs) this.active.delete(id);
    }
    return this.messages(nowMs);
  }

  messages(nowMs: number): VisualCommunicationMessage[] {
    return [...this.active.values()]
      .filter((communication) => communication.expiresAtMs > nowMs)
      .sort((left, right) => right.priority - left.priority || left.id.localeCompare(right.id));
  }

  diagnostics(nowMs: number): VisualCommunicationDiagnostics {
    return {
      active: this.messages(nowMs).map((item) => ({
        id: item.id,
        kind: item.kind,
        sourceType: item.sourceType,
        templateId: item.templateId,
        priority: item.priority,
        durationMs: item.durationMs,
        reason: item.reason,
      })),
      presented: this.presented,
      droppedByLimit: this.droppedByLimit,
      replacedByPriority: this.replacedByPriority,
    };
  }

  destroy(): void {
    this.active.clear();
    this.seenEventIds.clear();
    this.seenThoughtWindows.clear();
    this.lastThoughtAt.clear();
  }

  private considerThoughts(snapshot: WorldSnapshot, nowMs: number): void {
    const simulatedMinutes = worldMinutes(snapshot);
    const window = Math.floor(simulatedMinutes / this.parameters.thoughtWindowMinutes);
    const candidates = snapshot.agents
      .filter((agent) => stableHash([snapshot.seed, agent.id, window, 'thought-window']) % 4 === 0)
      .map((agent) => ({ agent, thought: thoughtCandidateForAgent(agent, snapshot) }))
      .filter((item): item is { agent: AgentState; thought: ThoughtCandidate } => item.thought !== null)
      .sort((left, right) => right.thought.priority - left.thought.priority || left.agent.id.localeCompare(right.agent.id));

    for (const { agent, thought } of candidates) {
      const windowKey = `${agent.id}:${window}`;
      if (this.seenThoughtWindows.has(windowKey)) continue;
      this.seenThoughtWindows.add(windowKey);
      const lastThought = this.lastThoughtAt.get(agent.id) ?? Number.NEGATIVE_INFINITY;
      if (simulatedMinutes - lastThought < this.parameters.thoughtCooldownMinutes) continue;
      const communication: VisualCommunicationMessage = {
        id: `communication:thought:${windowKey}`,
        kind: 'THOUGHT', tone: thought.priority >= 260 ? 'warning' : thought.priority >= 230 ? 'goal' : 'neutral',
        symbol: '💭', text: boundedText(thought.text, this.parameters.maximumTextLength), phases: [],
        anchorAgentIds: [agent.id], sourceEventId: null, sourceType: 'AGENT_STATE',
        templateId: thought.templateId, priority: thought.priority, reason: thought.reason,
        startedAtMs: nowMs, expiresAtMs: nowMs + this.parameters.thoughtDurationMs,
        durationMs: this.parameters.thoughtDurationMs,
      };
      if (this.admit(communication, nowMs)) this.lastThoughtAt.set(agent.id, simulatedMinutes);
    }
    if (this.seenThoughtWindows.size > 200) {
      const minimumWindow = window - 4;
      for (const key of this.seenThoughtWindows) {
        const seenWindow = Number(key.split(':').at(-1));
        if (seenWindow < minimumWindow) this.seenThoughtWindows.delete(key);
      }
    }
  }

  private admit(candidate: VisualCommunicationMessage, nowMs: number): boolean {
    this.advance(nowMs);
    const existing = this.active.get(candidate.id);
    if (existing) {
      if (candidate.priority > existing.priority) {
        this.active.set(candidate.id, candidate);
        this.replacedByPriority += 1;
      }
      return true;
    }
    const textual = candidate.kind !== 'ICON';
    const competing = this.messages(nowMs).filter((item) => (
      item.kind !== 'ICON'
      && item.anchorAgentIds.some((agentId) => candidate.anchorAgentIds.includes(agentId))
    ));
    if (textual && competing.length > 0) {
      const stronger = competing.find((item) => item.priority >= candidate.priority);
      if (stronger) {
        this.droppedByLimit += 1;
        return false;
      }
      for (const item of competing) this.active.delete(item.id);
      this.replacedByPriority += competing.length;
    }

    const sameKind = this.messages(nowMs).filter((item) => (item.kind === 'ICON') === (candidate.kind === 'ICON'));
    const limit = textual ? this.parameters.maximumTextBubbles : this.parameters.maximumIconBubbles;
    if (sameKind.length >= limit) {
      const weakest = [...sameKind].sort((left, right) => left.priority - right.priority || right.id.localeCompare(left.id))[0];
      if (!weakest || weakest.priority >= candidate.priority) {
        this.droppedByLimit += 1;
        return false;
      }
      this.active.delete(weakest.id);
      this.replacedByPriority += 1;
    }
    this.active.set(candidate.id, candidate);
    this.presented += 1;
    return true;
  }

  private boundSeenEvents(events: readonly WorldEvent[]): void {
    if (this.seenEventIds.size <= 512) return;
    const retained = new Set(events.map((event) => event.id));
    this.seenEventIds.clear();
    for (const id of retained) this.seenEventIds.add(id);
  }
}
