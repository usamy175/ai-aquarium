import type { DirectedMoment, PresentationLevel } from './director';
import type { EventScoreComponents, ScoredEvent, StoryCategory, WorldEvent } from '../types';
import type { AuthoritativeFocusRegion } from './focusFraming';

export type CaptureStatus = 'CAPTURING' | 'FINALIZING' | 'UPLOADING' | 'SAVED' | 'ERROR';
export type CaptureSupport = 'UNKNOWN' | 'SUPPORTED' | 'UNSUPPORTED';
export type CaptureCategory = StoryCategory | 'manual_test';
export type CaptureLevel = PresentationLevel | 'MANUAL_TEST';

export interface CaptureParameters {
  preRollMs: number;
  postRollMs: number;
  maximumSessionMs: number;
  chunkTimesliceMs: number;
  maximumBufferBytes: number;
  maximumBufferChunks: number;
  maximumSecondaryTriggers: number;
  fps: number;
  videoBitsPerSecond: number;
  eligibleLevels: readonly PresentationLevel[];
}

export const CAPTURE_PARAMETERS: CaptureParameters = {
  preRollMs: 15_000,
  postRollMs: 20_000,
  maximumSessionMs: 50_000,
  chunkTimesliceMs: 1_000,
  maximumBufferBytes: 32 * 1024 * 1024,
  maximumBufferChunks: 64,
  maximumSecondaryTriggers: 16,
  fps: 30,
  videoBitsPerSecond: 2_500_000,
  eligibleLevels: ['FOCUS', 'HIGHLIGHT'],
};

export interface CaptureFileReference {
  capture_id: string;
  video_filename: string;
  metadata_filename: string;
  size_bytes: number;
  mime_type: string;
  saved_at: string;
}

export interface CaptureTrigger {
  eventId: string;
  eventType: string;
  eventSequence: number | null;
  score: number | null;
  scoreComponents: EventScoreComponents | null;
  category: CaptureCategory;
  participantIds: string[];
  storyThreadId: string | null;
  simulatedTimestamp: number;
  directedMomentLevel: CaptureLevel;
  manualTest: boolean;
}

export interface CaptureSession {
  id: string;
  primaryTrigger: CaptureTrigger;
  directedMoment: DirectedMoment | null;
  score: number | null;
  category: CaptureCategory;
  participantIds: string[];
  storyThreadId: string | null;
  simulatedTimestamp: number;
  realCaptureStartedAt: string;
  captureStartedAtMs: number;
  triggerReceivedAtMs: number;
  requestedPreRollMs: number;
  requestedPostRollMs: number;
  actualPreRollMs: number;
  plannedEndAtMs: number;
  maximumEndAtMs: number;
  resultingDurationMs: number | null;
  status: CaptureStatus;
  result: CaptureFileReference | null;
  error: string | null;
  secondaryTriggers: CaptureTrigger[];
  focusRegion: AuthoritativeFocusRegion | null;
}

export interface CaptureTemporalFocus {
  event_at: string;
  focus_valid_from: string;
  focus_valid_until: string;
  event_offset_seconds: number;
  focus_start_seconds: number;
  focus_end_seconds: number;
}

export interface BufferedCaptureChunk<T = unknown> {
  id: number;
  startedAtMs: number;
  endedAtMs: number;
  bytes: number;
  data: T;
}

export interface CaptureState<T = unknown> {
  enabled: boolean;
  support: CaptureSupport;
  mimeType: string | null;
  codec: string | null;
  recordingActive: boolean;
  buffer: BufferedCaptureChunk<T>[];
  bufferBytes: number;
  activeSession: CaptureSession | null;
  pendingUpload: CaptureSession | null;
  lastSession: CaptureSession | null;
  rawClipCount: number;
  lastClip: CaptureFileReference | null;
  error: string | null;
  retryAvailable: boolean;
}

