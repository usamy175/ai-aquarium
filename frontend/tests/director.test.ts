import assert from 'node:assert/strict';
import test from 'node:test';

import {
  DIRECTOR_PARAMETERS,
  advanceDirector,
  applyManualDirectorOverride,
  createDirectorState,
  ingestDirectorEvents,
  setDirectorEnabled,
  type DirectorEventInput,
  type DirectorState,
} from '../src/aquarium/director.ts';
import type {
  EventType,
  ScoredEvent,
  StoryCategory,
  StoryThread,
  WorldEvent,
} from '../src/types.ts';

function sourceEvent(
  sequence: number,
  type: EventType,
  participantIds: string[] = ['agent-01'],
  locationId: string | null = null,
): WorldEvent {
  return {
    id: `event-${sequence}`,
    sequence,
    type,
    world_time: { day: 1 + Math.floor(sequence / 10), hour: sequence % 24, minute: 0 },
    agent_ids: participantIds,
    location_id: locationId,
    metadata: { agent_name: 'Ana', agent_a_name: 'Ana', agent_b_name: 'Bruno' },
    importance: 50,
  };
}

function directorInput({
  sequence,
  type,
  score,
  category,
  participants = ['agent-01'],
  locationId = null,
  threadId = null,
  timestamp = sequence * 60,
  threadEvents = 1,
}: {
  sequence: number;
  type: EventType;
  score: number;
  category: StoryCategory;
  participants?: string[];
  locationId?: string | null;
  threadId?: string | null;
  timestamp?: number;
  threadEvents?: number;
}): DirectorEventInput {
  const scoredEvent: ScoredEvent = {
    event_id: `event-${sequence}`,
    event_sequence: sequence,
    event_type: type,
    category,
    participant_ids: participants,
    world_timestamp: timestamp,
    score,
    components: { base: score, rarity: 0, repetition: 0, magnitude: 0, continuity: 0 },
    semantic_key: `${type}:${participants.join(':')}`,
    story_thread_id: threadId,
  };
  const storyThread: StoryThread | null = threadId
    ? {
        id: threadId,
        category,
        participant_ids: participants,
        started_at: Math.max(0, timestamp - 60),
        last_event_at: timestamp,
        event_count: threadEvents,
        cumulative_score: score * threadEvents,
        peak_score: score,
        last_event_type: type,
        active: true,
      }
    : null;
  return {
    scoredEvent,
    sourceEvent: sourceEvent(sequence, type, participants, locationId),
    storyThread,
  };
}

function ingest(state: DirectorState, input: DirectorEventInput, nowMs: number): DirectorState {
  return ingestDirectorEvents(state, [input], nowMs);
}

test('A: score 10 is observed without cinematic intervention', () => {
  const state = ingest(createDirectorState(), directorInput({
    sequence: 1, type: 'AGENT_MOVED', score: 10, category: 'routine',
  }), 0);
  assert.equal(state.current, null);
  assert.equal(state.queue.length, 0);
  assert.equal(state.metrics.received, 1);
  assert.equal(state.metrics.ignored, 1);
  assert.equal(state.history[0]?.presentationLevel, 'IGNORE');
});

test('B: intermediate event becomes a discreet card', () => {
  const state = ingest(createDirectorState(), directorInput({
    sequence: 2, type: 'GOAL_ABANDONED', score: 52, category: 'personal_goal',
  }), 0);
  assert.equal(state.current?.presentationLevel, 'CARD');
  assert.equal(state.current?.suggestedFocus, 'NONE');
  assert.equal(state.metrics.cards, 1);
});

test('C: a high event receives camera focus and highlight', () => {
  const state = ingest(createDirectorState(), directorInput({
    sequence: 3,
    type: 'ROMANTIC_RELATIONSHIP_STARTED',
    score: 86,
    category: 'romance',
    participants: ['agent-01', 'agent-02'],
    threadId: 'romance:agent-01:agent-02',
    threadEvents: 4,
  }), 0);
  assert.equal(state.current?.presentationLevel, 'HIGHLIGHT');
  assert.equal(state.current?.suggestedFocus, 'AGENTS');
  assert.equal(state.metrics.highlights, 1);
});

