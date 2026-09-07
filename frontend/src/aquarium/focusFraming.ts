import type { DirectedMoment, PresentationLevel } from './director';

export interface FocusRectangle {
  x: number;
  y: number;
  width: number;
  height: number;
}
export interface FocusResolution {
  width: number;
  height: number;
}

export interface FocusCameraState {
  scroll_x: number;
  scroll_y: number;
  zoom: number;
  viewport_width: number;
  viewport_height: number;
}

export interface AuthoritativeFocusRegion {
  source: 'PHASER_DIRECTOR';
  source_type: 'DIRECTED_MOMENT_PARTICIPANTS';
  confidence: 'AUTHORITATIVE';
  event_id: string;
  participant_ids: string[];
  world_bounds: FocusRectangle;
  screen_bounds: FocusRectangle;
  normalized_bounds: FocusRectangle;
  canvas_resolution: FocusResolution;
  camera_state: FocusCameraState;
  director_level: Extract<PresentationLevel, 'FOCUS' | 'HIGHLIGHT'>;
  simulated_timestamp: number;
  first_sampled_at: string;
  sampled_at: string;
  sample_count: number;
  crop_eligible: boolean;
  eligibility_reason: string;
}

export interface FocusFramingParameters {
  settleDelayMs: number;
  samplingDurationMs: number;
  horizontalPaddingPx: number;
  topPaddingWithoutCommunicationPx: number;
  topPaddingWithCommunicationPx: number;
  bottomPaddingPx: number;
  minimumScreenWidthPx: number;
  minimumScreenHeightPx: number;
  maximumScreenWidthRatio: number;
  maximumScreenHeightRatio: number;
}

export const FOCUS_FRAMING_PARAMETERS: FocusFramingParameters = {
  settleDelayMs: 480,
  samplingDurationMs: 1_650,
  horizontalPaddingPx: 38,
  topPaddingWithoutCommunicationPx: 94,
  topPaddingWithCommunicationPx: 24,
  bottomPaddingPx: 28,
  minimumScreenWidthPx: 92,
  minimumScreenHeightPx: 126,
  maximumScreenWidthRatio: 0.72,
  maximumScreenHeightRatio: 0.88,
};

export interface FocusGeometrySampleInput {
  moment: DirectedMoment;
  participantBounds: FocusRectangle[];
  communicationBounds: FocusRectangle[];
  cameraWorldView: FocusRectangle;
  cameraState: FocusCameraState;
  canvasResolution: FocusResolution;
  sampledAt: string;
}

function finiteRectangle(rectangle: FocusRectangle): boolean {
  return Number.isFinite(rectangle.x)
    && Number.isFinite(rectangle.y)
    && Number.isFinite(rectangle.width)
    && Number.isFinite(rectangle.height)
    && rectangle.width > 0
    && rectangle.height > 0;
}

function unionRectangles(rectangles: readonly FocusRectangle[]): FocusRectangle | null {
  const valid = rectangles.filter(finiteRectangle);
  if (valid.length === 0) return null;
  const left = Math.min(...valid.map((item) => item.x));
  const top = Math.min(...valid.map((item) => item.y));
  const right = Math.max(...valid.map((item) => item.x + item.width));
  const bottom = Math.max(...valid.map((item) => item.y + item.height));
  return { x: left, y: top, width: right - left, height: bottom - top };
}

function roundRectangle(rectangle: FocusRectangle, digits = 3): FocusRectangle {
  const factor = 10 ** digits;
  return {
    x: Math.round(rectangle.x * factor) / factor,
    y: Math.round(rectangle.y * factor) / factor,
    width: Math.round(rectangle.width * factor) / factor,
    height: Math.round(rectangle.height * factor) / factor,
  };
}

function contains(outer: FocusRectangle, inner: FocusRectangle, tolerance = 0.5): boolean {
  return inner.x >= outer.x - tolerance
    && inner.y >= outer.y - tolerance
    && inner.x + inner.width <= outer.x + outer.width + tolerance
    && inner.y + inner.height <= outer.y + outer.height + tolerance;
}

function clampRectangle(rectangle: FocusRectangle, resolution: FocusResolution): FocusRectangle {
  const left = Math.max(0, Math.min(rectangle.x, resolution.width));
  const top = Math.max(0, Math.min(rectangle.y, resolution.height));
  const right = Math.max(left, Math.min(rectangle.x + rectangle.width, resolution.width));
  const bottom = Math.max(top, Math.min(rectangle.y + rectangle.height, resolution.height));
  return { x: left, y: top, width: right - left, height: bottom - top };
}

function projectToScreen(
  rectangle: FocusRectangle,
  cameraWorldView: FocusRectangle,
  zoom: number,
): FocusRectangle {
  return {
    x: (rectangle.x - cameraWorldView.x) * zoom,
    y: (rectangle.y - cameraWorldView.y) * zoom,
    width: rectangle.width * zoom,
    height: rectangle.height * zoom,
  };
}

function eligibility(
  screenBounds: FocusRectangle,
  participantScreenBounds: readonly FocusRectangle[],
  resolution: FocusResolution,
  parameters: FocusFramingParameters,
): { eligible: boolean; reason: string } {
  if (participantScreenBounds.some((item) => !contains(screenBounds, item))) {
    return { eligible: false, reason: 'participant_outside_focus_region' };
  }
  const canvas = { x: 0, y: 0, width: resolution.width, height: resolution.height };
  if (participantScreenBounds.some((item) => !contains(canvas, item))) {
    return { eligible: false, reason: 'participant_outside_canvas' };
  }
  if (
    screenBounds.width < parameters.minimumScreenWidthPx
    || screenBounds.height < parameters.minimumScreenHeightPx
  ) return { eligible: false, reason: 'focus_region_too_small' };
  if (screenBounds.width / resolution.width > parameters.maximumScreenWidthRatio) {
    return { eligible: false, reason: 'participants_too_spread_horizontally' };
  }
  if (screenBounds.height / resolution.height > parameters.maximumScreenHeightRatio) {
    return { eligible: false, reason: 'participants_too_spread_vertically' };
  }
  return { eligible: true, reason: 'authoritative_participants_and_context' };
}

