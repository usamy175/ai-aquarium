import assert from 'node:assert/strict';
import test from 'node:test';
import { compactTown, townX } from '../src/aquarium/worldPresentation.ts';

import {
  appearanceForAgent,
  residentSpriteColumn,
  residentAnimationFrame,
  eventCategory,
  goalLabel,
  goalProgressText,
  locationVisualStyle,
  moodLabel,
  moodTendency,
  stableVisualHash,
  visualStateForAgent,
} from '../src/aquarium/visuals.ts';
import {
  ambientPresentation,
  cameraFocusForPoints,
  importantEventCard,
  isSpectatorEvent,
  mergeEventCardQueue,
  selectedAgentFrom,
  temporaryIndicatorForEvent,
  toggleInterfaceMode,
} from '../src/aquarium/spectator.ts';
import type { AgentState, PersonalGoal, WorldEvent, WorldSnapshot } from '../src/types.ts';

test('compact town projection preserves order and applies equally to destinations and locations', () => {
  const points = [0, 386, 390, 500, 610, 900, 1240].map(townX);
  assert.deepEqual([...points].sort((a, b) => a - b), points);
  assert.equal(townX(610), 490);
  assert.equal(townX(386), 386);
  const original = {
    map_width: 1240, map_height: 720,
    locations: [{ id: 'market', x: 610, y: 215, width: 130, height: 110 }],
    agents: [{ id: 'agent-01', x: 650, target_x: 700, y: 250, target_y: 280 }],
  } as WorldSnapshot;
  const projected = compactTown(original);
  assert.equal(projected.map_width, 1120);
  assert.equal(projected.map_height, 640);
  assert.equal(projected.locations[0].x, 490);
  assert.equal(projected.agents[0].x, 530);
  assert.equal(projected.agents[0].target_x, 580);
  assert.equal(original.agents[0].x, 650);
  assert.equal(original.locations[0].x, 610);
});

function eventFixture(type: WorldEvent['type'], id = type): WorldEvent {
  return {
    id,
    sequence: 1,
    type,
    world_time: { day: 4, hour: 18, minute: 30 },
    agent_ids: ['agent-01', 'agent-02'],
    location_id: null,
    metadata: {
      agent_name: 'Ana',
      agent_a_name: 'Ana',
      agent_b_name: 'Bruno',
      initiator_name: 'Ana',
      partner_name: 'Bruno',
      source_agent_name: 'Ana',
      target_agent_name: 'Bruno',
      affinity_delta: 2,
    },
    importance: 80,
  };
}

test('sprite identities and walking cycle stay stable without animating idle feet', () => {
  for (let index = 0; index < 10; index += 1) {
    assert.equal(residentSpriteColumn(2026, `agent-${String(index + 1).padStart(2, '0')}`), index);
    assert.equal(residentSpriteColumn(17, `agent-${String(index + 1).padStart(2, '0')}`), index);
  }
  assert.deepEqual([0, 160, 320, 480, 640].map((time) => residentAnimationFrame('WALK', time)), [0, 1, 2, 3, 0]);
  for (const state of ['IDLE', 'EAT', 'REST', 'SLEEP', 'WORK', 'BUY_FOOD', 'SOCIALIZE'] as const) {
    assert.equal(residentAnimationFrame(state, 960), 1);
  }
});

test('appearance is stable for the same seed and agent', () => {
  assert.deepEqual(appearanceForAgent(2026, 'agent-01'), appearanceForAgent(2026, 'agent-01'));
  assert.notDeepEqual(appearanceForAgent(2026, 'agent-01'), appearanceForAgent(2026, 'agent-02'));
  assert.deepEqual(appearanceForAgent(17, 'agent-01'), appearanceForAgent(2026, 'agent-01'));
  assert.notEqual(stableVisualHash('2026:agent-01'), stableVisualHash('2027:agent-01'));
  const residents = Array.from({ length: 10 }, (_, index) => (
    JSON.stringify(appearanceForAgent(2026, `agent-${String(index + 1).padStart(2, '0')}`))
  ));
  assert.equal(new Set(residents).size, 10);
});

