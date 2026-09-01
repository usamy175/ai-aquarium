import type {
  ScoredEvent,
  StoryCategory,
  StoryThread,
  WorldEvent,
} from '../types';

export type PresentationLevel = 'IGNORE' | 'CARD' | 'FOCUS' | 'HIGHLIGHT';
export type DirectorFocus = 'NONE' | 'AGENTS' | 'LOCATION';
export type MomentRelation =
  | 'NONE'
  | 'STARTED'
  | 'QUEUED'
  | 'STARTED_AFTER_QUEUE'
  | 'PREEMPTED_CURRENT'
  | 'SAME_THREAD_EXTENSION'
  | 'ATTENTION_BUDGET_DROP';
export type DirectorEndReason = 'NONE' | 'COMPLETED' | 'MANUAL_OVERRIDE' | 'DISABLED';
export type ManualOverrideReason = 'PAN' | 'ZOOM' | 'SELECT_AGENT' | 'FOLLOW' | 'OVERVIEW' | 'LOCATION';
export type DirectorDecisionReason =
  | 'BELOW_PRESENTATION_THRESHOLD'
  | 'SCORE_CARD_THRESHOLD'
  | 'SCORE_FOCUS_THRESHOLD'
  | 'SCORE_HIGHLIGHT_THRESHOLD'
  | 'NO_VISUAL_TARGET'
  | 'RECENT_CATEGORY_DIVERSITY'
  | 'ACTIVE_THREAD_RELEVANCE'
  | 'SAME_THREAD_CONTINUITY'
  | 'CLEAR_PREEMPTION_MARGIN'
  | 'CURRENT_MOMENT_PROTECTED'
  | 'QUEUE_CAPACITY_REACHED'
  | 'DIRECTOR_DISABLED'
  | 'MANUAL_OVERRIDE_ACTIVE';

export interface DirectedMoment {
  eventId: string;
  eventType: ScoredEvent['event_type'];
  eventSequence: number;
  score: number;
  category: StoryCategory;
  participantIds: string[];
  locationId: string | null;
  storyThreadId: string | null;
  simulatedTimestamp: number;
  presentationLevel: PresentationLevel;
  suggestedFocus: DirectorFocus;
  suggestedDurationMs: number;
  attentionPriority: number;
  decisionReasons: DirectorDecisionReason[];
  relationToCurrent: MomentRelation;
}

export interface DirectorEventInput {
  scoredEvent: ScoredEvent;
  sourceEvent: WorldEvent | null;
  storyThread: StoryThread | null;
}

export interface DirectorMetrics {
  received: number;
  ignored: number;
  cards: number;
  focuses: number;
  highlights: number;
  preemptions: number;
  sameThreadExtensions: number;
  attentionBudgetDrops: number;
  momentsStarted: number;
  totalPresentationDurationMs: number;
  manualOverrides: number;
  presentedByCategory: Partial<Record<StoryCategory, number>>;
  presentedByLevelAndCategory: Partial<Record<StoryCategory, Partial<Record<PresentationLevel, number>>>>;
}

export interface DirectorState {
  enabled: boolean;
  current: DirectedMoment | null;
  queue: DirectedMoment[];
  history: DirectedMoment[];
  currentStartedAtMs: number | null;
  currentEndsAtMs: number | null;
  currentMaximumEndsAtMs: number | null;
  currentExtensionCount: number;
  cooldownUntilMs: number;
  manualOverrideUntilMs: number;
  lastManualOverrideReason: ManualOverrideReason | null;
  lastPresentedCategoryAt: Partial<Record<StoryCategory, number>>;
  lastEndReason: DirectorEndReason;
  overviewReturnCount: number;
  metrics: DirectorMetrics;
}

