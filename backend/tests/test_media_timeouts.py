import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from test_short_factory import StubProcessor, raw_payload, write_raw

from ai_aquarium.short_factory import (
    FFmpegToolchain,
    MediaTimeoutError,
    ShortFactory,
    ShortFactoryParameters,
    ShortJobStatus,
    StoredRawCaptureMetadata,
    _crop_plan,
    _run_process,
    _timeline_plan,
)


def test_subprocess_normal_and_timeout_kills_and_reaps_real_child() -> None:
    completed = _run_process([sys.executable, "-c", "print('normal')"], timeout_seconds=5)
    assert completed.returncode == 0 and "normal" in completed.stdout
    actual_popen = subprocess.Popen
    children: list[subprocess.Popen[str]] = []

    def track(*args: object, **kwargs: object) -> subprocess.Popen[str]:
        child = actual_popen(*args, **kwargs)  # type: ignore[call-overload]
        children.append(child)
        return child

    with (
        patch("ai_aquarium.short_factory.subprocess.Popen", side_effect=track),
        pytest.raises(MediaTimeoutError, match="timeout"),
    ):
        _run_process(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            timeout_seconds=0.2,
        )
    assert len(children) == 1
    assert children[0].poll() is not None
    assert children[0].returncode is not None


def test_toolchain_timeouts_cover_versions_probe_packets_and_render(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[float] = []
    fail = [False]

    def process(command: list[str], *, timeout_seconds: float) -> subprocess.CompletedProcess[str]:
        calls.append(timeout_seconds)
        if fail[0]:
            raise MediaTimeoutError("ffprobe/ffmpeg timeout")
        if "-version" in command:
            output = "test version 1"
        elif "csv=p=0" in command:
            output = "25.9,0.1"
        else:
            output = ('{"streams":[{"codec_type":"video","codec_name":"vp9",'
                      '"width":817,"height":620}],"format":{"format_name":"webm","size":4}}')
        return subprocess.CompletedProcess(command, 0, output, "")

    monkeypatch.setattr("ai_aquarium.short_factory._run_process", process)
    chain = FFmpegToolchain(
        ffmpeg=Path(sys.executable), ffprobe=Path(sys.executable),
        probe_timeout_seconds=7, render_timeout_seconds=90,
    )
    clip = tmp_path / "clip.webm"
    probe = chain.probe(clip)
    assert probe.duration_seconds == 26
    assert calls == [7, 7, 7, 7]
    metadata = StoredRawCaptureMetadata.model_validate(raw_payload("clip-test"))
    parameters = ShortFactoryParameters()
    plan = _crop_plan(metadata, probe, parameters)
    timeline = _timeline_plan(26, 0, 0)
    kwargs = dict(source=clip, destination=tmp_path / "out.mp4",
                  overlay_ass=tmp_path / "overlay.ass", trim_start_seconds=0,
                  output_duration_seconds=26, crop_plan=plan, timeline=timeline,
                  parameters=parameters)
    chain.render(**kwargs)  # type: ignore[arg-type]
    assert calls[-1] == 90
    fail[0] = True
    with pytest.raises(MediaTimeoutError):
        chain.probe(clip)
    with pytest.raises(MediaTimeoutError):
        chain.render(**kwargs)  # type: ignore[arg-type]
    assert calls[-2:] == [7, 90]


@pytest.mark.parametrize("stage", ["probe", "render"])
def test_timeout_job_is_failed_batch_continues_and_retry_deduplicates(
    tmp_path: Path, stage: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, shorts = tmp_path / "raw", tmp_path / "shorts"
    clips = [write_raw(raw, f"clip-{name}") for name in ("a", "b", "c", "d")]
    processor = StubProcessor()
    original_probe, original_render = processor.probe, processor.render
    fail = [True]

    def probe(path: Path):  # type: ignore[no-untyped-def]
        if fail[0] and stage == "probe" and path == clips[1]:
            raise MediaTimeoutError("ffprobe timeout after 7s")
        return original_probe(path)

    def render(**kwargs: object) -> list[str]:
        if fail[0] and stage == "render" and kwargs["source"] == clips[1]:
            Path(str(kwargs["destination"])).write_bytes(b"partial output")
            raise MediaTimeoutError("ffmpeg timeout after 90s")
        return original_render(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(processor, "probe", probe)
    monkeypatch.setattr(processor, "render", render)
    factory = ShortFactory(raw_directory=raw, output_directory=shorts, processor=processor)
    jobs = factory.process_all()
    assert [job.status for job in jobs] == [
        ShortJobStatus.COMPLETED, ShortJobStatus.FAILED,
        ShortJobStatus.COMPLETED, ShortJobStatus.COMPLETED,
    ]
    assert "timeout" in (jobs[1].error or "")
    assert all(clip.read_bytes() == b"webm" for clip in clips)
    assert not list(shorts.glob("*.tmp.mp4"))
    fail[0] = False
    retried = factory.process_clip(clips[1])
    assert retried.status == ShortJobStatus.COMPLETED
    assert len(factory.manifest.load().jobs) == 4
    assert factory.process_clip(clips[1]).job_id == retried.job_id
