import json
from pathlib import Path

import pytest

from ai_aquarium.short_factory import (
    CropPlan,
    CropStrategy,
    EditorialFocusRegion,
    FFmpegToolchain,
    FFmpegUnavailableError,
    ShortFactory,
    ShortFactoryParameters,
    ShortJobStatus,
    ShortTimeline,
    StoredRawCaptureMetadata,
    VideoProbe,
    _crop_plan,
    _timeline_plan,
    _trim_plan,
    build_ass_overlay,
    generate_short_text,
)


class StubProcessor:
    ffmpeg_version = "ffmpeg stub 1.0"
    ffprobe_version = "ffprobe stub 1.0"

    def __init__(self) -> None:
        self.render_count = 0

    def probe(self, path: Path) -> VideoProbe:
        if path.suffix == ".mp4":
            return VideoProbe(
                duration_seconds=26.0,
                width=1080,
                height=1920,
                fps=30,
                codec="h264",
                pixel_format="yuv420p",
                format_name="mov,mp4,m4a,3gp,3g2,mj2",
                size_bytes=3,
            )
        return VideoProbe(
            duration_seconds=26.0,
            width=817,
            height=620,
            fps=None,
            codec="vp9",
            pixel_format="yuv420p",
            format_name="matroska,webm",
            size_bytes=4,
        )

    def render(
        self,
        *,
        source: Path,
        destination: Path,
        overlay_ass: Path,
        trim_start_seconds: float,
        output_duration_seconds: float,
        crop_plan: CropPlan,
        timeline: ShortTimeline,
        parameters: ShortFactoryParameters,
    ) -> list[str]:
        assert source.is_file()
        assert overlay_ass.is_file()
        assert trim_start_seconds == 0
        assert output_duration_seconds == 26
        assert parameters.output_width == 1080
        assert crop_plan.strategy in {CropStrategy.FULL_SCENE, CropStrategy.FOCUS_CROP}
        assert timeline is not None
        destination.write_bytes(b"mp4")
        self.render_count += 1
        return ["stub render"]


class FailOnceProcessor(StubProcessor):
    def render(
        self,
        *,
        source: Path,
        destination: Path,
        overlay_ass: Path,
        trim_start_seconds: float,
        output_duration_seconds: float,
        crop_plan: CropPlan,
        timeline: ShortTimeline,
        parameters: ShortFactoryParameters,
    ) -> list[str]:
        if self.render_count == 0:
            self.render_count += 1
            raise RuntimeError("falha transitória de teste")
        return super().render(
            source=source,
            destination=destination,
            overlay_ass=overlay_ass,
            trim_start_seconds=trim_start_seconds,
            output_duration_seconds=output_duration_seconds,
            crop_plan=crop_plan,
            timeline=timeline,
            parameters=parameters,
        )


def raw_payload(
    stem: str,
    *,
    event_type: str = "ROMANTIC_RELATIONSHIP_STARTED",
    category: str = "romance",
    level: str = "HIGHLIGHT",
    manual: bool = False,
    participants: list[str] | None = None,
) -> dict[str, object]:
    capture_id = stem.removeprefix("clip-")
    return {
        "schema_version": "1.0",
        "session_id": f"session-{capture_id}",
        "primary_trigger": {
            "event_id": f"event-{capture_id}",
            "event_type": event_type,
            "event_sequence": None if manual else 42,
            "score": None if manual else 88,
            "score_components": None
            if manual
            else {"base": 80, "rarity": 8, "repetition": 0, "magnitude": 0, "continuity": 0},
            "category": category,
            "participant_ids": participants or [],
            "story_thread_id": None if manual else f"{category}:thread",
            "simulated_timestamp": 4_321,
            "directed_moment_level": level,
            "manual_test": manual,
        },
        "secondary_triggers": [],
        "real_capture_started_at": "2026-09-01T12:00:00Z",
        "requested_pre_roll_seconds": 15,
        "requested_post_roll_seconds": 20,
        "actual_pre_roll_seconds": 6,
        "actual_duration_seconds": 26,
        "width": 817,
        "height": 620,
        "fps": 30,
        "mime_type": "video/webm;codecs=vp9",
        "codec": "vp9",
        "directed_moment_level": level,
        "buffer_chunks": 26,
        "buffer_bytes": 4,
        "storage": {
            "capture_id": capture_id,
            "video_filename": f"{stem}.webm",
            "metadata_filename": f"{stem}.json",
            "size_bytes": 4,
            "mime_type": "video/webm;codecs=vp9",
            "saved_at": "2026-09-01T12:00:26Z",
        },
    }


