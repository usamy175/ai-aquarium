import assert from 'node:assert/strict';
import test from 'node:test';

import type { DirectedMoment } from '../src/aquarium/director.ts';
import {
  createFocusGeometrySample,
  mergeFocusGeometrySamples,
  type FocusGeometrySampleInput,
  type FocusRectangle,
} from '../src/aquarium/focusFraming.ts';

function moment(participantIds = ['agent-01']): DirectedMoment {
  return {
    eventId: 'event-42',
    eventType: 'FRIENDSHIP_FORMED',
    eventSequence: 42,
    score: 82,
    category: 'social',
    participantIds,
    locationId: 'square',
    storyThreadId: 'social:agent-01:agent-02',
    simulatedTimestamp: 4_320,
    presentationLevel: 'HIGHLIGHT',
    suggestedFocus: 'AGENTS',
    suggestedDurationMs: 9_000,
    attentionPriority: 82,
    decisionReasons: ['SCORE_HIGHLIGHT_THRESHOLD'],
    relationToCurrent: 'STARTED',
  };
}

function sampleInput(
  participantBounds: FocusRectangle[],
  communicationBounds: FocusRectangle[] = [],
  participantIds = participantBounds.map((_, index) => `agent-0${index + 1}`),
): FocusGeometrySampleInput {
  return {
    moment: moment(participantIds),
    participantBounds,
    communicationBounds,
    cameraWorldView: { x: 100, y: 50, width: 640, height: 360 },
    cameraState: {
      scroll_x: 100,
      scroll_y: 50,
      zoom: 1,
      viewport_width: 640,
      viewport_height: 360,
    },
    canvasResolution: { width: 640, height: 360 },
    sampledAt: '2026-09-04T12:00:00.000Z',
  };
}

test('one central participant produces deterministic normalized authoritative framing', () => {
  const input = sampleInput([{ x: 360, y: 180, width: 42, height: 76 }]);
  const first = createFocusGeometrySample(input);
  const second = createFocusGeometrySample(structuredClone(input));

  assert.deepEqual(first, second);
  assert.equal(first?.crop_eligible, true);
  assert.equal(first?.confidence, 'AUTHORITATIVE');
  assert.deepEqual(first?.participant_ids, ['agent-01']);
  assert.ok(first && first.normalized_bounds.x >= 0 && first.normalized_bounds.x < 1);
});

test('two nearby participants and their communication remain inside one focus region', () => {
  const sample = createFocusGeometrySample(sampleInput(
    [
      { x: 330, y: 180, width: 42, height: 76 },
      { x: 410, y: 184, width: 42, height: 76 },
    ],
    [{ x: 322, y: 112, width: 140, height: 58 }],
  ));

  assert.equal(sample?.crop_eligible, true);
  assert.ok(sample && sample.world_bounds.y <= 112);
  assert.ok(sample && sample.screen_bounds.width >= 206);
});

test('distant participants explicitly request FULL_SCENE fallback', () => {
  const sample = createFocusGeometrySample(sampleInput([
    { x: 125, y: 180, width: 42, height: 76 },
    { x: 675, y: 180, width: 42, height: 76 },
  ]));

  assert.equal(sample?.crop_eligible, false);
  assert.equal(sample?.eligibility_reason, 'participants_too_spread_horizontally');
});

test('participant near an edge is clamped to the real canvas', () => {
  const sample = createFocusGeometrySample(sampleInput([
    { x: 102, y: 54, width: 42, height: 76 },
  ]));

  assert.equal(sample?.screen_bounds.x, 0);
  assert.equal(sample?.screen_bounds.y, 0);
  assert.ok(sample && sample.screen_bounds.width <= sample.canvas_resolution.width);
});

test('sampling envelope preserves short movement without changing identity', () => {
  const first = createFocusGeometrySample(sampleInput([
    { x: 350, y: 180, width: 42, height: 76 },
  ]));
  const secondInput = sampleInput([{ x: 366, y: 184, width: 42, height: 76 }]);
  secondInput.sampledAt = '2026-09-04T12:00:00.100Z';
  const second = createFocusGeometrySample(secondInput);
  assert.ok(first && second);

  const merged = mergeFocusGeometrySamples([first, second]);
  assert.equal(merged?.sample_count, 2);
  assert.equal(merged?.first_sampled_at, first.sampled_at);
  assert.equal(merged?.sampled_at, second.sampled_at);
  assert.ok(merged && merged.screen_bounds.x <= first.screen_bounds.x);
  assert.ok(merged && merged.screen_bounds.x + merged.screen_bounds.width
    >= second.screen_bounds.x + second.screen_bounds.width);
});
