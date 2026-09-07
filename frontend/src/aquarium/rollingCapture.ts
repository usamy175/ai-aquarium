import type { DirectedMoment } from './director';
import type { ScoredEvent } from '../types';
import {
  CAPTURE_PARAMETERS,
  addCaptureChunk,
  attachCaptureFocusRegion,
  beginOrExtendCapture,
  captureReadyToFinalize,
  captureTemporalFocus,
  captureTriggerFromMoment,
  clearCaptureBuffer,
  cloneCaptureState,
  createCaptureState,
  manualCaptureTrigger,
  markCaptureFailed,
  markCaptureSaved,
  markCaptureUploading,
  setCaptureEnabledState,
  type CaptureFileReference,
  type CaptureParameters,
  type CaptureSession,
  type CaptureState,
  type CaptureTrigger,
} from './capture';
import type { AuthoritativeFocusRegion } from './focusFraming';

const CAPTURE_MIME_PREFERENCES = [
  'video/webm;codecs=vp9',
  'video/webm;codecs=vp8',
  'video/webm',
] as const;

type StopPurpose = 'OFF' | 'ROTATE' | 'FINALIZE' | 'ERROR';

interface RetryPayload {
  blob: Blob;
  metadata: Record<string, unknown>;
}

function apiCaptureUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return configured
    ? new URL('/api/captures/raw', configured).toString()
    : 'http://127.0.0.1:8000/api/captures/raw';
}

function utf8Base64(value: string): string {
  const bytes = new TextEncoder().encode(value);
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}

function codecFromMime(mimeType: string): string {
  const match = /codecs=([^;,]+)/i.exec(mimeType);
  return match?.[1]?.toLowerCase() ?? 'webm-default';
}

export function selectCaptureMimeType(mediaRecorder: typeof MediaRecorder): string | null {
  return CAPTURE_MIME_PREFERENCES.find((mime) => mediaRecorder.isTypeSupported(mime)) ?? null;
}

export async function uploadRawCapture(
  blob: Blob,
  metadata: Record<string, unknown>,
  signal?: AbortSignal,
): Promise<CaptureFileReference> {
  const response = await fetch(apiCaptureUrl(), {
    method: 'POST',
    headers: {
      'Content-Type': blob.type,
      'X-Aquarium-Capture-Metadata': utf8Base64(JSON.stringify(metadata)),
    },
    body: blob,
    signal,
  });
  if (!response.ok) {
    let detail = `upload recusado (${response.status})`;
    try {
      const payload = await response.json() as { detail?: string };
      if (payload.detail) detail = payload.detail;
    } catch {
      // A textual fallback is enough; capture failure never escapes into the app.
    }
    throw new Error(detail);
  }
  return await response.json() as CaptureFileReference;
}

export class RollingCaptureController {
  private state: CaptureState<Blob> = createCaptureState<Blob>(false);
  private readonly parameters: CaptureParameters;
  private readonly onChange: (state: CaptureState<Blob>) => void;
  private canvas: HTMLCanvasElement | null = null;
  private stream: MediaStream | null = null;
  private recorder: MediaRecorder | null = null;
  private recorderStartedAtMs = 0;
  private recorderStartedAtIso = '';
  private lastChunkAtMs = 0;
  private chunkSequence = 0;
  private stopPurpose: StopPurpose = 'OFF';
  private rotationTimer: number | null = null;
  private finalizeTimer: number | null = null;
  private retryPayload: RetryPayload | null = null;
  private uploadAbortController: AbortController | null = null;
  private readonly focusRegions = new Map<string, AuthoritativeFocusRegion>();
  private disposed = false;

  constructor(
    onChange: (state: CaptureState<Blob>) => void,
    parameters: CaptureParameters = CAPTURE_PARAMETERS,
  ) {
    this.onChange = onChange;
    this.parameters = parameters;
    this.emit();
  }

  attachCanvas(canvas: HTMLCanvasElement | null): void {
    if (this.canvas === canvas) return;
    const wasEnabled = this.state.enabled;
    this.stop('OFF');
    this.stopStream();
    this.canvas = canvas;
    if (wasEnabled && canvas) this.startCaptureStream();
  }

