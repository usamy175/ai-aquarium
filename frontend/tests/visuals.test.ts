import assert from 'node:assert/strict';
import test from 'node:test';

import {
  appearanceForAgent,
  eventCategory,
  goalLabel,
  goalProgressText,
  locationVisualStyle,
  moodLabel,
  moodTendency,
  stableVisualHash,
  visualStateForAgent,
} from '../src/aquarium/visuals.ts';
import type { PersonalGoal } from '../src/types.ts';

test('appearance is stable for the same seed and agent', () => {
  assert.deepEqual(appearanceForAgent(2026, 'agent-01'), appearanceForAgent(2026, 'agent-01'));
  assert.notDeepEqual(appearanceForAgent(2026, 'agent-01'), appearanceForAgent(2026, 'agent-02'));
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
