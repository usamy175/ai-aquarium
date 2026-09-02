import assert from 'node:assert/strict';
import test from 'node:test';

import type { AgentState, EventType, WorldEvent, WorldSnapshot } from '../src/types.ts';
import {
  VISUAL_COMMUNICATION_PARAMETERS,
  VisualCommunicationLayer,
  communicationForEvent,
  thoughtCandidateForAgent,
  visibleCommunicationContent,
} from '../src/aquarium/visualCommunication.ts';

function agent(
  id: string,
  overrides: Partial<AgentState> = {},
): AgentState {
  return {
    id,
    name: id === 'agent-01' ? 'Ana' : id === 'agent-02' ? 'Bruno' : id === 'agent-03' ? 'Diana' : 'Caio',
    age: 28,
    x: 100,
    y: 100,
    target_x: 100,
    target_y: 100,
    speed: 1,
    color: '#fff',
    activity: 'Caminhando',
    destination_id: null,
    home_id: 'home-01',
    journey_index: 0,
    hunger: 30,
    energy: 70,
    mood: 0,
    mood_baseline: 0,
    mood_updated_at: 0,
    mood_version: 1,
    money_cents: 10_000,
    food_units: 2,
    housing_cost_cents: 500,
    housing_comfort: 50,
    basic_expense_cents: 300,
    recurring_expense_period_days: 7,
    economy_started_at: 0,
    last_recurring_expense_period: 0,
    total_income_cents: 0,
    total_food_expense_cents: 0,
    total_recurring_expense_cents: 0,
    total_moving_expense_cents: 0,
    missed_recurring_expense_count: 0,
    financial_reserve_low: false,
    housing_mobility_started_at: 0,
    last_housing_evaluation_period: 0,
    housing_stable_periods: 0,
    housing_pressure_periods: 0,
    housing_evaluation_income_baseline_cents: 0,
    housing_evaluation_food_expense_baseline_cents: 0,
    housing_evaluation_recurring_expense_baseline_cents: 0,
    housing_evaluation_missed_baseline: 0,
    home_change_count: 0,
    last_housing_evaluation: null,
    last_home_change: null,
    economy_version: 2,
    recurring_expense_cents: 800,
    total_expense_cents: 0,
    financial_reserve_days: 87.5,
    net_worth_cents: 10_000,
    profession: 'Atendente',
    workplace_id: 'market',
    work_start_minute: 480,
    work_end_minute: 960,
    salary_cents: 1_300,
    employment_version: 2,
    current_work_day: null,
    last_paid_work_day: 0,
    current_action: 'WANDER',
    action_status: 'IN_PROGRESS',
    action_started_at: 0,
    action_execution_started_at: 0,
    action_duration_minutes: null,
    action_progress: 0,
    action_effect_applied: false,
    social_partner_id: null,
    social_interaction_id: null,
    social_cooldown_until: 0,
    social_memories: [],
    personal_goal: null,
    goal_selection_count: 0,
    goal_available_at: 0,
    goal_cooldowns: {},
    personality: { sociability: 50, ambition: 50, responsibility: 50, impulsivity: 50, generosity: 50 },
    last_decision: null,
    ...overrides,
  };
}

function snapshot(overrides: Partial<WorldSnapshot> = {}): WorldSnapshot {
  return {
    version: '0.10',
    seed: 2026,
    time: { day: 2, hour: 12, minute: 0 },
    map_width: 1280,
    map_height: 720,
    locations: [],
    agents: [agent('agent-01'), agent('agent-02'), agent('agent-03')],
    relationships: [],
    romantic_interests: [],
    romantic_relationships: [],
    active_social_interactions: [],
    events: [],
    scored_events: [],
    story_threads: [],
    ...overrides,
  };
}

function event(
  type: EventType,
  sequence = 1,
  metadata: WorldEvent['metadata'] = {},
  agentIds = ['agent-01', 'agent-02'],
): WorldEvent {
  return {
    id: `${type.toLowerCase()}-${sequence}`,
    sequence,
    type,
    world_time: { day: 2, hour: 12, minute: sequence },
    agent_ids: agentIds,
    location_id: 'park',
    metadata,
    importance: 50,
  };
}