def add_authoritative_focus(
    payload: dict[str, object],
    *,
    eligible: bool = True,
    reason: str = "authoritative_focus_envelope",
    x: float = 320,
    width: float = 180,
) -> dict[str, object]:
    trigger = payload["primary_trigger"]
    assert isinstance(trigger, dict)
    participants = list(trigger["participant_ids"])
    level = str(trigger["directed_moment_level"])
    payload["schema_version"] = "1.1"
    payload["focus_region"] = {
        "source": "PHASER_DIRECTOR",
        "source_type": "DIRECTED_MOMENT_PARTICIPANTS",
        "confidence": "AUTHORITATIVE",
        "event_id": trigger["event_id"],
        "participant_ids": participants,
        "world_bounds": {"x": x + 100, "y": 230, "width": width, "height": 220},
        "screen_bounds": {"x": x, "y": 180, "width": width, "height": 220},
        "normalized_bounds": {
            "x": x / 817,
            "y": 180 / 620,
            "width": width / 817,
            "height": 220 / 620,
        },
        "canvas_resolution": {"width": 817, "height": 620},
        "camera_state": {
            "scroll_x": 100,
            "scroll_y": 50,
            "zoom": 1,
            "viewport_width": 817,
            "viewport_height": 620,
        },
        "director_level": level,
        "simulated_timestamp": trigger["simulated_timestamp"],
        "sampled_at": "2026-09-01T12:00:01Z",
        "sample_count": 12,
        "crop_eligible": eligible,
        "eligibility_reason": reason,
    }
    payload["focus_source"] = "PHASER_DIRECTOR"
    payload["focus_participants"] = participants
    payload["canvas_resolution"] = {"width": 817, "height": 620}
    payload["camera_state"] = {
        "scroll_x": 100,
        "scroll_y": 50,
        "zoom": 1,
        "viewport_width": 817,
        "viewport_height": 620,
    }
    payload["director_level"] = level
    payload["focus_timestamps"] = {
        "simulated_timestamp": trigger["simulated_timestamp"],
        "sampled_at": "2026-09-01T12:00:01Z",
        "capture_started_at": payload["real_capture_started_at"],
    }
    return payload


def write_raw(raw_directory: Path, stem: str, **overrides: object) -> Path:
    raw_directory.mkdir(parents=True, exist_ok=True)
    clip = raw_directory / f"{stem}.webm"
    clip.write_bytes(b"webm")
    payload = raw_payload(stem, **overrides)  # type: ignore[arg-type]
    clip.with_suffix(".json").write_text(json.dumps(payload), encoding="utf-8")
    return clip


@pytest.mark.parametrize(
    ("event_type", "category", "reinforcement"),
    [
        ("ROMANTIC_RELATIONSHIP_STARTED", "romance", "AGORA ESTÃO NAMORANDO"),
        ("FRIENDSHIP_FORMED", "social", "AGORA SÃO AMIGOS"),
        ("HOME_CHANGED", "housing", "MUDANÇA CONCLUÍDA"),
        ("RECURRING_EXPENSE_MISSED", "economy", "DESPESA NÃO PAGA"),
        ("GOAL_COMPLETED", "personal_goal", "OBJETIVO CONCLUÍDO"),
        ("HUNGER_HIGH", "survival", "FOME EM NÍVEL CRÍTICO"),
    ],
)
def test_templates_cover_requested_categories(
    event_type: str, category: str, reinforcement: str
) -> None:
    payload = raw_payload(
        "clip-template",
        event_type=event_type,
        category=category,
        level="FOCUS",
        participants=["agent-03", "agent-04"],
    )
    metadata = StoredRawCaptureMetadata.model_validate(payload)
    text = generate_short_text(metadata, {"agent-03": "Caio", "agent-04": "Diana"})
    assert text.hook
    assert len(text.hook) <= 82
    assert text.short_title
    assert len(text.short_title) <= 76
    assert text.description_stub
    assert len(text.description_stub) <= 220
    assert text.event_reinforcement == reinforcement
    assert text.locale == "pt-BR"
    assert text.participants == "Caio + Diana"
    assert text.simulated_time == "Dia 4 · 00:01"
    assert "dias" not in text.context