test('D: score 80 preempts score 45 only after minimum exposure', () => {
  let state = ingest(createDirectorState(), directorInput({
    sequence: 4, type: 'FINANCIAL_RESERVE_LOW', score: 45, category: 'economy',
  }), 0);
  const exceptional = directorInput({
    sequence: 5,
    type: 'ROMANTIC_RELATIONSHIP_STARTED',
    score: 80,
    category: 'romance',
    participants: ['agent-01', 'agent-02'],
  });
  state = ingest(state, exceptional, 2_000);
  assert.equal(state.current?.eventId, 'event-4');
  assert.equal(state.queue[0]?.eventId, 'event-5');

  state = ingest(createDirectorState(), directorInput({
    sequence: 4, type: 'FINANCIAL_RESERVE_LOW', score: 45, category: 'economy',
  }), 0);
  state = ingest(state, exceptional, 2_500);
  assert.equal(state.current?.eventId, 'event-5');
  assert.equal(state.current?.relationToCurrent, 'PREEMPTED_CURRENT');
  assert.equal(state.metrics.preemptions, 1);
});

test('E: score 55 does not nervously preempt score 52', () => {
  let state = ingest(createDirectorState(), directorInput({
    sequence: 6, type: 'GOAL_ABANDONED', score: 52, category: 'personal_goal',
  }), 0);
  state = ingest(state, directorInput({
    sequence: 7, type: 'ROMANTIC_INTEREST_ENDED', score: 55, category: 'romance',
  }), 3_000);
  assert.equal(state.current?.eventId, 'event-6');
  assert.equal(state.queue[0]?.eventId, 'event-7');
  assert.equal(state.metrics.preemptions, 0);
});

test('F: two events in one story thread update and extend the current moment', () => {
  let state = ingest(createDirectorState(), directorInput({
    sequence: 8,
    type: 'ROMANTIC_INTEREST_FORMED',
    score: 66,
    category: 'romance',
    threadId: 'romance:agent-01:agent-02',
    threadEvents: 2,
  }), 0);
  const originalEnd = state.currentEndsAtMs;
  state = ingest(state, directorInput({
    sequence: 9,
    type: 'MUTUAL_ROMANTIC_INTEREST_FORMED',
    score: 74,
    category: 'romance',
    participants: ['agent-01', 'agent-02'],
    threadId: 'romance:agent-01:agent-02',
    threadEvents: 3,
  }), 1_000);
  assert.equal(state.current?.eventId, 'event-9');
  assert.equal(state.current?.relationToCurrent, 'SAME_THREAD_EXTENSION');
  assert.ok((state.currentEndsAtMs ?? 0) > (originalEnd ?? 0));
  assert.equal(state.metrics.sameThreadExtensions, 1);
  assert.equal(state.metrics.momentsStarted, 1);
});

test('G: manual camera input immediately yields and applies a long cooldown', () => {
  let state = ingest(createDirectorState(), directorInput({
    sequence: 10, type: 'GOAL_COMPLETED', score: 70, category: 'personal_goal',
  }), 0);
  state = applyManualDirectorOverride(state, 1_000, 'PAN');
  assert.equal(state.current, null);
  assert.equal(state.queue.length, 0);
  assert.equal(state.manualOverrideUntilMs, 13_000);

  state = ingest(state, directorInput({
    sequence: 11, type: 'RIVALRY_FORMED', score: 76, category: 'social',
  }), 2_000);
  assert.equal(state.current, null);
  assert.equal(state.history[0]?.presentationLevel, 'IGNORE');
  assert.ok(state.history[0]?.decisionReasons.includes('MANUAL_OVERRIDE_ACTIVE'));
});

test('H: Director OFF produces zero automatic presentation', () => {
  let state = setDirectorEnabled(createDirectorState(), false);
  state = ingest(state, directorInput({
    sequence: 12, type: 'ROMANTIC_RELATIONSHIP_ENDED', score: 92, category: 'romance',
  }), 0);
  assert.equal(state.current, null);
  assert.equal(state.queue.length, 0);
  assert.equal(state.metrics.cards + state.metrics.focuses + state.metrics.highlights, 0);
  assert.ok(state.history[0]?.decisionReasons.includes('DIRECTOR_DISABLED'));
});