export interface DirectorParameters {
  cardThreshold: number;
  focusThreshold: number;
  highlightThreshold: number;
  preemptionMargin: number;
  queueLimit: number;
  historyLimit: number;
  ignoredHistoryLimit: number;
  interMomentCooldownMs: number;
  manualOverrideCooldownMs: number;
  categoryDiversityWindowMinutes: number;
  sameThreadExtensionMs: number;
  sameThreadExtensionLimit: number;
  maximumMomentDurationMs: number;
}

export const DIRECTOR_PARAMETERS: DirectorParameters = {
  cardThreshold: 45,
  focusThreshold: 65,
  highlightThreshold: 80,
  preemptionMargin: 20,
  queueLimit: 4,
  historyLimit: 30,
  ignoredHistoryLimit: 8,
  interMomentCooldownMs: 2_500,
  manualOverrideCooldownMs: 12_000,
  categoryDiversityWindowMinutes: 12 * 60,
  sameThreadExtensionMs: 2_000,
  sameThreadExtensionLimit: 2,
  maximumMomentDurationMs: 15_000,
};

const LEVEL_DURATION_MS: Record<PresentationLevel, number> = {
  IGNORE: 0,
  CARD: 5_000,
  FOCUS: 7_000,
  HIGHLIGHT: 9_000,
};

const LEVEL_MINIMUM_EXPOSURE_MS: Record<PresentationLevel, number> = {
  IGNORE: 0,
  CARD: 2_500,
  FOCUS: 3_500,
  HIGHLIGHT: 4_500,
};

const LEVEL_RANK: Record<PresentationLevel, number> = {
  IGNORE: 0,
  CARD: 1,
  FOCUS: 2,
  HIGHLIGHT: 3,
};

function emptyMetrics(): DirectorMetrics {
  return {
    received: 0,
    ignored: 0,
    cards: 0,
    focuses: 0,
    highlights: 0,
    preemptions: 0,
    sameThreadExtensions: 0,
    attentionBudgetDrops: 0,
    momentsStarted: 0,
    totalPresentationDurationMs: 0,
    manualOverrides: 0,
    presentedByCategory: {},
    presentedByLevelAndCategory: {},
  };
}

export function createDirectorState(enabled = true): DirectorState {
  return {
    enabled,
    current: null,
    queue: [],
    history: [],
    currentStartedAtMs: null,
    currentEndsAtMs: null,
    currentMaximumEndsAtMs: null,
    currentExtensionCount: 0,
    cooldownUntilMs: 0,
    manualOverrideUntilMs: 0,
    lastManualOverrideReason: null,
    lastPresentedCategoryAt: {},
    lastEndReason: 'NONE',
    overviewReturnCount: 0,
    metrics: emptyMetrics(),
  };
}

function cloneState(state: DirectorState): DirectorState {
  return {
    ...state,
    queue: [...state.queue],
    history: [...state.history],
    lastPresentedCategoryAt: { ...state.lastPresentedCategoryAt },
    metrics: {
      ...state.metrics,
      presentedByCategory: { ...state.metrics.presentedByCategory },
      presentedByLevelAndCategory: Object.fromEntries(
        Object.entries(state.metrics.presentedByLevelAndCategory)
          .map(([category, counts]) => [category, { ...counts }]),
      ),
    },
  };
}

function historyWith(
  state: DirectorState,
  moment: DirectedMoment,
  parameters: DirectorParameters,
): void {
  const existingIndex = state.history.findIndex((item) => item.eventId === moment.eventId);
  if (existingIndex >= 0) state.history.splice(existingIndex, 1);
  state.history.unshift(moment);
  const ignoredIds = new Set(
    state.history
      .filter((item) => item.presentationLevel === 'IGNORE')
      .slice(parameters.ignoredHistoryLimit)
      .map((item) => item.eventId),
  );
  state.history = state.history
    .filter((item) => !ignoredIds.has(item.eventId))
    .slice(0, parameters.historyLimit);
}