def test_ass_overlay_has_vertical_safe_area_layers_and_bounded_hook() -> None:
    metadata = StoredRawCaptureMetadata.model_validate(
        raw_payload(
            "clip-overlay",
            participants=["agent-03", "agent-04"],
        )
    )
    generated = generate_short_text(metadata, {"agent-03": "Caio", "agent-04": "Diana"})
    timeline = _timeline_plan(26, 6, 0)
    overlay = build_ass_overlay(generated, timeline)
    assert "PlayResX: 1080" in overlay
    assert "PlayResY: 1920" in overlay
    assert "MarginV, Encoding" in overlay
    assert "AI AQUARIUM" in overlay
    assert "CAIO + DIANA" in overlay
    assert "Style: Hook" in overlay and ",7,72,220,128,1" in overlay
    assert "Style: Event" in overlay and ",2,72,220,420,1" in overlay
    assert "Dialogue: 0,0:00:00.00,0:00:03.20,Hook" in overlay
    assert "Dialogue: 0,0:00:06.00,0:00:08.80,Event" in overlay
    assert "Dialogue: 0,0:00:23.40,0:00:26.00,ClosingBrand" in overlay
    assert "Dialogue: 0,0:00:00.00,0:00:26.00,Hook" not in overlay


def test_trim_preserves_full_current_clip_and_context_around_long_clip() -> None:
    parameters = ShortFactoryParameters()
    assert _trim_plan(26, 6, parameters) == (0, 26)
    start, duration = _trim_plan(50, 20, parameters)
    assert start == 8
    assert duration == 35
    assert start < 20 < start + duration


def test_timeline_never_announces_event_before_trigger_and_has_an_intentional_end() -> None:
    timeline = _timeline_plan(32.7, 12.7, 0)
    assert timeline.hook_end_seconds <= 3.2
    assert timeline.participants_start_seconds < 2
    assert timeline.event_start_seconds == 12.7
    assert timeline.event_end_seconds > timeline.event_start_seconds
    assert timeline.closing_start_seconds == 30.1
    assert timeline.closing_end_seconds == 32.7


def test_template_variant_is_deterministic_and_unknown_ids_are_not_exposed() -> None:
    payload = raw_payload(
        "clip-deterministic",
        event_type="FRIENDSHIP_FORMED",
        category="social",
        level="FOCUS",
        participants=["agent-future-a", "agent-future-b"],
    )
    metadata = StoredRawCaptureMetadata.model_validate(payload)

    first = generate_short_text(metadata, {})
    second = generate_short_text(metadata, {})

    assert first == second
    assert first.participants == "Morador 1 + Morador 2"
    assert "agent-" not in first.model_dump_json()


def test_template_variants_change_copy_without_changing_event_facts() -> None:
    rendered = [
        generate_short_text(
            StoredRawCaptureMetadata.model_validate(
                raw_payload(
                    f"clip-variant-{index}",
                    event_type="FRIENDSHIP_FORMED",
                    category="social",
                    level="FOCUS",
                    participants=["agent-03", "agent-04"],
                )
            ),
            {"agent-03": "Caio", "agent-04": "Diana"},
        )
        for index in range(24)
    ]

    assert len({text.hook for text in rendered}) >= 2
    assert {text.event_reinforcement for text in rendered} == {"AGORA SÃO AMIGOS"}
    assert {text.short_title for text in rendered} == {"Nova amizade: Caio e Diana"}