  setEnabled(enabled: boolean): void {
    if (enabled === this.state.enabled) return;
    this.state = setCaptureEnabledState(this.state, enabled);
    if (!enabled) {
      this.uploadAbortController?.abort();
      this.uploadAbortController = null;
      this.retryPayload = null;
      this.focusRegions.clear();
      this.stop('OFF');
      this.stopStream();
      this.emit();
      return;
    }
    this.startCaptureStream();
  }

  triggerMoment(moment: DirectedMoment, scoredEvent: ScoredEvent): void {
    const trigger = captureTriggerFromMoment(moment, scoredEvent);
    this.trigger(trigger, moment);
  }

  recordFocusRegion(region: AuthoritativeFocusRegion): void {
    this.focusRegions.set(region.event_id, structuredClone(region));
    while (this.focusRegions.size > 24) {
      const oldest = this.focusRegions.keys().next().value as string | undefined;
      if (!oldest) break;
      this.focusRegions.delete(oldest);
    }
    this.state = attachCaptureFocusRegion(this.state, region);
  }

  triggerManual(simulatedTimestamp: number): void {
    const trigger = manualCaptureTrigger(simulatedTimestamp);
    trigger.eventId = `manual-test-${crypto.randomUUID()}`;
    this.trigger(trigger, null);
  }

  retryLastUpload(): void {
    if (!this.state.enabled || !this.retryPayload || this.state.pendingUpload) return;
    const payload = this.retryPayload;
    this.retryPayload = null;
    this.state = {
      ...cloneCaptureState(this.state),
      pendingUpload: this.state.lastSession
        ? { ...this.state.lastSession, status: 'UPLOADING', error: null }
        : null,
      retryAvailable: false,
      error: null,
    };
    this.emit();
    void this.upload(payload.blob, payload.metadata);
  }

  dispose(): void {
    this.disposed = true;
    this.focusRegions.clear();
    this.uploadAbortController?.abort();
    this.clearTimers();
    this.stop('OFF');
    this.stopStream();
  }

  private trigger(trigger: CaptureTrigger, moment: DirectedMoment | null): void {
    if (
      !this.state.enabled
      || this.state.pendingUpload
      || !this.recorder
      || this.recorder.state !== 'recording'
    ) return;
    const nowMs = Date.now();
    const sessionId = crypto.randomUUID();
    const previousSessionId = this.state.activeSession?.id;
    this.state = beginOrExtendCapture(
      this.state,
      trigger,
      moment,
      nowMs,
      this.recorderStartedAtMs,
      this.recorderStartedAtIso,
      sessionId,
      this.parameters,
    );
    const focusRegion = this.focusRegions.get(trigger.eventId);
    if (focusRegion) this.state = attachCaptureFocusRegion(this.state, focusRegion);
    if (!this.state.activeSession) return;
    if (this.state.activeSession.id !== previousSessionId) this.clearRotationTimer();
    this.scheduleFinalize();
    this.emit();
  }

  private startCaptureStream(): void {
    if (this.disposed || !this.state.enabled || !this.canvas) return;
    if (typeof MediaRecorder === 'undefined' || typeof this.canvas.captureStream !== 'function') {
      this.state = {
        ...cloneCaptureState(this.state),
        support: 'UNSUPPORTED',
        error: 'Este navegador não oferece captura de canvas com MediaRecorder.',
      };
      this.emit();
      return;
    }
    const mimeType = selectCaptureMimeType(MediaRecorder);
    if (!mimeType) {
      this.state = {
        ...cloneCaptureState(this.state),
        support: 'UNSUPPORTED',
        error: 'Nenhum formato WebM VP9/VP8 compatível foi encontrado.',
      };
      this.emit();
      return;
    }
    try {
      this.stream = this.canvas.captureStream(this.parameters.fps);
      this.state = {
        ...cloneCaptureState(this.state),
        support: 'SUPPORTED',
        mimeType,
        codec: codecFromMime(mimeType),
        error: null,
      };
      this.startRecorder();
    } catch (error) {
      this.handleError(error);
    }
  }