test('visual state uses authoritative action and movement state', () => {
  assert.equal(visualStateForAgent({
    current_action: 'WANDER', action_status: 'MOVING_TO_TARGET', x: 0, y: 0, target_x: 20, target_y: 0,
  }), 'WALK');
  assert.equal(visualStateForAgent({
    current_action: 'WANDER', action_status: 'MOVING_TO_TARGET', x: 20, y: 0, target_x: 20, target_y: 0,
  }), 'IDLE');
  for (const action of ['EAT', 'REST', 'SLEEP', 'WORK', 'BUY_FOOD', 'SOCIALIZE'] as const) {
    assert.equal(visualStateForAgent({
      current_action: action, action_status: 'IN_PROGRESS', x: 0, y: 0, target_x: 0, target_y: 0,
    }), action);
  }
});

test('event categories remain presentation-only groupings', () => {
  assert.equal(eventCategory('AFFINITY_CHANGED'), 'social');
  assert.equal(eventCategory('FRIENDSHIP_FORMED'), 'social');
  assert.equal(eventCategory('RIVALRY_ENDED'), 'social');
  assert.equal(eventCategory('SALARY_RECEIVED'), 'economy');
  assert.equal(eventCategory('RECURRING_EXPENSE_PAID'), 'economy');
  assert.equal(eventCategory('FINANCIAL_RESERVE_LOW'), 'economy');
  assert.equal(eventCategory('HOME_CHANGED'), 'economy');
  assert.equal(eventCategory('ROMANTIC_INTEREST_FORMED'), 'social');
  assert.equal(eventCategory('MUTUAL_ROMANTIC_INTEREST_FORMED'), 'social');
  assert.equal(eventCategory('ROMANTIC_RELATIONSHIP_STARTED'), 'social');
  assert.equal(eventCategory('ROMANTIC_RELATIONSHIP_ENDED'), 'social');
  assert.equal(eventCategory('HUNGER_HIGH'), 'needs');
  assert.equal(eventCategory('AGENT_MOVED'), 'movement');
  assert.equal(eventCategory('WORLD_STARTED'), 'world');
  assert.equal(eventCategory('MOOD_CHANGED'), 'mood');
  assert.equal(eventCategory('GOAL_COMPLETED'), 'goal');
});

test('goal presentation keeps explicit metric-specific copy', () => {
  const base = {
    id: 'goal-1', status: 'ACTIVE', started_at: 0, updated_at: 0,
    minimum_duration_until: 0, deadline_at: 10_000, last_progress_at: 0,
    tracked_agent_ids: [], ended_at: null, end_reason: null, version: 1,
  } satisfies Omit<PersonalGoal, 'type' | 'progress' | 'target'>;
  const savings: PersonalGoal = { ...base, type: 'BUILD_SAVINGS', progress: 7_300, target: 12_000 };
  const exploration: PersonalGoal = { ...base, type: 'EXPLORE_SOCIAL_NETWORK', progress: 4, target: 6 };

  assert.equal(goalLabel(savings.type), 'Construir reserva');
  assert.match(goalProgressText(savings), /R\$.*73.*R\$.*120/);
  assert.equal(goalProgressText(exploration), '4 / 6 pessoas');
});

test('mood presentation uses bounded readable bands and recovery direction', () => {
  assert.equal(moodLabel(80), 'Muito bem');
  assert.equal(moodLabel(25), 'Bem');
  assert.equal(moodLabel(0), 'Neutro');
  assert.equal(moodLabel(-25), 'Mal');
  assert.equal(moodLabel(-80), 'Muito mal');
  assert.equal(moodTendency(30), '↓ voltando ao neutro');
  assert.equal(moodTendency(-30), '↑ voltando ao neutro');
  assert.equal(moodTendency(0), 'estável');
});