export function createCaptureState<T>(enabled = false): CaptureState<T> {
  return {
    enabled,
    support: 'UNKNOWN',
    mimeType: null,
    codec: null,
    recordingActive: false,
    buffer: [],
    bufferBytes: 0,
    activeSession: null,
    pendingUpload: null,
    lastSession: null,
    rawClipCount: 0,
    lastClip: null,
    error: null,
    retryAvailable: false,
  };
}

export function cloneCaptureState<T>(state: CaptureState<T>): CaptureState<T> {
  return {
    ...state,
    buffer: [...state.buffer],
    activeSession: state.activeSession ? cloneSession(state.activeSession) : null,
    pendingUpload: state.pendingUpload ? cloneSession(state.pendingUpload) : null,
    lastSession: state.lastSession ? cloneSession(state.lastSession) : null,
  };
}

function cloneSession(session: CaptureSession): CaptureSession {
  return {
    ...session,
    primaryTrigger: { ...session.primaryTrigger, participantIds: [...session.primaryTrigger.participantIds] },
    participantIds: [...session.participantIds],
    secondaryTriggers: session.secondaryTriggers.map((trigger) => ({
      ...trigger,
      participantIds: [...trigger.participantIds],
    })),
    focusRegion: session.focusRegion ? structuredClone(session.focusRegion) : null,
  };
}

export function setCaptureEnabledState<T>(state: CaptureState<T>, enabled: boolean): CaptureState<T> {
  const next = cloneCaptureState(state);
  next.enabled = enabled;
  next.error = null;
  if (!enabled) {
    next.recordingActive = false;
    next.buffer = [];
    next.bufferBytes = 0;
    next.activeSession = null;
    next.pendingUpload = null;
    next.retryAvailable = false;
  }
  return next;
}

export function addCaptureChunk<T>(
  state: CaptureState<T>,
  chunk: BufferedCaptureChunk<T>,
  nowMs: number,
  parameters = CAPTURE_PARAMETERS,
): CaptureState<T> {
  if (!state.enabled || chunk.bytes <= 0) return state;
  const next = cloneCaptureState(state);
  next.buffer.push(chunk);
  const oldestAllowed = next.activeSession?.captureStartedAtMs ?? nowMs - parameters.preRollMs;
  while (next.buffer[0] && next.buffer[0].endedAtMs < oldestAllowed) next.buffer.shift();
  let bytes = next.buffer.reduce((total, item) => total + item.bytes, 0);
  while (
    next.buffer.length > parameters.maximumBufferChunks
    || (bytes > parameters.maximumBufferBytes && next.buffer.length > 1)
  ) {
    const removed = next.buffer.shift();
    bytes -= removed?.bytes ?? 0;
  }
  next.bufferBytes = bytes;
  return next;
}

export function clearCaptureBuffer<T>(state: CaptureState<T>): CaptureState<T> {
  return { ...cloneCaptureState(state), buffer: [], bufferBytes: 0 };
}

export function captureTriggerFromMoment(
  moment: DirectedMoment,
  scoredEvent: ScoredEvent,
): CaptureTrigger {
  return {
    eventId: scoredEvent.event_id,
    eventType: scoredEvent.event_type,
    eventSequence: scoredEvent.event_sequence,
    score: scoredEvent.score,
    scoreComponents: { ...scoredEvent.components },
    category: scoredEvent.category,
    participantIds: [...scoredEvent.participant_ids],
    storyThreadId: scoredEvent.story_thread_id,
    simulatedTimestamp: scoredEvent.world_timestamp,
    directedMomentLevel: moment.presentationLevel as CaptureLevel,
    manualTest: false,
  };
}

export function manualCaptureTrigger(simulatedTimestamp: number): CaptureTrigger {
  return {
    eventId: `manual-test-${simulatedTimestamp}`,
    eventType: 'MANUAL_TEST',
    eventSequence: null,
    score: null,
    scoreComponents: null,
    category: 'manual_test',
    participantIds: [],
    storyThreadId: null,
    simulatedTimestamp,
    directedMomentLevel: 'MANUAL_TEST',
    manualTest: true,
  };
}

