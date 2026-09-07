import assert from 'node:assert/strict';
import test from 'node:test';

import {
  CAPTURE_PARAMETERS,
  addCaptureChunk,
  attachCaptureFocusRegion,
  beginOrExtendCapture,
  captureBufferDurationMs,
  captureEligible,
  captureReadyToFinalize,
  captureTemporalFocus,
  createCaptureState,
  markCaptureFailed,
  markCaptureSaved,
  markCaptureUploading,
  setCaptureEnabledState,
  type CaptureParameters,
  type CaptureState,
  type CaptureTrigger,
} from '../src/aquarium/capture.ts';
import type { AuthoritativeFocusRegion } from '../src/aquarium/focusFraming.ts';

const parameters: CaptureParameters = {
  ...CAPTURE_PARAMETERS,
  preRollMs: 15_000,
  postRollMs: 20_000,
  maximumSessionMs: 50_000,
  maximumBufferBytes: 10,
  maximumBufferChunks: 3,
  maximumSecondaryTriggers: 2,
};

function enabledState(): CaptureState<string> {
  return {
    ...createCaptureState<string>(true),
    support: 'SUPPORTED',
    mimeType: 'video/webm;codecs=vp8',
    codec: 'vp8',
    recordingActive: true,
  };
}

function trigger(
  eventId: string,
  level: CaptureTrigger['directedMomentLevel'] = 'FOCUS',
  storyThreadId: string | null = 'goal:agent-01',
): CaptureTrigger {
  return {
    eventId,
    eventType: 'GOAL_COMPLETED',
    eventSequence: Number(eventId.replace(/\D/g, '')) || null,
    score: level === 'HIGHLIGHT' ? 85 : 70,
    scoreComponents: { base: 62, rarity: 8, repetition: 0, magnitude: 0, continuity: 5 },
    category: 'personal_goal',
    participantIds: ['agent-01'],
    storyThreadId,
    simulatedTimestamp: 4_320,
    directedMomentLevel: level,
    manualTest: level === 'MANUAL_TEST',
  };
}

function focusRegion(eventId: string): AuthoritativeFocusRegion {
  return {
    source: 'PHASER_DIRECTOR',
    source_type: 'DIRECTED_MOMENT_PARTICIPANTS',
    confidence: 'AUTHORITATIVE',
    event_id: eventId,
    participant_ids: ['agent-01'],
    world_bounds: { x: 300, y: 160, width: 120, height: 180 },
    screen_bounds: { x: 200, y: 110, width: 120, height: 180 },
    normalized_bounds: { x: 0.25, y: 0.183333, width: 0.15, height: 0.3 },
    canvas_resolution: { width: 800, height: 600 },
    camera_state: { scroll_x: 100, scroll_y: 50, zoom: 1, viewport_width: 800, viewport_height: 600 },
    director_level: 'FOCUS',
    simulated_timestamp: 4_320,
    first_sampled_at: '2026-09-04T12:00:00.000Z',
    sampled_at: '2026-09-04T12:00:00.000Z',
    sample_count: 12,
    crop_eligible: true,
    eligibility_reason: 'authoritative_focus_envelope',
  };
}

test('rolling buffer expires old chunks and enforces byte/chunk caps', () => {
  let state = enabledState();
  state = addCaptureChunk(state, { id: 1, startedAtMs: 0, endedAtMs: 1_000, bytes: 4, data: 'a' }, 1_000, parameters);
  state = addCaptureChunk(state, { id: 2, startedAtMs: 1_000, endedAtMs: 2_000, bytes: 4, data: 'b' }, 2_000, parameters);
  state = addCaptureChunk(state, { id: 3, startedAtMs: 2_000, endedAtMs: 3_000, bytes: 4, data: 'c' }, 3_000, parameters);
  assert.deepEqual(state.buffer.map((chunk) => chunk.id), [2, 3]);
  assert.equal(state.bufferBytes, 8);

  state = addCaptureChunk(state, { id: 4, startedAtMs: 18_000, endedAtMs: 19_000, bytes: 2, data: 'd' }, 19_000, parameters);
  assert.deepEqual(state.buffer.map((chunk) => chunk.id), [4]);
  assert.equal(captureBufferDurationMs(state), 1_000);
});

test('CARD is ineligible while FOCUS, HIGHLIGHT, and explicit manual test are eligible', () => {
  const card = { ...trigger('1'), directedMomentLevel: 'CARD' as const };
  assert.equal(captureEligible(card, parameters), false);
  assert.equal(captureEligible(trigger('2', 'FOCUS'), parameters), true);
  assert.equal(captureEligible(trigger('3', 'HIGHLIGHT'), parameters), true);
  assert.equal(captureEligible(trigger('4', 'MANUAL_TEST'), parameters), true);
});