function levelForScore(score: number, parameters: DirectorParameters): PresentationLevel {
  if (score >= parameters.highlightThreshold) return 'HIGHLIGHT';
  if (score >= parameters.focusThreshold) return 'FOCUS';
  if (score >= parameters.cardThreshold) return 'CARD';
  return 'IGNORE';
}

function thresholdReason(level: PresentationLevel): DirectorDecisionReason {
  if (level === 'HIGHLIGHT') return 'SCORE_HIGHLIGHT_THRESHOLD';
  if (level === 'FOCUS') return 'SCORE_FOCUS_THRESHOLD';
  if (level === 'CARD') return 'SCORE_CARD_THRESHOLD';
  return 'BELOW_PRESENTATION_THRESHOLD';
}

function lowerLevel(level: PresentationLevel): PresentationLevel {
  if (level === 'HIGHLIGHT') return 'FOCUS';
  if (level === 'FOCUS') return 'CARD';
  return level;
}

function visualFocus(input: DirectorEventInput): DirectorFocus {
  if (input.scoredEvent.participant_ids.length > 0) return 'AGENTS';
  if (input.sourceEvent?.location_id) return 'LOCATION';
  return 'NONE';
}

function makeMoment(
  input: DirectorEventInput,
  state: DirectorState,
  parameters: DirectorParameters,
): DirectedMoment {
  let presentationLevel = levelForScore(input.scoredEvent.score, parameters);
  const visualTarget = visualFocus(input);
  const decisionReasons: DirectorDecisionReason[] = [thresholdReason(presentationLevel)];
  let attentionPriority = input.scoredEvent.score;

  if (input.storyThread?.active && input.storyThread.event_count > 1) {
    attentionPriority += Math.min(4, input.storyThread.event_count - 1);
    decisionReasons.push('ACTIVE_THREAD_RELEVANCE');
  }

  const lastCategoryAt = state.lastPresentedCategoryAt[input.scoredEvent.category];
  const sameCurrentThread = Boolean(
    input.scoredEvent.story_thread_id
      && input.scoredEvent.story_thread_id === state.current?.storyThreadId,
  );
  if (
    presentationLevel !== 'IGNORE'
    && presentationLevel !== 'CARD'
    && lastCategoryAt !== undefined
    && input.scoredEvent.world_timestamp - lastCategoryAt < parameters.categoryDiversityWindowMinutes
    && !sameCurrentThread
  ) {
    presentationLevel = lowerLevel(presentationLevel);
    attentionPriority -= 8;
    decisionReasons.push('RECENT_CATEGORY_DIVERSITY');
  }

  if (visualTarget === 'NONE' && LEVEL_RANK[presentationLevel] > LEVEL_RANK.CARD) {
    presentationLevel = 'CARD';
    decisionReasons.push('NO_VISUAL_TARGET');
  }
  const suggestedFocus = LEVEL_RANK[presentationLevel] >= LEVEL_RANK.FOCUS
    ? visualTarget
    : 'NONE';

  return {
    eventId: input.scoredEvent.event_id,
    eventType: input.scoredEvent.event_type,
    eventSequence: input.scoredEvent.event_sequence,
    score: input.scoredEvent.score,
    category: input.scoredEvent.category,
    participantIds: [...input.scoredEvent.participant_ids],
    locationId: input.sourceEvent?.location_id ?? null,
    storyThreadId: input.scoredEvent.story_thread_id,
    simulatedTimestamp: input.scoredEvent.world_timestamp,
    presentationLevel,
    suggestedFocus,
    suggestedDurationMs: LEVEL_DURATION_MS[presentationLevel],
    attentionPriority: Number(attentionPriority.toFixed(2)),
    decisionReasons,
    relationToCurrent: 'NONE',
  };
}

