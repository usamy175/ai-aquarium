import asyncio
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_capture import byte_stream, capture_metadata, capture_metadata_with_focus
from test_short_factory import StubProcessor, write_raw

from ai_aquarium.capture import RawCaptureMetadata, RawCaptureStorage
from ai_aquarium.capture_recovery import (
    CaptureBusyError,
    capture_lease,
    published_pair,
    recover_captures,
)
from ai_aquarium.config import Settings
from ai_aquarium.short_factory import ShortFactory
from ai_aquarium.storage_status import StorageMonitor, StorageState


def test_disk_budget_warn_only_cache_growth_and_critical(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    raw, shorts = tmp_path / "raw", tmp_path / "shorts"
    raw.mkdir()
    shorts.mkdir()
    data = raw / "sample.webm"
    data.write_bytes(b"x" * 85)
    db = tmp_path / "world.db"
    db.write_bytes(b"db")
    settings = Settings(
        capture_directory=raw, shorts_directory=shorts,
        database_url=f"sqlite:///{db.as_posix()}",
        storage_raw_max_bytes=100, storage_shorts_max_bytes=200,
        storage_min_free_disk_bytes=100, storage_sqlite_warning_bytes=10,
    )
    free = [1000]
    monkeypatch.setattr("ai_aquarium.storage_status.shutil.disk_usage",
                        lambda path: SimpleNamespace(free=free[0], total=2000))
    monitor = StorageMonitor(settings)
    warning = monitor.status()
    assert warning.state == StorageState.WARNING and warning.raw_bytes == 85
    assert warning.policy == "WARN_ONLY" and len(caplog.records) == 1
    data.write_bytes(b"x" * 110)
    assert monitor.status() is warning
    monitor.measured_monotonic = float("-inf")
    critical = monitor.status()
    assert critical.state == StorageState.CRITICAL
    assert data.read_bytes() == b"x" * 110
    data.write_bytes(b"x")
    db.write_bytes(b"x" * 12)
    free[0] = 90
    monitor.measured_monotonic = float("-inf")
    view = monitor.status()
    assert view.state == StorageState.CRITICAL and view.free_disk_bytes == 90
    assert view.sqlite_growth_bytes == 10
    assert "SQLITE_SIZE_WARNING" in view.warnings


def test_storage_includes_shorts_quarantine_and_failed_scans(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        capture_directory=tmp_path / "raw", shorts_directory=tmp_path / "shorts",
        database_url="sqlite:///:memory:", storage_shorts_max_bytes=10,
    )
    settings.shorts_directory.mkdir()
    (settings.shorts_directory / "short.mp4").write_bytes(b"x" * 11)
    monitor = StorageMonitor(settings)
    assert monitor.status().state == StorageState.CRITICAL
    assert monitor.status().shorts_count == 1
    monitor.measured_monotonic = float("-inf")

    def unreadable(path: Path) -> int:
        raise PermissionError("injected unreadable storage")

    monkeypatch.setattr("ai_aquarium.storage_status.directory_bytes", unreadable)
    assert monitor.status().state == StorageState.CRITICAL
    assert "SCAN_FAILED" in monitor.status().warnings[0]


@pytest.mark.asyncio
@pytest.mark.parametrize("focused", [False, True])
async def test_published_10_11_pair_survives_recovery_unchanged(
    tmp_path: Path, focused: bool,
) -> None:
    raw = tmp_path / "raw"
    payload = capture_metadata_with_focus() if focused else capture_metadata()
    storage = RawCaptureStorage(raw, maximum_bytes=100)
    reference = await storage.store(byte_stream(b"webm"), content_type="video/webm;codecs=vp8",
                                    metadata=RawCaptureMetadata.model_validate(payload))
    sidecar = raw / reference.metadata_filename
    before = sidecar.read_bytes()
    assert published_pair(sidecar)
    for _ in range(2):
        report = recover_captures(raw, minimum_age_seconds=0, dry_run=False)
        assert report.valid_pairs == 1 and not report.entries
        assert sidecar.read_bytes() == before


def test_recovery_dry_run_quarantine_orphans_temps_and_idempotence(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    valid = write_raw(raw, "clip-valid")
    (raw / "orphan.webm").write_bytes(b"orphan video")
    (raw / "orphan-json.json").write_text("{}")
    (raw / ".upload.tmp").write_bytes(b"partial")
    pending = raw / ".pending" / "abandoned"
    pending.mkdir(parents=True)
    (pending / "clip.webm").write_bytes(b"pending video")
    factory = ShortFactory(raw_directory=raw, output_directory=tmp_path / "shorts",
                           processor=StubProcessor())
    assert len(factory.process_all()) == 1
    shorts_before = {p.name: p.read_bytes() for p in (tmp_path / "shorts").iterdir()}
    preview = recover_captures(raw, minimum_age_seconds=0)
    assert len(preview.entries) == 4 and preview.valid_pairs == 1
    assert (raw / "orphan.webm").is_file()
    applied = recover_captures(raw, minimum_age_seconds=0, dry_run=False)
    assert len(applied.entries) == 4
    assert len(list((tmp_path / "quarantine").glob("*/reason.json"))) == 4
    assert valid.read_bytes() == b"webm"
    again = recover_captures(raw, minimum_age_seconds=0, dry_run=False)
    assert again.entries == [] and again.valid_pairs == 1
    assert shorts_before == {p.name: p.read_bytes() for p in (tmp_path / "shorts").iterdir()}


def test_recovery_skips_recent_and_rejects_active_upload_lease(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "orphan.webm").write_bytes(b"recent")
    assert recover_captures(raw, dry_run=False).skipped_recent == 1
    with capture_lease(raw), pytest.raises(CaptureBusyError):
        recover_captures(raw, minimum_age_seconds=0, dry_run=False)
    assert (raw / "orphan.webm").read_bytes() == b"recent"


@pytest.mark.asyncio
async def test_interrupted_upload_preserves_data_in_quarantine(tmp_path: Path) -> None:
    raw = tmp_path / "raw"

    async def interrupted():  # type: ignore[no-untyped-def]
        yield b"partial recording"
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await RawCaptureStorage(raw, maximum_bytes=100).store(
            interrupted(), content_type="video/webm;codecs=vp8",
            metadata=RawCaptureMetadata.model_validate(capture_metadata()),
        )
    saved = list((tmp_path / "quarantine").rglob("*.webm"))
    assert len(saved) == 1 and saved[0].read_bytes() == b"partial recording"
    assert not list(raw.glob("*.webm"))


@pytest.mark.parametrize("renames", [1, 2])
def test_real_process_death_during_pair_publication_is_invisible_then_recoverable(
    tmp_path: Path, renames: int,
) -> None:
    raw = tmp_path / "raw"
    code = '''
import asyncio, json, os, sys
from pathlib import Path
from ai_aquarium.capture import RawCaptureStorage, RawCaptureMetadata
original = os.replace
calls = 0
def crash(source, destination):
    global calls
    original(source, destination)
    calls += 1
    if calls == int(sys.argv[3]):
        os._exit(17)
os.replace = crash
async def stream():
    yield b"webm"
asyncio.run(RawCaptureStorage(Path(sys.argv[1]), maximum_bytes=100).store(
    stream(), content_type="video/webm;codecs=vp8",
    metadata=RawCaptureMetadata.model_validate(json.loads(sys.argv[2]))))
'''
    result = subprocess.run([sys.executable, "-c", code, str(raw),
                             json.dumps(capture_metadata()), str(renames)], timeout=15)
    assert result.returncode == 17
    factory = ShortFactory(raw_directory=raw, output_directory=tmp_path / "shorts",
                           processor=StubProcessor())
    assert factory.process_all() == []
    report = recover_captures(raw, minimum_age_seconds=0, dry_run=False)
    assert len(report.entries) == 1
    assert len(list((tmp_path / "quarantine").rglob("*.webm"))) == 1
    assert len(list((tmp_path / "quarantine").rglob("clip-*.json"))) == 1 or renames == 2
    assert not recover_captures(raw, minimum_age_seconds=0, dry_run=False).entries
