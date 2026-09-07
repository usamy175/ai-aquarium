import base64
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_aquarium.api import app
from ai_aquarium.capture import (
    CaptureTooLargeError,
    CaptureValidationError,
    RawCaptureMetadata,
    RawCaptureStorage,
    decode_capture_metadata,
)


def capture_metadata(*, mime_type: str = "video/webm;codecs=vp8") -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "session_id": "capture-session-1",
        "primary_trigger": {
            "event_id": "event-42",
            "event_type": "GOAL_COMPLETED",
            "event_sequence": 42,
            "score": 78.5,
            "score_components": {
                "base": 62,
                "rarity": 8,
                "repetition": 0,
                "magnitude": 3.5,
                "continuity": 5,
            },
            "category": "PERSONAL_GOAL",
            "participant_ids": ["agent-01"],
            "story_thread_id": "goal:agent-01",
            "simulated_timestamp": 4_320,
            "directed_moment_level": "FOCUS",
            "manual_test": False,
        },
        "secondary_triggers": [],
        "real_capture_started_at": "2026-09-01T12:00:00Z",
        "requested_pre_roll_seconds": 15,
        "requested_post_roll_seconds": 20,
        "actual_pre_roll_seconds": 12.5,
        "actual_duration_seconds": 32.7,
        "width": 1240,
        "height": 720,
        "fps": 30,
        "mime_type": mime_type,
        "codec": "vp8",
        "directed_moment_level": "FOCUS",
        "buffer_chunks": 33,
        "buffer_bytes": 1_024,
    }


def encoded_metadata(payload: dict[str, object]) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    return base64.b64encode(raw).decode()


def capture_metadata_with_focus(*, temporal: bool = False) -> dict[str, object]:
    payload = capture_metadata()
    payload["schema_version"] = "1.1"
    payload["focus_region"] = {
        "source": "PHASER_DIRECTOR",
        "source_type": "DIRECTED_MOMENT_PARTICIPANTS",
        "confidence": "AUTHORITATIVE",
        "event_id": "event-42",
        "participant_ids": ["agent-01"],
        "world_bounds": {"x": 420, "y": 210, "width": 180, "height": 240},
        "screen_bounds": {"x": 300, "y": 150, "width": 180, "height": 240},
        "normalized_bounds": {
            "x": 300 / 1240,
            "y": 150 / 720,
            "width": 180 / 1240,
            "height": 240 / 720,
        },
        "canvas_resolution": {"width": 1240, "height": 720},
        "camera_state": {
            "scroll_x": 120,
            "scroll_y": 60,
            "zoom": 1,
            "viewport_width": 1240,
            "viewport_height": 720,
        },
        "director_level": "FOCUS",
        "simulated_timestamp": 4_320,
        "sampled_at": "2026-09-01T12:00:01Z",
        "sample_count": 12,
        "crop_eligible": True,
        "eligibility_reason": "authoritative_focus_envelope",
    }
    payload["focus_source"] = "PHASER_DIRECTOR"
    payload["focus_participants"] = ["agent-01"]
    payload["canvas_resolution"] = {"width": 1240, "height": 720}
    payload["camera_state"] = {
        "scroll_x": 120,
        "scroll_y": 60,
        "zoom": 1,
        "viewport_width": 1240,
        "viewport_height": 720,
    }
    payload["director_level"] = "FOCUS"
    payload["focus_timestamps"] = {
        "simulated_timestamp": 4_320,
        "sampled_at": "2026-09-01T12:00:01Z",
        "capture_started_at": "2026-09-01T12:00:00Z",
    }
    if temporal:
        focus_region = payload["focus_region"]
        focus_timestamps = payload["focus_timestamps"]
        assert isinstance(focus_region, dict)
        assert isinstance(focus_timestamps, dict)
        focus_region["first_sampled_at"] = "2026-09-01T12:00:13Z"
        focus_region["sampled_at"] = "2026-09-01T12:00:14.6Z"
        focus_timestamps.update(
            {
                "sampled_at": "2026-09-01T12:00:14.6Z",
                "event_at": "2026-09-01T12:00:12.5Z",
                "focus_valid_from": "2026-09-01T12:00:13Z",
                "focus_valid_until": "2026-09-01T12:00:14.6Z",
                "event_offset_seconds": 12.5,
                "focus_start_seconds": 13,
                "focus_end_seconds": 14.6,
            }
        )
    return payload


async def byte_stream(*parts: bytes) -> AsyncIterator[bytes]:
    for part in parts:
        yield part


def test_metadata_decoder_is_strict_and_bounded() -> None:
    decoded = decode_capture_metadata(encoded_metadata(capture_metadata()), maximum_bytes=16_384)
    assert decoded.primary_trigger.event_id == "event-42"

    with pytest.raises(CaptureValidationError):
        decode_capture_metadata("not base64", maximum_bytes=16_384)
    with pytest.raises(CaptureValidationError):
        decode_capture_metadata(
            encoded_metadata({**capture_metadata(), "filename": "../x"}),
            maximum_bytes=16_384,
        )
    with pytest.raises(CaptureValidationError):
        decode_capture_metadata(encoded_metadata(capture_metadata()), maximum_bytes=10)


def test_capture_schema_11_accepts_consistent_authoritative_focus() -> None:
    decoded = RawCaptureMetadata.model_validate(capture_metadata_with_focus())

    assert decoded.schema_version == "1.1"
    assert decoded.focus_region is not None
    assert decoded.focus_region.crop_eligible is True
    assert decoded.focus_region.canvas_resolution.width == decoded.width