function countPresentation(state: DirectorState, moment: DirectedMoment): void {
  if (moment.presentationLevel === 'CARD') state.metrics.cards += 1;
  if (moment.presentationLevel === 'FOCUS') state.metrics.focuses += 1;
  if (moment.presentationLevel === 'HIGHLIGHT') state.metrics.highlights += 1;
  state.metrics.presentedByCategory[moment.category] = (
    state.metrics.presentedByCategory[moment.category] ?? 0
  ) + 1;
  const levelCounts = state.metrics.presentedByLevelAndCategory[moment.category] ?? {};
  levelCounts[moment.presentationLevel] = (levelCounts[moment.presentationLevel] ?? 0) + 1;
  state.metrics.presentedByLevelAndCategory[moment.category] = levelCounts;
}

function startMoment(
  state: DirectorState,
  moment: DirectedMoment,
  nowMs: number,
  relation: MomentRelation,
  parameters: DirectorParameters,
): void {
  const started = { ...moment, relationToCurrent: relation };
  state.current = started;
  state.currentStartedAtMs = nowMs;
  state.currentEndsAtMs = nowMs + started.suggestedDurationMs;
  state.currentMaximumEndsAtMs = nowMs + parameters.maximumMomentDurationMs;
  state.currentExtensionCount = 0;
  state.lastEndReason = 'NONE';
  state.lastPresentedCategoryAt[started.category] = started.simulatedTimestamp;
  state.metrics.momentsStarted += 1;
  state.metrics.totalPresentationDurationMs += started.suggestedDurationMs;
  countPresentation(state, started);
  historyWith(state, started, parameters);
}

function markIgnored(
  state: DirectorState,
  moment: DirectedMoment,
  reason: DirectorDecisionReason,
  relation: MomentRelation,
  parameters: DirectorParameters,
): void {
  const ignored = {
    ...moment,
    presentationLevel: 'IGNORE' as const,
    suggestedDurationMs: 0,
    decisionReasons: [...moment.decisionReasons, reason],
    relationToCurrent: relation,
  };
  state.metrics.ignored += 1;
  historyWith(state, ignored, parameters);
}

function queueMoment(
  state: DirectorState,
  moment: DirectedMoment,
  parameters: DirectorParameters,
): void {
  if (state.queue.some((queued) => queued.eventId === moment.eventId)) return;
  const queued = {
    ...moment,
    decisionReasons: [...moment.decisionReasons, 'CURRENT_MOMENT_PROTECTED' as const],
    relationToCurrent: 'QUEUED' as const,
  };
  if (state.queue.length >= parameters.queueLimit) {
    const lowest = [...state.queue].sort((left, right) => (
      left.attentionPriority - right.attentionPriority
      || right.eventSequence - left.eventSequence
    ))[0];
    if (lowest && queued.attentionPriority > lowest.attentionPriority) {
      state.queue = state.queue.filter((item) => item.eventId !== lowest.eventId);
      markIgnored(state, lowest, 'QUEUE_CAPACITY_REACHED', 'ATTENTION_BUDGET_DROP', parameters);
      state.metrics.attentionBudgetDrops += 1;
    } else {
      markIgnored(state, queued, 'QUEUE_CAPACITY_REACHED', 'ATTENTION_BUDGET_DROP', parameters);
      state.metrics.attentionBudgetDrops += 1;
      return;
    }
  }
  state.queue.push(queued);
  state.queue.sort((left, right) => (
    right.attentionPriority - left.attentionPriority
    || left.eventSequence - right.eventSequence
  ));
  historyWith(state, queued, parameters);
}

