import { readFileSync } from 'node:fs';

import {
  advanceDirector,
  averageDirectorDurationMs,
  createDirectorState,
  ingestDirectorEvents,
  setDirectorEnabled,
  type DirectedMoment,
  type DirectorEventInput,
  type DirectorState,
} from '../src/aquarium/director.ts';

const simulatedMinutesPerRealSecond = 5;

function advanceUntil(state: DirectorState, nowMs: number): DirectorState {
  let current = state;
  for (;;) {
    const wakeAt = current.manualOverrideUntilMs > 0
      ? current.manualOverrideUntilMs
      : current.currentEndsAtMs ?? (current.queue.length > 0 ? current.cooldownUntilMs : null);
    if (wakeAt === null || wakeAt > nowMs) return current;
    const advanced = advanceDirector(current, wakeAt);
    if (advanced.current?.eventId === current.current?.eventId
      && advanced.queue.length === current.queue.length
      && advanced.currentEndsAtMs === current.currentEndsAtMs) return advanced;
    current = advanced;
  }
}

function replay(inputs: DirectorEventInput[], enabled: boolean): DirectorState {
  let state = setDirectorEnabled(createDirectorState(), enabled);
  for (const input of inputs) {
    const nowMs = input.scoredEvent.world_timestamp / simulatedMinutesPerRealSecond * 1_000;
    state = advanceUntil(state, nowMs);
    state = ingestDirectorEvents(state, [input], nowMs);
  }
  let wakeAt = state.manualOverrideUntilMs > 0
    ? state.manualOverrideUntilMs
    : state.currentEndsAtMs ?? (state.queue.length > 0 ? state.cooldownUntilMs : null);
  let guard = 0;
  while (wakeAt !== null && guard < 100) {
    state = advanceDirector(state, wakeAt);
    wakeAt = state.manualOverrideUntilMs > 0
      ? state.manualOverrideUntilMs
      : state.currentEndsAtMs ?? (state.queue.length > 0 ? state.cooldownUntilMs : null);
    guard += 1;
  }
  return state;
}

function presentedByCategory(history: DirectedMoment[]): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const moment of history) {
    if (moment.presentationLevel === 'IGNORE') continue;
    counts[moment.category] = (counts[moment.category] ?? 0) + 1;
  }
  return counts;
}

const inputPath = process.argv[2];
const simulatedDays = Number(process.argv[3] ?? 30);
if (!inputPath) throw new Error('usage: analyze-director.ts <stream.json> [days]');
const inputs = JSON.parse(readFileSync(inputPath, 'utf8')) as DirectorEventInput[];
const enabled = replay(inputs, true);
const disabled = replay(inputs, false);
const cinematic = enabled.metrics.cards + enabled.metrics.focuses + enabled.metrics.highlights;

console.log(JSON.stringify({
  simulatedDays,
  thresholds: { card: 45, focus: 65, highlight: 80 },
  received: enabled.metrics.received,
  ignored: enabled.metrics.ignored,
  cards: enabled.metrics.cards,
  focus: enabled.metrics.focuses,
  highlights: enabled.metrics.highlights,
  preemptions: enabled.metrics.preemptions,
  sameThreadExtensions: enabled.metrics.sameThreadExtensions,
  attentionBudgetDrops: enabled.metrics.attentionBudgetDrops,
  momentsStarted: enabled.metrics.momentsStarted,
  averageDurationSeconds: averageDirectorDurationMs(enabled.metrics) / 1_000,
  cinematicEventsPerDay: Number((cinematic / simulatedDays).toFixed(3)),
  presentedByCategory: enabled.metrics.presentedByCategory,
  presentedByLevelAndCategory: enabled.metrics.presentedByLevelAndCategory,
  presentedByCategoryInBoundedHistory: presentedByCategory(enabled.history),
  boundedHistory: enabled.history.length,
  boundedQueue: enabled.queue.length,
  directorOff: {
    received: disabled.metrics.received,
    automaticPresentations: disabled.metrics.cards + disabled.metrics.focuses + disabled.metrics.highlights,
    current: disabled.current,
    queue: disabled.queue.length,
  },
}, null, 2));