test('FOCUS begins one session with available pre-roll and planned post-roll', () => {
  const state = beginOrExtendCapture(
    enabledState(), trigger('10'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  assert.equal(state.activeSession?.primaryTrigger.eventId, '10');
  assert.equal(state.activeSession?.actualPreRollMs, 10_000);
  assert.equal(state.activeSession?.plannedEndAtMs, 40_000);
  assert.equal(captureReadyToFinalize(state, 39_999), false);
  assert.equal(captureReadyToFinalize(state, 40_000), true);
});

test('authoritative focus attaches only to the matching immutable primary trigger', () => {
  const state = beginOrExtendCapture(
    enabledState(), trigger('10'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  const mismatched = attachCaptureFocusRegion(state, focusRegion('11'));
  assert.equal(mismatched.activeSession?.focusRegion, null);

  const attached = attachCaptureFocusRegion(state, focusRegion('10'));
  assert.equal(attached.activeSession?.focusRegion?.event_id, '10');
  assert.equal(state.activeSession?.focusRegion, null);
});

test('capture derives deterministic raw-relative temporal validity from real sampling', () => {
  let state = beginOrExtendCapture(
    enabledState(), trigger('10'), null, 20_000, 14_000,
    '2026-09-04T12:00:00.000Z', 'session-1', parameters,
  );
  const region = focusRegion('10');
  region.first_sampled_at = '2026-09-04T12:00:06.500Z';
  region.sampled_at = '2026-09-04T12:00:08.100Z';
  state = attachCaptureFocusRegion(state, region);
  const session = state.activeSession;
  assert.ok(session);
  session.resultingDurationMs = 26_000;

  assert.deepEqual(captureTemporalFocus(session), {
    event_at: '2026-09-04T12:00:06.000Z',
    focus_valid_from: '2026-09-04T12:00:06.500Z',
    focus_valid_until: '2026-09-04T12:00:08.100Z',
    event_offset_seconds: 6,
    focus_start_seconds: 6.5,
    focus_end_seconds: 8.1,
  });

  session.focusRegion = { ...region, first_sampled_at: '2026-09-04T11:59:59.000Z' };
  assert.equal(captureTemporalFocus(session), null);
});

test('active post-roll retains the pre-roll chunks until the session is finalized', () => {
  let state = enabledState();
  state = addCaptureChunk(state, { id: 1, startedAtMs: 10_000, endedAtMs: 11_000, bytes: 2, data: 'pre' }, 11_000, parameters);
  state = beginOrExtendCapture(
    state, trigger('10'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  state = addCaptureChunk(state, { id: 2, startedAtMs: 39_000, endedAtMs: 40_000, bytes: 2, data: 'post' }, 40_000, parameters);
  assert.deepEqual(state.buffer.map((chunk) => chunk.data), ['pre', 'post']);
});

test('nearby eligible events extend one encoder session and preserve the primary trigger', () => {
  let state = beginOrExtendCapture(
    enabledState(), trigger('10'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  state = beginOrExtendCapture(
    state, trigger('11', 'HIGHLIGHT'), null, 28_000, 10_000,
    'ignored', 'session-2', parameters,
  );
  assert.equal(state.activeSession?.id, 'session-1');
  assert.equal(state.activeSession?.primaryTrigger.eventId, '10');
  assert.deepEqual(state.activeSession?.secondaryTriggers.map((item) => item.eventId), ['11']);
  assert.equal(state.activeSession?.plannedEndAtMs, 48_000);
});

test('session extensions remain bounded by total clip duration and secondary limit', () => {
  let state = beginOrExtendCapture(
    enabledState(), trigger('1'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  state = beginOrExtendCapture(state, trigger('2'), null, 45_000, 10_000, '', '', parameters);
  state = beginOrExtendCapture(state, trigger('3'), null, 50_000, 10_000, '', '', parameters);
  state = beginOrExtendCapture(state, trigger('4'), null, 55_000, 10_000, '', '', parameters);
  assert.equal(state.activeSession?.plannedEndAtMs, 60_000);
  assert.deepEqual(state.activeSession?.secondaryTriggers.map((item) => item.eventId), ['2', '3']);
});

test('Capture OFF clears buffer/session and blocks new sessions', () => {
  let state = beginOrExtendCapture(
    enabledState(), trigger('1'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  state = addCaptureChunk(state, { id: 1, startedAtMs: 10_000, endedAtMs: 11_000, bytes: 3, data: 'x' }, 11_000, parameters);
  state = setCaptureEnabledState(state, false);
  assert.equal(state.activeSession, null);
  assert.equal(state.buffer.length, 0);
  assert.equal(state.recordingActive, false);
  const unchanged = beginOrExtendCapture(state, trigger('2'), null, 30_000, 20_000, '', '', parameters);
  assert.equal(unchanged.activeSession, null);
});

test('finalization, successful upload, and bounded upload error remain observable', () => {
  let state = beginOrExtendCapture(
    enabledState(), trigger('1'), null, 20_000, 10_000,
    '2026-09-01T12:00:00.000Z', 'session-1', parameters,
  );
  state = markCaptureUploading(state, 41_000);
  assert.equal(state.pendingUpload?.resultingDurationMs, 31_000);
  state = markCaptureFailed(state, 'backend indisponível');
  assert.equal(state.error, 'backend indisponível');
  assert.equal(state.retryAvailable, true);
  assert.equal(state.lastSession?.status, 'ERROR');

  state = beginOrExtendCapture(state, trigger('2', 'HIGHLIGHT'), null, 50_000, 45_000, '', 'session-2', parameters);
  state = markCaptureUploading(state, 71_000);
  state = markCaptureSaved(state, {
    capture_id: 'server-id',
    video_filename: 'clip.webm',
    metadata_filename: 'clip.json',
    size_bytes: 999,
    mime_type: 'video/webm;codecs=vp8',
    saved_at: '2026-09-01T12:00:00Z',
  });
  assert.equal(state.rawClipCount, 1);
  assert.equal(state.lastClip?.video_filename, 'clip.webm');
  assert.equal(state.retryAvailable, false);
});

test('capture transitions do not mutate the prior state or trigger', () => {
  const original = enabledState();
  const incoming = trigger('9');
  const frozenState = structuredClone(original);
  const frozenTrigger = structuredClone(incoming);
  beginOrExtendCapture(original, incoming, null, 20_000, 10_000, '', 'session', parameters);
  assert.deepEqual(original, frozenState);
  assert.deepEqual(incoming, frozenTrigger);
});
