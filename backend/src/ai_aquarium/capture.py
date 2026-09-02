from __future__ import annotations

import base64
import binascii
import json
import os
from collections.abc import AsyncIterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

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


class RawCaptureMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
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
        temporary_video = self.directory / f".{capture_id}.video.tmp"
        temporary_metadata = self.directory / f".{capture_id}.metadata.tmp"
        total_bytes = 0

        try:
            with temporary_video.open("xb") as output:
                async for chunk in chunks:
                    total_bytes += len(chunk)
                    if total_bytes > self.maximum_bytes:
                        raise CaptureTooLargeError("capture exceeds the configured size limit")
                    output.write(chunk)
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
            os.replace(temporary_video, video_path)
            os.replace(temporary_metadata, metadata_path)
            return stored
        except Exception:
            temporary_video.unlink(missing_ok=True)
            temporary_metadata.unlink(missing_ok=True)
            video_path.unlink(missing_ok=True)
            metadata_path.unlink(missing_ok=True)
            raise