  private startRecorder(): void {
    if (!this.stream || !this.state.enabled || this.disposed || !this.state.mimeType) return;
    try {
      const recorder = new MediaRecorder(this.stream, {
        mimeType: this.state.mimeType,
        videoBitsPerSecond: this.parameters.videoBitsPerSecond,
      });
      this.recorder = recorder;
      this.recorderStartedAtMs = Date.now();
      this.recorderStartedAtIso = new Date(this.recorderStartedAtMs).toISOString();
      this.lastChunkAtMs = this.recorderStartedAtMs;
      this.stopPurpose = 'OFF';
      this.state = {
        ...clearCaptureBuffer(this.state),
        recordingActive: true,
        mimeType: recorder.mimeType || this.state.mimeType,
        codec: codecFromMime(recorder.mimeType || this.state.mimeType),
      };
      recorder.addEventListener('dataavailable', (event) => this.handleData(event));
      recorder.addEventListener('error', (event) => this.handleError(event.error));
      recorder.addEventListener('stop', () => this.handleStop());
      recorder.start(this.parameters.chunkTimesliceMs);
      this.scheduleRotation();
      this.emit();
    } catch (error) {
      this.handleError(error);
    }
  }

  private handleData(event: BlobEvent): void {
    if (event.data.size <= 0) return;
    const nowMs = Date.now();
    if (
      this.state.bufferBytes + event.data.size > this.parameters.maximumBufferBytes
      || this.state.buffer.length + 1 > this.parameters.maximumBufferChunks
    ) {
      if (this.state.activeSession) {
        this.handleError(new Error('O clipe atingiu o limite estrito de memória.'));
      } else {
        this.stop('ROTATE');
      }
      return;
    }
    this.chunkSequence += 1;
    this.state = addCaptureChunk(this.state, {
      id: this.chunkSequence,
      startedAtMs: this.lastChunkAtMs,
      endedAtMs: nowMs,
      bytes: event.data.size,
      data: event.data,
    }, nowMs, this.parameters);
    this.lastChunkAtMs = nowMs;
    this.emit();
  }

  private scheduleRotation(): void {
    this.clearRotationTimer();
    this.rotationTimer = window.setTimeout(() => {
      this.rotationTimer = null;
      if (this.state.activeSession) return;
      this.stop('ROTATE');
    }, this.parameters.preRollMs);
  }

  private scheduleFinalize(): void {
    if (this.finalizeTimer !== null) window.clearTimeout(this.finalizeTimer);
    const plannedEnd = this.state.activeSession?.plannedEndAtMs;
    if (plannedEnd === undefined) return;
    this.finalizeTimer = window.setTimeout(() => {
      this.finalizeTimer = null;
      const nowMs = Date.now();
      if (captureReadyToFinalize(this.state, nowMs)) this.stop('FINALIZE');
      else this.scheduleFinalize();
    }, Math.max(0, plannedEnd - Date.now()));
  }

  private stop(purpose: StopPurpose): void {
    this.clearTimers();
    this.stopPurpose = purpose;
    const recorder = this.recorder;
    if (recorder?.state === 'recording') {
      try {
        recorder.stop();
      } catch (error) {
        this.handleError(error);
      }
    } else if (purpose === 'OFF') {
      this.recorder = null;
    }
  }

  private handleStop(): void {
    const purpose = this.stopPurpose;
    const endedAtMs = Date.now();
    const mimeType = this.recorder?.mimeType || this.state.mimeType || 'video/webm';
    this.recorder = null;
    this.state = { ...cloneCaptureState(this.state), recordingActive: false };

    if (purpose === 'FINALIZE' && this.state.activeSession) {
      const chunks = this.state.buffer.map((chunk) => chunk.data);
      const blob = new Blob(chunks, { type: mimeType });
      this.state = markCaptureUploading(this.state, endedAtMs);
      const pending = this.state.pendingUpload;
      const metadata = pending ? this.metadataFor(pending, blob, mimeType) : null;
      this.state = clearCaptureBuffer(this.state);
      if (this.state.enabled && !this.disposed) this.startRecorder();
      if (pending && metadata && blob.size > 0) {
        void this.upload(blob, metadata);
      } else {
        this.state = markCaptureFailed(this.state, 'O navegador finalizou um clipe vazio.');
        this.emit();
      }
      return;
    }

    this.state = clearCaptureBuffer(this.state);
    if (purpose === 'ROTATE' && this.state.enabled && !this.disposed) this.startRecorder();
    if (purpose === 'ERROR') this.emit();
  }

