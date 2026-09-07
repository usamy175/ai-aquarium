from __future__ import annotations

import base64
import binascii
import json
import os
from collections.abc import AsyncIterable
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

ALLOWED_CAPTURE_MIME_TYPES: dict[str, str] = {
    "video/webm": ".webm",
    "video/webm;codecs=vp8": ".webm",
    "video/webm;codecs=vp9": ".webm",
}


class CaptureScoreComponents(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base: float
    rarity: float
    repetition: float
    magnitude: float
    continuity: float


class CaptureTriggerMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=160)
    event_type: str = Field(min_length=1, max_length=80)
    event_sequence: int | None = Field(default=None, ge=0)
    score: float | None = Field(default=None, ge=0, le=100)
    score_components: CaptureScoreComponents | None = None
    category: str = Field(min_length=1, max_length=48)
    participant_ids: list[str] = Field(default_factory=list, max_length=20)
    story_thread_id: str | None = Field(default=None, max_length=200)
    simulated_timestamp: float = Field(ge=0)
    directed_moment_level: Literal["FOCUS", "HIGHLIGHT", "MANUAL_TEST"]
    manual_test: bool = False


class CaptureRectangle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: float
    y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)


class CaptureResolution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: int = Field(ge=1, le=4096)
    height: int = Field(ge=1, le=4096)


class CaptureCameraState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scroll_x: float
    scroll_y: float
    zoom: float = Field(gt=0, le=10)
    viewport_width: int = Field(ge=1, le=4096)
    viewport_height: int = Field(ge=1, le=4096)


class AuthoritativeFocusRegion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["PHASER_DIRECTOR"] = "PHASER_DIRECTOR"
    source_type: Literal["DIRECTED_MOMENT_PARTICIPANTS"] = (
        "DIRECTED_MOMENT_PARTICIPANTS"
    )
    confidence: Literal["AUTHORITATIVE"] = "AUTHORITATIVE"
    event_id: str = Field(min_length=1, max_length=160)
    participant_ids: list[str] = Field(min_length=1, max_length=20)
    world_bounds: CaptureRectangle
    screen_bounds: CaptureRectangle
    normalized_bounds: CaptureRectangle
    canvas_resolution: CaptureResolution
    camera_state: CaptureCameraState
    director_level: Literal["FOCUS", "HIGHLIGHT"]
    simulated_timestamp: float = Field(ge=0)
    first_sampled_at: datetime | None = None
    sampled_at: datetime
    sample_count: int = Field(ge=1, le=120)
    crop_eligible: bool
    eligibility_reason: str = Field(min_length=1, max_length=160)

    @model_validator(mode="after")
    def validate_geometry(self) -> Self:
        normalized = self.normalized_bounds
        if (
            normalized.x < 0
            or normalized.y < 0
            or normalized.x + normalized.width > 1.000_001
            or normalized.y + normalized.height > 1.000_001
        ):
            raise ValueError("normalized focus bounds must remain inside 0..1")
        screen = self.screen_bounds
        if (
            screen.x < 0
            or screen.y < 0
            or screen.x + screen.width > self.canvas_resolution.width + 0.01
            or screen.y + screen.height > self.canvas_resolution.height + 0.01
        ):
            raise ValueError("screen focus bounds must remain inside the canvas")
        if (
            self.camera_state.viewport_width != self.canvas_resolution.width
            or self.camera_state.viewport_height != self.canvas_resolution.height
        ):
            raise ValueError("camera viewport must match the captured canvas")
        if self.first_sampled_at is not None and (
            self.first_sampled_at.timestamp() > self.sampled_at.timestamp()
        ):
            raise ValueError("focus sampling start must not follow its end")
        return self