export function captureEligible(
  trigger: CaptureTrigger,
  parameters = CAPTURE_PARAMETERS,
): boolean {
  return trigger.manualTest || (
    trigger.directedMomentLevel !== 'MANUAL_TEST'
    && parameters.eligibleLevels.includes(trigger.directedMomentLevel)
  );
}

export function beginOrExtendCapture<T>(
  state: CaptureState<T>,
  trigger: CaptureTrigger,
  directedMoment: DirectedMoment | null,
  nowMs: number,
  recorderStartedAtMs: number,
  recorderStartedAtIso: string,
  sessionId: string,
  parameters = CAPTURE_PARAMETERS,
): CaptureState<T> {
  if (!state.enabled || state.support !== 'SUPPORTED' || !captureEligible(trigger, parameters)) {
    return state;
  }
  const next = cloneCaptureState(state);
  if (next.activeSession?.status === 'CAPTURING') {
    if (
      trigger.eventId !== next.activeSession.primaryTrigger.eventId
      && !next.activeSession.secondaryTriggers.some((item) => item.eventId === trigger.eventId)
      && next.activeSession.secondaryTriggers.length < parameters.maximumSecondaryTriggers
    ) {
      next.activeSession.secondaryTriggers.push({ ...trigger, participantIds: [...trigger.participantIds] });
    }
    next.activeSession.plannedEndAtMs = Math.min(
      next.activeSession.maximumEndAtMs,
      Math.max(next.activeSession.plannedEndAtMs, nowMs + parameters.postRollMs),
    );
    return next;
  }

  const actualPreRollMs = Math.max(0, Math.min(parameters.preRollMs, nowMs - recorderStartedAtMs));
  next.activeSession = {
    id: sessionId,
    primaryTrigger: { ...trigger, participantIds: [...trigger.participantIds] },
    directedMoment,
    score: trigger.score,
    category: trigger.category,
    participantIds: [...trigger.participantIds],
    storyThreadId: trigger.storyThreadId,
    simulatedTimestamp: trigger.simulatedTimestamp,
    realCaptureStartedAt: recorderStartedAtIso,
    captureStartedAtMs: recorderStartedAtMs,
    triggerReceivedAtMs: nowMs,
    requestedPreRollMs: parameters.preRollMs,
    requestedPostRollMs: parameters.postRollMs,
    actualPreRollMs,
    plannedEndAtMs: Math.min(
      nowMs + parameters.postRollMs,
      recorderStartedAtMs + parameters.maximumSessionMs,
    ),
    maximumEndAtMs: recorderStartedAtMs + parameters.maximumSessionMs,
    resultingDurationMs: null,
    status: 'CAPTURING',
    result: null,
    error: null,
    secondaryTriggers: [],
    focusRegion: null,
  };
  return next;
}

export function attachCaptureFocusRegion<T>(
  state: CaptureState<T>,
  region: AuthoritativeFocusRegion,
): CaptureState<T> {
  const session = state.activeSession;
  if (
    !session
    || session.primaryTrigger.eventId !== region.event_id
    || session.primaryTrigger.directedMomentLevel === 'MANUAL_TEST'
    || region.director_level !== session.primaryTrigger.directedMomentLevel
    || region.participant_ids.join('|') !== session.primaryTrigger.participantIds.join('|')
  ) return state;
  const next = cloneCaptureState(state);
  if (next.activeSession) next.activeSession.focusRegion = structuredClone(region);
  return next;
}

function secondsBetween(laterMs: number, earlierMs: number): number {
  return Math.round((laterMs - earlierMs) / 10) / 100;
}