  private metadataFor(
    session: CaptureSession,
    blob: Blob,
    mimeType: string,
  ): Record<string, unknown> {
    const canvas = this.canvas;
    const canvasResolution = {
      width: canvas?.width ?? 1,
      height: canvas?.height ?? 1,
    };
    const focusRegion = session.focusRegion
      && session.focusRegion.canvas_resolution.width === canvasResolution.width
      && session.focusRegion.canvas_resolution.height === canvasResolution.height
      ? session.focusRegion
      : null;
    const temporalFocus = focusRegion ? captureTemporalFocus(session) : null;
    return {
      schema_version: '1.1',
      session_id: session.id,
      primary_trigger: this.triggerMetadata(session.primaryTrigger),
      secondary_triggers: session.secondaryTriggers.map((trigger) => this.triggerMetadata(trigger)),
      real_capture_started_at: session.realCaptureStartedAt,
      requested_pre_roll_seconds: session.requestedPreRollMs / 1_000,
      requested_post_roll_seconds: session.requestedPostRollMs / 1_000,
      actual_pre_roll_seconds: session.actualPreRollMs / 1_000,
      actual_duration_seconds: (session.resultingDurationMs ?? 1) / 1_000,
      width: canvasResolution.width,
      height: canvasResolution.height,
      fps: this.parameters.fps,
      mime_type: mimeType,
      codec: codecFromMime(mimeType),
      directed_moment_level: session.primaryTrigger.directedMomentLevel,
      buffer_chunks: this.state.buffer.length,
      buffer_bytes: blob.size,
      focus_region: focusRegion,
      focus_source: focusRegion?.source ?? null,
      focus_participants: focusRegion?.participant_ids ?? [],
      canvas_resolution: canvasResolution,
      camera_state: focusRegion?.camera_state ?? null,
      director_level: session.primaryTrigger.directedMomentLevel,
      focus_timestamps: focusRegion ? {
        simulated_timestamp: focusRegion.simulated_timestamp,
        sampled_at: focusRegion.sampled_at,
        capture_started_at: session.realCaptureStartedAt,
        ...temporalFocus,
      } : null,
    };
  }

  private triggerMetadata(trigger: CaptureTrigger): Record<string, unknown> {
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

  private async upload(blob: Blob, metadata: Record<string, unknown>): Promise<void> {
    this.uploadAbortController = new AbortController();
    try {
      const result = await uploadRawCapture(blob, metadata, this.uploadAbortController.signal);
      if (!this.state.enabled) return;
      this.retryPayload = null;
      this.state = markCaptureSaved(this.state, result);
    } catch (error) {
      if (!this.state.enabled) return;
      const message = error instanceof Error ? error.message : 'Falha desconhecida no upload.';
      this.retryPayload = { blob, metadata };
      this.state = markCaptureFailed(this.state, message);
    } finally {
      this.uploadAbortController = null;
      this.emit();
    }
  }

  private handleError(error: unknown): void {
    const message = error instanceof Error ? error.message : 'Falha do MediaRecorder.';
    this.state = markCaptureFailed(this.state, message);
    this.state = {
      ...this.state,
      recordingActive: false,
      retryAvailable: this.retryPayload !== null,
    };
    this.stop('ERROR');
    this.stopStream();
    this.emit();
  }

  private clearRotationTimer(): void {
    if (this.rotationTimer !== null) window.clearTimeout(this.rotationTimer);
    this.rotationTimer = null;
  }

  private clearTimers(): void {
    this.clearRotationTimer();
    if (this.finalizeTimer !== null) window.clearTimeout(this.finalizeTimer);
    this.finalizeTimer = null;
  }

  private stopStream(): void {
    for (const track of this.stream?.getTracks() ?? []) track.stop();
    this.stream = null;
  }

  private emit(): void {
    if (!this.disposed) this.onChange(cloneCaptureState(this.state));
  }
}