test('I: an event without participants or location degrades safely to card', () => {
  const state = ingest(createDirectorState(), directorInput({
    sequence: 13,
    type: 'ROMANTIC_RELATIONSHIP_STARTED',
    score: 86,
    category: 'romance',
    participants: [],
  }), 0);
  assert.equal(state.current?.presentationLevel, 'CARD');
  assert.equal(state.current?.suggestedFocus, 'NONE');
  assert.ok(state.current?.decisionReasons.includes('NO_VISUAL_TARGET'));
});

test('attention queue is bounded and recent categories reduce level without changing score', () => {
  let state = ingest(createDirectorState(), directorInput({
    sequence: 20, type: 'GOAL_COMPLETED', score: 82, category: 'personal_goal', timestamp: 2_000,
  }), 0);
  for (let sequence = 21; sequence <= 26; sequence += 1) {
    state = ingest(state, directorInput({
      sequence,
      type: 'GOAL_COMPLETED',
      score: 81,
      category: 'personal_goal',
      timestamp: 2_000 + sequence,
      threadId: `goal:agent-${sequence}`,
    }), 1_000);
  }
  assert.equal(state.current?.score, 82);
  assert.equal(state.queue.length, DIRECTOR_PARAMETERS.queueLimit);
  assert.ok(state.queue.every((moment) => moment.presentationLevel === 'FOCUS'));
  assert.ok(state.queue.every((moment) => moment.score === 81));
  assert.ok(state.metrics.attentionBudgetDrops >= 2);
});

test('known 5A1-style replay is deterministic and advances through its bounded queue', () => {
  const replay = [
    directorInput({ sequence: 30, type: 'AGENT_MOVED', score: 8, category: 'routine' }),
    directorInput({ sequence: 31, type: 'GOAL_COMPLETED', score: 58, category: 'personal_goal', threadId: 'goal:agent-01', threadEvents: 2 }),
    directorInput({ sequence: 32, type: 'RECURRING_EXPENSE_MISSED', score: 61, category: 'economy', threadId: 'economy:agent-02', threadEvents: 2 }),
    directorInput({ sequence: 33, type: 'ROMANTIC_INTEREST_FORMED', score: 66, category: 'romance', threadId: 'romance:agent-01:agent-02', threadEvents: 2 }),
    directorInput({ sequence: 34, type: 'MUTUAL_ROMANTIC_INTEREST_FORMED', score: 77, category: 'romance', participants: ['agent-01', 'agent-02'], threadId: 'romance:agent-01:agent-02', threadEvents: 3 }),
    directorInput({ sequence: 35, type: 'ROMANTIC_RELATIONSHIP_STARTED', score: 88, category: 'romance', participants: ['agent-01', 'agent-02'], threadId: 'romance:agent-01:agent-02', threadEvents: 4 }),
  ];
  const run = () => {
    let state = createDirectorState();
    replay.forEach((input, index) => {
      state = ingest(state, input, index * 3_000);
    });
    state = advanceDirector(state, 30_000);
    return state;
  };
  const first = run();
  const second = run();
  assert.deepEqual(first, second);
  assert.equal(first.metrics.received, replay.length);
  assert.ok(first.history.some((moment) => moment.presentationLevel === 'IGNORE'));
  assert.ok(first.metrics.sameThreadExtensions >= 1);
});

test('Director reducer does not mutate scored events, source events, or prior state', () => {
  const state = createDirectorState();
  const input = directorInput({
    sequence: 40, type: 'HOME_CHANGED', score: 75, category: 'housing', locationId: 'home-02',
  });
  const stateBefore = structuredClone(state);
  const inputBefore = structuredClone(input);
  ingestDirectorEvents(state, [input], 0);
  assert.deepEqual(state, stateBefore);
  assert.deepEqual(input, inputBefore);
});