test('A: positive conversation uses its real affinity delta and a positive indicator', () => {
  const source = event('AFFINITY_CHANGED', 1, {
    affinity_delta: 2.4,
    relationship_state_before: 'NEUTRAL',
    relationship_state_after: 'NEUTRAL',
  });
  const communication = communicationForEvent(source, snapshot(), 1_000);
  assert.ok(communication);
  assert.equal(communication.tone, 'positive');
  assert.match(communication.symbol, /💬🙂/u);
  assert.match(communication.reason, /affinity_delta:2.40/);
});

test('B: negative conversation uses its real affinity delta and a negative indicator', () => {
  const source = event('AFFINITY_CHANGED', 2, {
    affinity_delta: -2.1,
    relationship_state_before: 'NEUTRAL',
    relationship_state_after: 'NEUTRAL',
  });
  const communication = communicationForEvent(source, snapshot(), 1_000);
  assert.ok(communication);
  assert.equal(communication.tone, 'negative');
  assert.match(communication.symbol, /💬😠/u);
});

test('significant dialogue alternates short speakers instead of stacking two phrases', () => {
  const source = event('AFFINITY_CHANGED', 3, {
    affinity_delta: 2.8,
    relationship_state_before: 'FRIEND',
    relationship_state_after: 'FRIEND',
  });
  const communication = communicationForEvent(source, snapshot(), 1_000);
  assert.ok(communication);
  assert.equal(communication.kind, 'DIALOGUE');
  assert.equal(communication.phases.length, 2);
  const first = visibleCommunicationContent(communication, 1_500);
  const second = visibleCommunicationContent(communication, 3_100);
  assert.deepEqual(first.anchorAgentIds, ['agent-01']);
  assert.deepEqual(second.anchorAgentIds, ['agent-02']);
  assert.notEqual(first.text, second.text);
});

test('C: unilateral interest communicates only from the interested agent', () => {
  const source = event('ROMANTIC_INTEREST_FORMED', 4, {
    source_agent_id: 'agent-01', source_agent_name: 'Ana',
    target_agent_id: 'agent-02', target_agent_name: 'Bruno',
  });
  const communication = communicationForEvent(source, snapshot(), 1_000);
  assert.ok(communication);
  assert.equal(communication.kind, 'THOUGHT');
  assert.deepEqual(communication.anchorAgentIds, ['agent-01']);
  assert.match(communication.text ?? '', /Bruno/);
  assert.doesNotMatch(communication.text ?? '', /namor/u);
});

test('D/E: mutual interest and dating have distinct, unambiguous semantics', () => {
  const mutual = communicationForEvent(event('MUTUAL_ROMANTIC_INTEREST_FORMED', 5), snapshot(), 1_000);
  const dating = communicationForEvent(event('ROMANTIC_RELATIONSHIP_STARTED', 6), snapshot(), 1_000);
  assert.ok(mutual && dating);
  assert.match(mutual.text ?? '', /interesse|recíproco/u);
  assert.doesNotMatch(mutual.text ?? '', /namor/u);
  assert.match(dating.text ?? '', /namor/u);
  assert.ok(dating.priority > mutual.priority);
});

test('F/G: high hunger supports a thought while normal hunger does not', () => {
  const hungry = agent('agent-01', { hunger: 82 });
  const normal = agent('agent-01', { hunger: 44 });
  assert.match(thoughtCandidateForAgent(hungry, snapshot({ agents: [hungry] }))?.text ?? '', /comer|fome/u);
  assert.equal(thoughtCandidateForAgent(normal, snapshot({ agents: [normal] })), null);
});

test('romantic thought requires real directional interest and matching social context', () => {
  const interested = agent('agent-01', { current_action: 'SOCIALIZE', social_partner_id: 'agent-02' });
  const world = snapshot({
    agents: [interested, agent('agent-02')],
    romantic_interests: [{
      source_agent_id: 'agent-01', target_agent_id: 'agent-02', attraction: 48,
      state: 'INTERESTED', interaction_count: 15, first_interaction_at: 0,
      last_interaction_at: 1, last_evaluated_interaction_id: 'i', state_changed_at: 1,
      last_state_change_interaction_id: 'i', mutual_interest_started_at: null,
      last_mutual_transition_interaction_id: null, last_compatibility: 0.7,
      last_recent_consistency: 0.8, last_attraction_delta: 1, romantic_version: 1,
    }],
  });
  assert.match(thoughtCandidateForAgent(interested, world)?.text ?? '', /Bruno/);
  const unrelated = { ...interested, social_partner_id: 'agent-03' };
  assert.doesNotMatch(thoughtCandidateForAgent(unrelated, { ...world, agents: [unrelated, ...world.agents.slice(1)] })?.reason ?? '', /directional_interest/);
});