function extendSameThread(
  state: DirectorState,
  incoming: DirectedMoment,
  nowMs: number,
  parameters: DirectorParameters,
): boolean {
  if (
    !state.current
    || !incoming.storyThreadId
    || incoming.storyThreadId !== state.current.storyThreadId
    || state.currentExtensionCount >= parameters.sameThreadExtensionLimit
    || state.currentMaximumEndsAtMs === null
    || state.currentEndsAtMs === null
  ) return false;

  const extendedBy = Math.max(
    0,
    Math.min(
      parameters.sameThreadExtensionMs,
      state.currentMaximumEndsAtMs - Math.max(nowMs, state.currentEndsAtMs),
    ),
  );
  if (extendedBy <= 0) return false;
  const updated = {
    ...incoming,
    decisionReasons: [...incoming.decisionReasons, 'SAME_THREAD_CONTINUITY' as const],
    relationToCurrent: 'SAME_THREAD_EXTENSION' as const,
  };
  state.current = updated;
  state.currentEndsAtMs = Math.max(nowMs, state.currentEndsAtMs) + extendedBy;
  state.currentExtensionCount += 1;
  state.lastPresentedCategoryAt[updated.category] = updated.simulatedTimestamp;
  state.metrics.sameThreadExtensions += 1;
  state.metrics.totalPresentationDurationMs += extendedBy;
  countPresentation(state, updated);
  historyWith(state, updated, parameters);
  return true;
}

function canPreempt(
  state: DirectorState,
  incoming: DirectedMoment,
  nowMs: number,
  parameters: DirectorParameters,
): boolean {
  if (!state.current || state.currentStartedAtMs === null) return false;
  const protectedUntil = state.currentStartedAtMs
    + LEVEL_MINIMUM_EXPOSURE_MS[state.current.presentationLevel];
  return nowMs >= protectedUntil
    && LEVEL_RANK[incoming.presentationLevel] > LEVEL_RANK[state.current.presentationLevel]
    && incoming.score - state.current.score >= parameters.preemptionMargin;
}

export function ingestDirectorEvents(
  previous: DirectorState,
  inputs: readonly DirectorEventInput[],
  nowMs: number,
  parameters = DIRECTOR_PARAMETERS,
): DirectorState {
  const state = cloneState(advanceDirector(previous, nowMs, parameters));
  const ordered = [...inputs].sort((left, right) => (
    left.scoredEvent.event_sequence - right.scoredEvent.event_sequence
  ));

  for (const input of ordered) {
    state.metrics.received += 1;
    const moment = makeMoment(input, state, parameters);
    if (!state.enabled) {
      markIgnored(state, moment, 'DIRECTOR_DISABLED', 'NONE', parameters);
      continue;
    }
    if (nowMs < state.manualOverrideUntilMs) {
      markIgnored(state, moment, 'MANUAL_OVERRIDE_ACTIVE', 'ATTENTION_BUDGET_DROP', parameters);
      state.metrics.attentionBudgetDrops += 1;
      continue;
    }
    if (moment.presentationLevel === 'IGNORE') {
      state.metrics.ignored += 1;
      historyWith(state, moment, parameters);
      continue;
    }
    if (!state.current && nowMs >= state.cooldownUntilMs) {
      startMoment(state, moment, nowMs, 'STARTED', parameters);
      continue;
    }
    if (extendSameThread(state, moment, nowMs, parameters)) continue;
    if (canPreempt(state, moment, nowMs, parameters)) {
      state.metrics.preemptions += 1;
      const preempting = {
        ...moment,
        decisionReasons: [...moment.decisionReasons, 'CLEAR_PREEMPTION_MARGIN' as const],
      };
      startMoment(state, preempting, nowMs, 'PREEMPTED_CURRENT', parameters);
      continue;
    }
    queueMoment(state, moment, parameters);
  }
  return state;
}

export function advanceDirector(
  previous: DirectorState,
  nowMs: number,
  parameters = DIRECTOR_PARAMETERS,
): DirectorState {
  const state = cloneState(previous);
  if (!state.enabled || nowMs < state.manualOverrideUntilMs) return state;
  if (state.manualOverrideUntilMs > 0) {
    state.manualOverrideUntilMs = 0;
    state.lastEndReason = 'NONE';
  }
  if (state.current && state.currentEndsAtMs !== null && nowMs >= state.currentEndsAtMs) {
    state.current = null;
    state.currentStartedAtMs = null;
    state.currentEndsAtMs = null;
    state.currentMaximumEndsAtMs = null;
    state.currentExtensionCount = 0;
    state.cooldownUntilMs = nowMs + parameters.interMomentCooldownMs;
    state.lastEndReason = 'COMPLETED';
    state.overviewReturnCount += 1;
  }
  if (!state.current && state.queue.length > 0 && nowMs >= state.cooldownUntilMs) {
    const [next, ...remaining] = state.queue;
    state.queue = remaining;
    startMoment(state, next, nowMs, 'STARTED_AFTER_QUEUE', parameters);
  }
  return state;
}