def test_full_scene_is_fallback_without_authoritative_focus_region() -> None:
    metadata = StoredRawCaptureMetadata.model_validate(
        raw_payload("clip-full", participants=["agent-03", "agent-04"])
    )
    probe = StubProcessor().probe(Path("raw.webm"))

    plan = _crop_plan(metadata, probe, ShortFactoryParameters())

    assert plan.strategy is CropStrategy.FULL_SCENE
    assert "sem região de foco" in plan.reason


def test_focus_crop_uses_authoritative_capture_geometry_deterministically() -> None:
    payload = add_authoritative_focus(
        raw_payload("clip-authoritative", participants=["agent-03", "agent-04"])
    )
    metadata = StoredRawCaptureMetadata.model_validate(payload)
    probe = StubProcessor().probe(Path("raw.webm"))

    first = _crop_plan(metadata, probe, ShortFactoryParameters())
    second = _crop_plan(metadata, probe, ShortFactoryParameters())

    assert first == second
    assert first.strategy is CropStrategy.FOCUS_CROP
    assert first.crop_width == 348
    assert first.crop_height == 620
    assert "Director" in first.reason

    typical_pair_payload = add_authoritative_focus(
        raw_payload("clip-authoritative-pair", participants=["agent-03", "agent-04"]),
        x=260,
        width=318,
    )
    typical_pair = _crop_plan(
        StoredRawCaptureMetadata.model_validate(typical_pair_payload),
        probe,
        ShortFactoryParameters(),
    )
    assert typical_pair.strategy is CropStrategy.FOCUS_CROP


def test_unsafe_authoritative_focus_falls_back_without_guessing() -> None:
    payload = add_authoritative_focus(
        raw_payload("clip-unsafe", participants=["agent-03", "agent-04"]),
        eligible=False,
        reason="participants_too_spread_horizontally",
    )
    metadata = StoredRawCaptureMetadata.model_validate(payload)

    plan = _crop_plan(metadata, StubProcessor().probe(Path("raw.webm")), ShortFactoryParameters())

    assert plan.strategy is CropStrategy.FULL_SCENE
    assert "participants_too_spread_horizontally" in plan.reason


def test_focus_crop_requires_safe_authoritative_region_covering_participants() -> None:
    payload = raw_payload("clip-crop", participants=["agent-03", "agent-04"])
    payload["editorial_focus_region"] = EditorialFocusRegion(
        x=320,
        y=180,
        width=180,
        height=220,
        frame_width=817,
        frame_height=620,
        participant_ids=["agent-03", "agent-04"],
    ).model_dump()
    metadata = StoredRawCaptureMetadata.model_validate(payload)
    probe = StubProcessor().probe(Path("raw.webm"))

    plan = _crop_plan(metadata, probe, ShortFactoryParameters())

    assert plan.strategy is CropStrategy.FOCUS_CROP
    assert plan.crop_width == 348
    assert plan.crop_height == 620
    assert plan.crop_x is not None and 0 <= plan.crop_x <= 817 - 348
    assert plan.maximum_zoom == 1.045

    too_wide = metadata.model_copy(
        update={
            "editorial_focus_region": EditorialFocusRegion(
                x=100,
                y=100,
                width=500,
                height=220,
                frame_width=817,
                frame_height=620,
                participant_ids=["agent-03", "agent-04"],
            )
        }
    )
    fallback = _crop_plan(too_wide, probe, ShortFactoryParameters())
    assert fallback.strategy is CropStrategy.FULL_SCENE
    assert "não cabem" in fallback.reason