test('H: simultaneous events obey global and per-agent priority limits', () => {
  const layer = new VisualCommunicationLayer();
  const initial = snapshot();
  layer.initialize(initial, 0);
  const events = [
    event('AFFINITY_CHANGED', 1, { affinity_delta: 2, relationship_state_before: 'NEUTRAL', relationship_state_after: 'NEUTRAL' }),
    event('FRIENDSHIP_FORMED', 2),
    event('ROMANTIC_RELATIONSHIP_STARTED', 3),
    event('GOAL_COMPLETED', 4, {}, ['agent-03']),
  ];
  const messages = layer.ingestSnapshot({ ...initial, events }, 1_000);
  const textual = messages.filter((item) => item.kind !== 'ICON');
  assert.equal(textual.length, VISUAL_COMMUNICATION_PARAMETERS.maximumTextBubbles);
  assert.equal(textual.some((item) => item.sourceType === 'ROMANTIC_RELATIONSHIP_STARTED'), true);
  assert.equal(textual.some((item) => item.sourceType === 'FRIENDSHIP_FORMED'), false);
  assert.equal(textual.some((item) => item.sourceType === 'GOAL_COMPLETED'), true);
});

test('I: identical replay selects the same templates and logical order', () => {
  const world = snapshot();
  const source = event('AFFINITY_CHANGED', 9, {
    affinity_delta: -1.7,
    relationship_state_before: 'RIVAL',
    relationship_state_after: 'RIVAL',
  });
  const first = communicationForEvent(source, world, 1_000);
  const replay = communicationForEvent(structuredClone(source), structuredClone(world), 5_000);
  assert.ok(first && replay);
  assert.equal(first.templateId, replay.templateId);
  assert.deepEqual(first.phases.map((phase) => phase.text), replay.phases.map((phase) => phase.text));
  assert.deepEqual(first.anchorAgentIds, replay.anchorAgentIds);
});

test('action indicators are finite and emitted only from structured start events', () => {
  const mappings: [EventType, string][] = [
    ['EATING_STARTED', '🍴'], ['WORK_STARTED', '💼'], ['FOOD_PURCHASE_STARTED', '🛒'],
    ['REST_STARTED', '◡'], ['SLEEP_STARTED', 'Zz'], ['CONVERSATION_STARTED', '💬'],
  ];
  for (const [type, symbol] of mappings) {
    const communication = communicationForEvent(event(type, 20, {}, ['agent-01']), snapshot(), 0);
    assert.ok(communication);
    assert.equal(communication.kind, 'ICON');
    assert.equal(communication.symbol, symbol);
    assert.equal(communication.expiresAtMs, VISUAL_COMMUNICATION_PARAMETERS.actionDurationMs);
  }
  assert.equal(communicationForEvent(event('WORK_FINISHED'), snapshot(), 0), null);
});

test('Director context raises only presentation priority without changing copy', () => {
  const source = event('FRIENDSHIP_FORMED', 30);
  const ordinary = communicationForEvent(source, snapshot(), 0);
  const focused = communicationForEvent(source, snapshot(), 0, { eventId: source.id, presentationLevel: 'FOCUS' });
  assert.ok(ordinary && focused);
  assert.equal(focused.text, ordinary.text);
  assert.equal(focused.templateId, ordinary.templateId);
  assert.equal(focused.priority - ordinary.priority, 25);
});

test('layer bounds retained events, messages, and thought cooldown state', () => {
  const parameters = {
    ...VISUAL_COMMUNICATION_PARAMETERS,
    maximumTextBubbles: 2,
    maximumIconBubbles: 2,
    thoughtWindowMinutes: 1,
    thoughtCooldownMinutes: 30,
  };
  const layer = new VisualCommunicationLayer(parameters);
  const initial = snapshot({ agents: [agent('agent-01', { hunger: 90 })] });
  layer.initialize(initial, 0);
  for (let minute = 1; minute <= 40; minute += 1) {
    layer.ingestSnapshot({ ...initial, time: { day: 1, hour: 0, minute } }, minute * 100);
  }
  const diagnostics = layer.diagnostics(4_000);
  assert.ok(diagnostics.active.length <= parameters.maximumTextBubbles + parameters.maximumIconBubbles);
  assert.ok(diagnostics.presented <= 3);
  layer.destroy();
  assert.equal(layer.diagnostics(4_000).active.length, 0);
});