export function setDirectorEnabled(
  previous: DirectorState,
  enabled: boolean,
): DirectorState {
  const state = cloneState(previous);
  state.enabled = enabled;
  if (!enabled) {
    state.current = null;
    state.queue = [];
    state.currentStartedAtMs = null;
    state.currentEndsAtMs = null;
    state.currentMaximumEndsAtMs = null;
    state.currentExtensionCount = 0;
    state.lastEndReason = 'DISABLED';
  } else {
    state.lastEndReason = 'NONE';
  }
  return state;
}

export function applyManualDirectorOverride(
  previous: DirectorState,
  nowMs: number,
  reason: ManualOverrideReason,
  parameters = DIRECTOR_PARAMETERS,
): DirectorState {
  const state = cloneState(previous);
  state.current = null;
  state.metrics.attentionBudgetDrops += state.queue.length;
  state.metrics.ignored += state.queue.length;
  state.queue = [];
  state.currentStartedAtMs = null;
  state.currentEndsAtMs = null;
  state.currentMaximumEndsAtMs = null;
  state.currentExtensionCount = 0;
  state.manualOverrideUntilMs = nowMs + parameters.manualOverrideCooldownMs;
  state.cooldownUntilMs = Math.max(state.cooldownUntilMs, state.manualOverrideUntilMs);
  state.lastManualOverrideReason = reason;
  state.lastEndReason = 'MANUAL_OVERRIDE';
  state.metrics.manualOverrides += 1;
  return state;
}

export function nextDirectorWakeAt(state: DirectorState, nowMs: number): number | null {
  if (!state.enabled || state.manualOverrideUntilMs > nowMs) {
    return state.enabled ? state.manualOverrideUntilMs : null;
  }
  if (state.currentEndsAtMs !== null) return state.currentEndsAtMs;
  if (state.queue.length > 0) return state.cooldownUntilMs;
  return null;
}

export function averageDirectorDurationMs(metrics: DirectorMetrics): number {
  return metrics.momentsStarted > 0
    ? Math.round(metrics.totalPresentationDurationMs / metrics.momentsStarted)
    : 0;
}

export function directorReasonLabel(reason: DirectorDecisionReason): string {
  const labels: Record<DirectorDecisionReason, string> = {
    BELOW_PRESENTATION_THRESHOLD: 'score abaixo do corte visual',
    SCORE_CARD_THRESHOLD: 'score suficiente para card',
    SCORE_FOCUS_THRESHOLD: 'score suficiente para foco',
    SCORE_HIGHLIGHT_THRESHOLD: 'score excepcional',
    NO_VISUAL_TARGET: 'sem alvo visual útil; degradado para card',
    RECENT_CATEGORY_DIVERSITY: 'categoria mostrada recentemente',
    ACTIVE_THREAD_RELEVANCE: 'continuidade de thread ativa',
    SAME_THREAD_CONTINUITY: 'atualização suave da mesma história',
    CLEAR_PREEMPTION_MARGIN: 'margem clara para preempção',
    CURRENT_MOMENT_PROTECTED: 'momento atual protegido pelo orçamento',
    QUEUE_CAPACITY_REACHED: 'fila de atenção cheia',
    DIRECTOR_DISABLED: 'Director desligado',
    MANUAL_OVERRIDE_ACTIVE: 'controle manual ativo',
  };
  return labels[reason];
}