def test_explicit_manual_clip_completes_and_is_deduplicated(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    output = tmp_path / "shorts"
    clip = write_raw(
        raw,
        "clip-manual",
        event_type="MANUAL_TEST",
        category="manual_test",
        level="MANUAL_TEST",
        manual=True,
    )
    processor = StubProcessor()
    factory = ShortFactory(
        raw_directory=raw,
        output_directory=output,
        processor=processor,
    )

    first = factory.process_clip(clip)
    second = factory.process_clip(clip)

    assert first.status is ShortJobStatus.COMPLETED
    assert second.job_id == first.job_id
    assert processor.render_count == 1
    assert first.input_width == 817
    assert first.input_height == 620
    assert first.input_codec == "vp9"
    assert first.input_has_audio is False
    assert first.crop_strategy is CropStrategy.FULL_SCENE
    assert first.timeline and first.timeline.event_start_seconds == 6
    assert first.generated_text and first.generated_text.short_title
    assert "Input validado" in first.processing_log[0]
    assert (output / first.output_path).read_bytes() == b"mp4"  # type: ignore[arg-type]
    assert (output / first.metadata_path).is_file()
    assert len(factory.manifest.load().jobs) == 1


def test_batch_skips_manual_by_default_and_processes_focus(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    output = tmp_path / "shorts"
    write_raw(
        raw,
        "clip-manual",
        event_type="MANUAL_TEST",
        category="manual_test",
        level="MANUAL_TEST",
        manual=True,
    )
    write_raw(
        raw,
        "clip-focus",
        event_type="GOAL_COMPLETED",
        category="personal_goal",
        level="FOCUS",
        participants=["agent-01"],
    )
    processor = StubProcessor()
    factory = ShortFactory(
        raw_directory=raw,
        output_directory=output,
        processor=processor,
        agent_names={"agent-01": "Ana"},
    )

    jobs = factory.process_all()

    assert len(jobs) == 1
    assert jobs[0].participant_names == ["Ana"]
    assert jobs[0].trigger and jobs[0].trigger.directed_moment_level == "FOCUS"
    assert processor.render_count == 1


def test_bad_job_fails_in_isolation_without_deleting_raw(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    output = tmp_path / "shorts"
    invalid = raw / "clip-a-invalid.json"
    raw.mkdir(parents=True)
    invalid.write_text("not json", encoding="utf-8")
    # 5D skips orphan files entirely; a complete but invalid pair still fails in isolation.
    invalid.with_suffix(".webm").write_bytes(b"webm")
    valid_clip = write_raw(
        raw,
        "clip-b-valid",
        event_type="FRIENDSHIP_FORMED",
        category="social",
        level="FOCUS",
        participants=["agent-05", "agent-06"],
    )
    factory = ShortFactory(
        raw_directory=raw,
        output_directory=output,
        processor=StubProcessor(),
    )

    jobs = factory.process_all()

    assert [job.status for job in jobs] == [ShortJobStatus.FAILED, ShortJobStatus.COMPLETED]
    assert "metadata inválida" in (jobs[0].error or "")
    assert invalid.is_file()
    assert valid_clip.is_file()
    assert len(factory.manifest.load().jobs) == 2


def test_failed_job_can_be_retried_without_duplicate_manifest_entry(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    output = tmp_path / "shorts"
    clip = write_raw(
        raw,
        "clip-retry",
        event_type="GOAL_COMPLETED",
        category="personal_goal",
        level="FOCUS",
        participants=["agent-01"],
    )
    processor = FailOnceProcessor()
    factory = ShortFactory(
        raw_directory=raw,
        output_directory=output,
        processor=processor,
    )

    failed = factory.process_clip(clip)
    completed = factory.process_clip(clip)

    assert failed.status is ShortJobStatus.FAILED
    assert failed.error == "falha transitória de teste"
    assert completed.status is ShortJobStatus.COMPLETED
    assert completed.job_id == failed.job_id
    assert len(factory.manifest.load().jobs) == 1
    assert clip.is_file()


def test_manifest_is_bounded_to_configured_limit(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    output = tmp_path / "shorts"
    for index in range(3):
        write_raw(
            raw,
            f"clip-focus-{index}",
            event_type="FRIENDSHIP_FORMED",
            category="social",
            level="FOCUS",
            participants=["agent-05", "agent-06"],
        )
    factory = ShortFactory(
        raw_directory=raw,
        output_directory=output,
        processor=StubProcessor(),
        parameters=ShortFactoryParameters(manifest_limit=2),
    )

    jobs = factory.process_all()

    assert len(jobs) == 3
    assert len(factory.manifest.load().jobs) == 2


def test_missing_ffmpeg_has_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(FFmpegUnavailableError, match="ffmpeg não encontrado"):
        FFmpegToolchain(
            ffmpeg=tmp_path / "missing-ffmpeg",
            ffprobe=tmp_path / "missing-ffprobe",
        )