export function captureTemporalFocus(
  session: CaptureSession,
): CaptureTemporalFocus | null {
  const region = session.focusRegion;
  const durationMs = session.resultingDurationMs;
  if (!region || durationMs === null) return null;
  const captureStartedAtMs = Date.parse(session.realCaptureStartedAt);
  const focusStartedAtMs = Date.parse(region.first_sampled_at);
  const focusEndedAtMs = Date.parse(region.sampled_at);
  const eventAtMs = captureStartedAtMs + session.actualPreRollMs;
  const captureEndedAtMs = captureStartedAtMs + durationMs;
  if (
    ![captureStartedAtMs, focusStartedAtMs, focusEndedAtMs, eventAtMs].every(Number.isFinite)
    || focusStartedAtMs < captureStartedAtMs
    || eventAtMs < captureStartedAtMs
    || eventAtMs > focusStartedAtMs
    || focusStartedAtMs > focusEndedAtMs
    || focusEndedAtMs > captureEndedAtMs + 250
  ) return null;
  return {
    event_at: new Date(eventAtMs).toISOString(),
    focus_valid_from: new Date(focusStartedAtMs).toISOString(),
    focus_valid_until: new Date(focusEndedAtMs).toISOString(),
    event_offset_seconds: secondsBetween(eventAtMs, captureStartedAtMs),
    focus_start_seconds: secondsBetween(focusStartedAtMs, captureStartedAtMs),
    focus_end_seconds: secondsBetween(focusEndedAtMs, captureStartedAtMs),
  };
}

export function captureReadyToFinalize<T>(state: CaptureState<T>, nowMs: number): boolean {
  return Boolean(
    state.enabled
      && state.activeSession?.status === 'CAPTURING'
      && nowMs >= state.activeSession.plannedEndAtMs,
  );
}

export function markCaptureUploading<T>(state: CaptureState<T>, endedAtMs: number): CaptureState<T> {
  if (!state.activeSession) return state;
  const next = cloneCaptureState(state);
  const session = next.activeSession;
  if (!session) return state;
  session.status = 'UPLOADING';
  session.resultingDurationMs = Math.max(1, endedAtMs - session.captureStartedAtMs);
  next.pendingUpload = session;
  next.activeSession = null;
  return next;
}

export function markCaptureSaved<T>(
  state: CaptureState<T>,
  result: CaptureFileReference,
): CaptureState<T> {
  if (!state.pendingUpload) return state;
  const next = cloneCaptureState(state);
  next.pendingUpload!.status = 'SAVED';
  next.pendingUpload!.result = result;
  next.lastSession = next.pendingUpload;
  next.pendingUpload = null;
  next.rawClipCount += 1;
  next.lastClip = result;
  next.error = null;
  next.retryAvailable = false;
  return next;
}

export function markCaptureFailed<T>(state: CaptureState<T>, message: string): CaptureState<T> {
  const next = cloneCaptureState(state);
  const session = next.pendingUpload ?? next.activeSession;
  if (session) {
    session.status = 'ERROR';
    session.error = message;
    next.lastSession = session;
  }
  next.pendingUpload = null;
  next.activeSession = null;
  next.error = message;
  next.retryAvailable = true;
  return next;
}

export function captureBufferDurationMs<T>(state: CaptureState<T>): number {
  const first = state.buffer[0];
  const last = state.buffer.at(-1);
  return first && last ? Math.max(0, last.endedAtMs - first.startedAtMs) : 0;
}

export function captureTriggerMetadata(trigger: CaptureTrigger): Record<string, unknown> {
  return {
    event_id: trigger.eventId,
    event_type: trigger.eventType,
    event_sequence: trigger.eventSequence,
    score: trigger.score,
    score_components: trigger.scoreComponents,
    category: trigger.category,
    participant_ids: trigger.participantIds,
    story_thread_id: trigger.storyThreadId,
    simulated_timestamp: trigger.simulatedTimestamp,
    directed_moment_level: trigger.directedMomentLevel,
    manual_test: trigger.manualTest,
  };
}

export function sourceEventMatchesTrigger(event: WorldEvent | null, trigger: CaptureTrigger): boolean {
  return event === null || event.id === trigger.eventId;
}