class CaptureFocusTimestamps(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simulated_timestamp: float = Field(ge=0)
    sampled_at: datetime
    capture_started_at: datetime
    event_at: datetime | None = None
    focus_valid_from: datetime | None = None
    focus_valid_until: datetime | None = None
    event_offset_seconds: float | None = Field(default=None, ge=0, le=180)
    focus_start_seconds: float | None = Field(default=None, ge=0, le=180)
    focus_end_seconds: float | None = Field(default=None, ge=0, le=180)

    @model_validator(mode="after")
    def validate_temporal_window(self) -> Self:
        values = (
            self.event_at,
            self.focus_valid_from,
            self.focus_valid_until,
            self.event_offset_seconds,
            self.focus_start_seconds,
            self.focus_end_seconds,
        )
        if all(value is None for value in values):
            return self
        if any(value is None for value in values):
            raise ValueError("temporal focus metadata must be complete")
        assert self.event_at is not None
        assert self.focus_valid_from is not None
        assert self.focus_valid_until is not None
        assert self.event_offset_seconds is not None
        assert self.focus_start_seconds is not None
        assert self.focus_end_seconds is not None
        if not (
            self.capture_started_at.timestamp() <= self.event_at.timestamp()
            <= self.focus_valid_from.timestamp() <= self.focus_valid_until.timestamp()
        ):
            raise ValueError("temporal focus timestamps are not ordered")
        if not (
            self.event_offset_seconds <= self.focus_start_seconds
            <= self.focus_end_seconds
        ):
            raise ValueError("temporal focus offsets are not ordered")
        return self

    @property
    def has_temporal_window(self) -> bool:
        return self.focus_start_seconds is not None


class RawCaptureMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0", "1.1"] = "1.0"
    session_id: str = Field(min_length=1, max_length=160)
    primary_trigger: CaptureTriggerMetadata
    secondary_triggers: list[CaptureTriggerMetadata] = Field(default_factory=list, max_length=16)
    real_capture_started_at: datetime
    requested_pre_roll_seconds: float = Field(ge=0, le=60)
    requested_post_roll_seconds: float = Field(ge=0, le=120)
    actual_pre_roll_seconds: float = Field(ge=0, le=120)
    actual_duration_seconds: float = Field(gt=0, le=180)
    width: int = Field(ge=1, le=4096)
    height: int = Field(ge=1, le=4096)
    fps: float = Field(gt=0, le=120)
    mime_type: str = Field(min_length=1, max_length=100)
    codec: str = Field(min_length=1, max_length=32)
    directed_moment_level: Literal["FOCUS", "HIGHLIGHT", "MANUAL_TEST"]
    buffer_chunks: int = Field(ge=0, le=10_000)
    buffer_bytes: int = Field(ge=0)
    focus_region: AuthoritativeFocusRegion | None = None
    focus_source: Literal["PHASER_DIRECTOR"] | None = None
    focus_participants: list[str] = Field(default_factory=list, max_length=20)
    canvas_resolution: CaptureResolution | None = None
    camera_state: CaptureCameraState | None = None
    director_level: Literal["FOCUS", "HIGHLIGHT", "MANUAL_TEST"] | None = None
    focus_timestamps: CaptureFocusTimestamps | None = None

    @model_validator(mode="after")
    def validate_focus_metadata(self) -> Self:
        if self.canvas_resolution is not None and (
            self.canvas_resolution.width != self.width
            or self.canvas_resolution.height != self.height
        ):
            raise ValueError("canvas_resolution must match width and height")
        region = self.focus_region
        if region is None:
            if self.focus_source is not None or self.focus_participants:
                raise ValueError("focus summary requires focus_region")
            return self
        if self.schema_version != "1.1":
            raise ValueError("focus_region requires capture schema 1.1")
        if self.focus_source != region.source:
            raise ValueError("focus_source must match focus_region")
        if self.focus_participants != region.participant_ids:
            raise ValueError("focus_participants must match focus_region")
        if not set(self.primary_trigger.participant_ids).issubset(region.participant_ids):
            raise ValueError("focus_region must include every primary participant")
        if region.event_id != self.primary_trigger.event_id:
            raise ValueError("focus_region must match the primary event")
        if region.canvas_resolution != self.canvas_resolution:
            raise ValueError("focus canvas resolution is inconsistent")
        if region.camera_state != self.camera_state:
            raise ValueError("focus camera state is inconsistent")
        if region.director_level != self.director_level:
            raise ValueError("focus director level is inconsistent")
        if (
            region.director_level != self.directed_moment_level
            or region.director_level != self.primary_trigger.directed_moment_level
        ):
            raise ValueError("focus director level must match the primary trigger")
        if self.focus_timestamps is None or (
            self.focus_timestamps.simulated_timestamp != region.simulated_timestamp
            or self.focus_timestamps.sampled_at != region.sampled_at
            or self.focus_timestamps.capture_started_at != self.real_capture_started_at
            or region.simulated_timestamp != self.primary_trigger.simulated_timestamp
        ):
            raise ValueError("focus timestamps are inconsistent")
        timestamps = self.focus_timestamps
        if timestamps.has_temporal_window:
            assert timestamps.event_at is not None
            assert timestamps.focus_valid_from is not None
            assert timestamps.focus_valid_until is not None
            assert timestamps.event_offset_seconds is not None
            assert timestamps.focus_start_seconds is not None
            assert timestamps.focus_end_seconds is not None
            if region.first_sampled_at is None:
                raise ValueError("temporal focus requires the first geometry sample")
            if (
                region.first_sampled_at != timestamps.focus_valid_from
                or region.sampled_at != timestamps.focus_valid_until
            ):
                raise ValueError("temporal focus validity must match geometry sampling")
            expected_offsets = (
                timestamps.event_at.timestamp() - timestamps.capture_started_at.timestamp(),
                timestamps.focus_valid_from.timestamp()
                - timestamps.capture_started_at.timestamp(),
                timestamps.focus_valid_until.timestamp()
                - timestamps.capture_started_at.timestamp(),
            )
            supplied_offsets = (
                timestamps.event_offset_seconds,
                timestamps.focus_start_seconds,
                timestamps.focus_end_seconds,
            )
            if any(
                abs(expected - supplied) > 0.05
                for expected, supplied in zip(
                    expected_offsets, supplied_offsets, strict=True
                )
            ):
                raise ValueError("temporal focus offsets do not match timestamps")
            if abs(timestamps.event_offset_seconds - self.actual_pre_roll_seconds) > 0.05:
                raise ValueError("focus event offset must match the capture pre-roll")
            if timestamps.focus_end_seconds > self.actual_duration_seconds + 0.25:
                raise ValueError("temporal focus exceeds the raw capture")
        return self


class StoredCaptureReference(BaseModel):
    capture_id: str
    video_filename: str
    metadata_filename: str
    size_bytes: int
    mime_type: str
    saved_at: datetime


class CaptureValidationError(ValueError):
    pass


class CaptureTooLargeError(ValueError):
    pass


def normalize_capture_mime_type(value: str) -> str:
    return value.lower().replace(" ", "")


def decode_capture_metadata(encoded: str, *, maximum_bytes: int) -> RawCaptureMetadata:
    if len(encoded.encode("ascii", errors="ignore")) > maximum_bytes * 2:
        raise CaptureValidationError("capture metadata header is too large")
    try:
        payload = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise CaptureValidationError("capture metadata header is not valid base64") from exc
    if len(payload) > maximum_bytes:
        raise CaptureValidationError("capture metadata is too large")
    try:
        value = json.loads(payload.decode("utf-8"))
        return RawCaptureMetadata.model_validate(value)
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
        raise CaptureValidationError("capture metadata is invalid") from exc


class RawCaptureStorage:
    """Writes validated raw browser captures to one server-owned directory."""

    def __init__(self, directory: Path, *, maximum_bytes: int) -> None:
        self.directory = directory.resolve()
        self.maximum_bytes = maximum_bytes

    async def store(
        self,
        chunks: AsyncIterable[bytes],
        *,
        content_type: str,
        metadata: RawCaptureMetadata,
    ) -> StoredCaptureReference:
        from ai_aquarium.capture_recovery import capture_lease

        with capture_lease(self.directory):
            return await self._store(chunks, content_type=content_type, metadata=metadata)

    async def _store(
        self,
        chunks: AsyncIterable[bytes],
        *,
        content_type: str,
        metadata: RawCaptureMetadata,
    ) -> StoredCaptureReference:
        normalized_mime = normalize_capture_mime_type(content_type)
        if normalized_mime not in ALLOWED_CAPTURE_MIME_TYPES:
            raise CaptureValidationError("capture MIME type is not allowed")
        if normalize_capture_mime_type(metadata.mime_type) != normalized_mime:
            raise CaptureValidationError("capture MIME type does not match metadata")

        self.directory.mkdir(parents=True, exist_ok=True)
        capture_id = uuid4().hex
        timestamp = datetime.now(UTC)
        stem = f"clip-{timestamp:%Y%m%dT%H%M%S}-{capture_id[:12]}"
        extension = ALLOWED_CAPTURE_MIME_TYPES[normalized_mime]
        video_path = self.directory / f"{stem}{extension}"
        metadata_path = self.directory / f"{stem}.json"
        from ai_aquarium.capture_recovery import is_link, quarantine_items, validate_pair

        pending_root = self.directory / ".pending"
        if is_link(pending_root):
            raise CaptureValidationError("pending storage must not be a link")
        pending = pending_root / capture_id
        pending.mkdir(parents=True)
        temporary_video = pending / video_path.name
        temporary_metadata = pending / metadata_path.name
        total_bytes = 0

        try:
            with temporary_video.open("xb") as output:
                async for chunk in chunks:
                    total_bytes += len(chunk)
                    if total_bytes > self.maximum_bytes:
                        raise CaptureTooLargeError("capture exceeds the configured size limit")
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
            if total_bytes == 0:
                raise CaptureValidationError("capture video is empty")

            stored = StoredCaptureReference(
                capture_id=capture_id,
                video_filename=video_path.name,
                metadata_filename=metadata_path.name,
                size_bytes=total_bytes,
                mime_type=normalized_mime,
                saved_at=timestamp,
            )
            payload = {
                **metadata.model_dump(mode="json"),
                "storage": stored.model_dump(mode="json"),
            }
            with temporary_metadata.open("x", encoding="utf-8") as output:
                json.dump(payload, output, ensure_ascii=False, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            validate_pair(temporary_metadata)
            os.replace(temporary_video, video_path)
            os.replace(temporary_metadata, metadata_path)
            # Two file renames are NOT atomic together. This final barrier publishes the pair.
            # Every reader excludes captures whose pending transaction still exists.
            pending.rmdir()
            return stored
        except BaseException as exc:
            try:
                quarantine_items(
                    self.directory, [pending, video_path, metadata_path],
                    f"INTERRUPTED_UPLOAD: {type(exc).__name__}: {str(exc)[:500]}",
                )
            except OSError:
                # A full/unavailable disk may also prevent quarantine. Leave pending evidence.
                import logging

                logging.getLogger(__name__).exception("Upload quarantine failed; recovery required")
            raise
        finally:
            with suppress(OSError):
                pending_root.rmdir()