export function createFocusGeometrySample(
  input: FocusGeometrySampleInput,
  parameters = FOCUS_FRAMING_PARAMETERS,
): AuthoritativeFocusRegion | null {
  if (
    (input.moment.presentationLevel !== 'FOCUS' && input.moment.presentationLevel !== 'HIGHLIGHT')
    || input.moment.suggestedFocus !== 'AGENTS'
    || input.moment.participantIds.length === 0
    || input.participantBounds.length !== input.moment.participantIds.length
    || input.cameraState.zoom <= 0
    || input.canvasResolution.width <= 0
    || input.canvasResolution.height <= 0
  ) return null;

  const participantUnion = unionRectangles(input.participantBounds);
  const contentUnion = unionRectangles([...input.participantBounds, ...input.communicationBounds]);
  if (!participantUnion || !contentUnion) return null;
  const zoom = input.cameraState.zoom;
  const paddedWorld = {
    x: contentUnion.x - parameters.horizontalPaddingPx / zoom,
    y: contentUnion.y - (
      input.communicationBounds.length > 0
        ? parameters.topPaddingWithCommunicationPx
        : parameters.topPaddingWithoutCommunicationPx
    ) / zoom,
    width: contentUnion.width + 2 * parameters.horizontalPaddingPx / zoom,
    height: contentUnion.height + (
      input.communicationBounds.length > 0
        ? parameters.topPaddingWithCommunicationPx
        : parameters.topPaddingWithoutCommunicationPx
    ) / zoom + parameters.bottomPaddingPx / zoom,
  };
  const projected = projectToScreen(paddedWorld, input.cameraWorldView, zoom);
  const screenBounds = clampRectangle(projected, input.canvasResolution);
  const participantScreenBounds = input.participantBounds.map((item) => (
    projectToScreen(item, input.cameraWorldView, zoom)
  ));
  const crop = eligibility(screenBounds, participantScreenBounds, input.canvasResolution, parameters);
  return {
    source: 'PHASER_DIRECTOR',
    source_type: 'DIRECTED_MOMENT_PARTICIPANTS',
    confidence: 'AUTHORITATIVE',
    event_id: input.moment.eventId,
    participant_ids: [...input.moment.participantIds],
    world_bounds: roundRectangle(paddedWorld),
    screen_bounds: roundRectangle(screenBounds),
    normalized_bounds: roundRectangle({
      x: screenBounds.x / input.canvasResolution.width,
      y: screenBounds.y / input.canvasResolution.height,
      width: screenBounds.width / input.canvasResolution.width,
      height: screenBounds.height / input.canvasResolution.height,
    }, 6),
    canvas_resolution: { ...input.canvasResolution },
    camera_state: { ...input.cameraState },
    director_level: input.moment.presentationLevel,
    simulated_timestamp: input.moment.simulatedTimestamp,
    first_sampled_at: input.sampledAt,
    sampled_at: input.sampledAt,
    sample_count: 1,
    crop_eligible: crop.eligible,
    eligibility_reason: crop.reason,
  };
}

export function mergeFocusGeometrySamples(
  samples: readonly AuthoritativeFocusRegion[],
  parameters = FOCUS_FRAMING_PARAMETERS,
): AuthoritativeFocusRegion | null {
  const first = samples[0];
  if (!first) return null;
  const compatible = samples.filter((sample) => (
    sample.event_id === first.event_id
    && sample.canvas_resolution.width === first.canvas_resolution.width
    && sample.canvas_resolution.height === first.canvas_resolution.height
    && sample.participant_ids.join('|') === first.participant_ids.join('|')
  ));
  if (compatible.length === 0) return null;
  const screenBounds = unionRectangles(compatible.map((sample) => sample.screen_bounds));
  const worldBounds = unionRectangles(compatible.map((sample) => sample.world_bounds));
  if (!screenBounds || !worldBounds) return null;
  const resolution = first.canvas_resolution;
  const clamped = clampRectangle(screenBounds, resolution);
  let eligible = compatible.every((sample) => sample.crop_eligible);
  let reason = eligible ? 'authoritative_focus_envelope' : (
    compatible.find((sample) => !sample.crop_eligible)?.eligibility_reason ?? 'unsafe_focus_sample'
  );
  if (clamped.width / resolution.width > parameters.maximumScreenWidthRatio) {
    eligible = false;
    reason = 'focus_envelope_too_wide';
  }
  if (clamped.height / resolution.height > parameters.maximumScreenHeightRatio) {
    eligible = false;
    reason = 'focus_envelope_too_tall';
  }
  const last = compatible.at(-1) ?? first;
  return {
    ...last,
    first_sampled_at: first.first_sampled_at,
    world_bounds: roundRectangle(worldBounds),
    screen_bounds: roundRectangle(clamped),
    normalized_bounds: roundRectangle({
      x: clamped.x / resolution.width,
      y: clamped.y / resolution.height,
      width: clamped.width / resolution.width,
      height: clamped.height / resolution.height,
    }, 6),
    sample_count: compatible.length,
    crop_eligible: eligible,
    eligibility_reason: reason,
  };
}