test('world v2 workplaces keep distinct structured visual identities', () => {
  assert.equal(locationVisualStyle({ kind: 'CAFE', category: 'COMMERCE' }), 'cafe');
  assert.equal(locationVisualStyle({ kind: 'OFFICE', category: 'OFFICE' }), 'office');
  assert.equal(locationVisualStyle({ kind: 'WORKSHOP', category: 'WORKSHOP' }), 'workshop');
  assert.equal(locationVisualStyle({ kind: 'MARKET', category: 'COMMERCE' }), 'market');
  assert.equal(locationVisualStyle({ kind: 'WORKPLACE', category: 'WORKSHOP' }), 'atelier');
});

test('spectator and debug modes toggle without touching world state', () => {
  const world = Object.freeze({ day: 9, money: 8_400 });
  assert.equal(toggleInterfaceMode('spectator'), 'debug');
  assert.equal(toggleInterfaceMode('debug'), 'spectator');
  assert.deepEqual(world, { day: 9, money: 8_400 });
});

test('important event cards are explicit, bounded, ordered, and deduplicated', () => {
  const friendship = importantEventCard(eventFixture('FRIENDSHIP_FORMED', 'friendship'));
  const romance = importantEventCard(eventFixture('ROMANTIC_RELATIONSHIP_STARTED', 'romance'));
  const routine = importantEventCard(eventFixture('AGENT_MOVED', 'movement'));
  assert.ok(friendship);
  assert.ok(romance);
  assert.equal(routine, null);
  assert.equal(isSpectatorEvent(eventFixture('FRIENDSHIP_FORMED')), true);
  assert.equal(isSpectatorEvent(eventFixture('AGENT_MOVED')), false);
  const queue = mergeEventCardQueue([friendship], [friendship, romance], 2);
  assert.deepEqual(queue.map((card) => card.id), ['friendship', 'romance']);
});

test('camera focus primitives frame one or two agents smoothly', () => {
  assert.deepEqual(cameraFocusForPoints([], 0.6), null);
  assert.deepEqual(cameraFocusForPoints([{ x: 100, y: 200 }], 0.6), { x: 100, y: 200, zoom: 1.8 });
  const pair = cameraFocusForPoints([{ x: 100, y: 100 }, { x: 490, y: 230 }], 0.6);
  assert.ok(pair);
  assert.equal(pair.x, 295);
  assert.equal(pair.y, 165);
  assert.ok(pair.zoom >= 0.6 && pair.zoom < 1.8);
});

test('selection resolves authoritative agents without creating a copy', () => {
  const ana = { id: 'agent-01', name: 'Ana' } as AgentState;
  const bruno = { id: 'agent-02', name: 'Bruno' } as AgentState;
  assert.equal(selectedAgentFrom([ana, bruno], 'agent-02'), bruno);
  assert.equal(selectedAgentFrom([ana, bruno], 'missing'), null);
});

test('day and night presentation derives only from simulated time', () => {
  const noon = ambientPresentation({ day: 20, hour: 12, minute: 0 });
  const night = ambientPresentation({ day: 20, hour: 23, minute: 0 });
  const duskA = ambientPresentation({ day: 20, hour: 18, minute: 0 });
  const duskB = ambientPresentation({ day: 20, hour: 18, minute: 1 });
  assert.equal(noon.phase, 'day');
  assert.equal(night.phase, 'night');
  assert.ok(night.opacity > noon.opacity);
  assert.ok(Math.abs(duskA.opacity - duskB.opacity) < 0.01);
});

test('temporary indicators have finite lifecycles and do not mutate events', () => {
  const event = eventFixture('AFFINITY_CHANGED');
  const before = structuredClone(event);
  const indicator = temporaryIndicatorForEvent(event);
  assert.ok(indicator);
  assert.match(indicator.symbol, /💬/u);
  assert.ok(indicator.durationMs >= 1_000 && indicator.durationMs <= 3_000);
  assert.deepEqual(event, before);
});