def test_capture_schema_11_accepts_complete_temporal_focus_and_rejects_partial() -> None:
    payload = capture_metadata_with_focus(temporal=True)
    decoded = RawCaptureMetadata.model_validate(payload)

    assert decoded.focus_timestamps is not None
    assert decoded.focus_timestamps.has_temporal_window is True
    assert decoded.focus_timestamps.focus_start_seconds == 13

    timestamps = payload["focus_timestamps"]
    assert isinstance(timestamps, dict)
    timestamps.pop("focus_end_seconds")
    with pytest.raises(ValueError, match="temporal focus metadata must be complete"):
        RawCaptureMetadata.model_validate(payload)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("event_offset_seconds", 12.1),
        ("focus_start_seconds", 11.5),
        ("focus_end_seconds", 40),
    ],
)
def test_capture_schema_11_rejects_invalid_temporal_focus(
    field: str, value: object,
) -> None:
    payload = capture_metadata_with_focus(temporal=True)
    timestamps = payload["focus_timestamps"]
    assert isinstance(timestamps, dict)
    timestamps[field] = value

    with pytest.raises(ValueError):
        RawCaptureMetadata.model_validate(payload)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("focus_source", None),
        ("focus_participants", ["agent-02"]),
        ("director_level", "HIGHLIGHT"),
        ("canvas_resolution", {"width": 800, "height": 600}),
    ],
)
def test_capture_schema_11_rejects_inconsistent_focus_summary(
    field: str, value: object
) -> None:
    payload = capture_metadata_with_focus()
    payload[field] = value

    with pytest.raises(ValueError):
        RawCaptureMetadata.model_validate(payload)


def test_legacy_capture_schema_10_remains_compatible() -> None:
    decoded = RawCaptureMetadata.model_validate(capture_metadata())

    assert decoded.schema_version == "1.0"
    assert decoded.focus_region is None


@pytest.mark.asyncio
async def test_storage_generates_server_names_and_matching_json(tmp_path: Path) -> None:
    storage = RawCaptureStorage(tmp_path / "raw", maximum_bytes=1_024)
    metadata = RawCaptureMetadata.model_validate(capture_metadata())

    result = await storage.store(
        byte_stream(b"webm", b"-payload"),
        content_type="video/webm; codecs=vp8",
        metadata=metadata,
    )

    video_path = tmp_path / "raw" / result.video_filename
    metadata_path = tmp_path / "raw" / result.metadata_filename
    assert result.video_filename.startswith("clip-")
    assert result.video_filename.endswith(".webm")
    assert video_path.read_bytes() == b"webm-payload"
    stored_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert stored_metadata["primary_trigger"]["event_id"] == "event-42"
    assert stored_metadata["storage"]["video_filename"] == result.video_filename
    assert video_path.parent.resolve() == storage.directory


@pytest.mark.asyncio
async def test_storage_rejects_mime_size_empty_and_cleans_temporary_files(tmp_path: Path) -> None:
    metadata = RawCaptureMetadata.model_validate(capture_metadata())
    storage = RawCaptureStorage(tmp_path / "raw", maximum_bytes=5)

    with pytest.raises(CaptureValidationError):
        await storage.store(byte_stream(b"x"), content_type="video/mp4", metadata=metadata)
    with pytest.raises(CaptureTooLargeError):
        await storage.store(
            byte_stream(b"123", b"456"),
            content_type="video/webm;codecs=vp8",
            metadata=metadata,
        )
    with pytest.raises(CaptureValidationError):
        await storage.store(
            byte_stream(),
            content_type="video/webm;codecs=vp8",
            metadata=metadata,
        )
    assert not list((tmp_path / "raw").glob("*"))


def test_capture_endpoint_accepts_only_specific_valid_payload(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'api.db').as_posix()}"
    capture_directory = tmp_path / "captures"
    os.environ["AQUARIUM_DATABASE_URL"] = database_url
    os.environ["AQUARIUM_CAPTURE_DIRECTORY"] = str(capture_directory)
    os.environ["AQUARIUM_CAPTURE_MAX_UPLOAD_BYTES"] = "12"
    try:
        with TestClient(app) as client:
            headers = {
                "Content-Type": "video/webm;codecs=vp8",
                "X-Aquarium-Capture-Metadata": encoded_metadata(capture_metadata()),
            }
            stored = client.post("/api/captures/raw", headers=headers, content=b"valid-webm")
            too_large = client.post("/api/captures/raw", headers=headers, content=b"x" * 13)
            wrong_mime = client.post(
                "/api/captures/raw",
                headers={**headers, "Content-Type": "video/mp4"},
                content=b"video",
            )
            invalid_metadata = client.post(
                "/api/captures/raw",
                headers={**headers, "X-Aquarium-Capture-Metadata": "invalid"},
                content=b"video",
            )

        assert stored.status_code == 201
        response = stored.json()
        assert response["video_filename"].endswith(".webm")
        assert (capture_directory / response["video_filename"]).is_file()
        assert (capture_directory / response["metadata_filename"]).is_file()
        assert too_large.status_code == 413
        assert wrong_mime.status_code == 422
        assert invalid_metadata.status_code == 422
        assert len(list(capture_directory.glob("*.webm"))) == 1
        assert len(list(capture_directory.glob("*.json"))) == 1
    finally:
        os.environ.pop("AQUARIUM_DATABASE_URL", None)
        os.environ.pop("AQUARIUM_CAPTURE_DIRECTORY", None)
        os.environ.pop("AQUARIUM_CAPTURE_MAX_UPLOAD_BYTES", None)
