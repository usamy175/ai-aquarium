"""Cached, warn-only disk budgets. No deletion, simulation dependency or DB writes."""

from __future__ import annotations

import logging
import os
import shutil
import time
from contextlib import suppress
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from sqlalchemy.engine import make_url

from ai_aquarium.config import Settings


class StorageState(StrEnum):
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class RetentionMode(StrEnum):
    WARN_ONLY = "WARN_ONLY"


class VolumeStatus(BaseModel):
    path: str
    free_bytes: int
    total_bytes: int


class StorageStatus(BaseModel):
    model_config = ConfigDict(frozen=True)

    state: StorageState
    policy: RetentionMode = RetentionMode.WARN_ONLY
    raw_bytes: int
    shorts_bytes: int
    quarantine_bytes: int
    raw_count: int
    shorts_count: int
    raw_max_bytes: int
    shorts_max_bytes: int
    min_free_disk_bytes: int
    sqlite_bytes: int | None
    sqlite_growth_bytes: int | None
    sqlite_warning_bytes: int
    free_disk_bytes: int
    volumes: list[VolumeStatus]
    warnings: list[str]
    measured_at_unix_seconds: float


def sqlite_path(database_url: str) -> Path | None:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or url.database in {None, "", ":memory:"}:
        return None
    return Path(str(url.database)).resolve()


def directory_bytes(directory: Path) -> int:
    if not directory.exists():
        return 0
    total = 0

    def fail(error: OSError) -> None:
        raise error

    for root, dirs, files in os.walk(directory, followlinks=False, onerror=fail):
        dirs[:] = [name for name in dirs if not _link(Path(root) / name)]
        for name in files:
            path = Path(root) / name
            if not _link(path):
                with suppress(FileNotFoundError):
                    total += path.stat().st_size
    return total


def _link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


class StorageMonitor:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.raw = settings.capture_directory.resolve()
        self.shorts = settings.shorts_directory.resolve()
        self.quarantine = self.raw.parent / "quarantine"
        self.database = sqlite_path(settings.database_url)
        self.cached: StorageStatus | None = None
        self.measured_monotonic = float("-inf")
        self.last_warning_monotonic = float("-inf")

    def status(self) -> StorageStatus:
        now = time.monotonic()
        if self.cached is not None and now - self.measured_monotonic < (
            self.settings.storage_cache_seconds
        ):
            return self.cached
        warnings: list[str] = []
        critical = False
        sizes: list[int] = []
        for directory in (self.raw, self.shorts, self.quarantine):
            try:
                sizes.append(directory_bytes(directory))
            except OSError as exc:
                sizes.append(0)
                critical = True
                warnings.append(f"SCAN_FAILED: {directory}: {exc}")
        raw_bytes, shorts_bytes, quarantine_bytes = sizes
        volumes: list[VolumeStatus] = []
        seen: set[str] = set()
        for path in (self.raw, self.shorts, self.quarantine, self.database):
            if path is None:
                continue
            ancestor = path
            while not ancestor.exists() and ancestor != ancestor.parent:
                ancestor = ancestor.parent
            try:
                # st_dev also distinguishes mount points on POSIX.
                volume_key = str(ancestor.stat().st_dev)
                if volume_key in seen:
                    continue
                seen.add(volume_key)
                disk = shutil.disk_usage(ancestor)
                volumes.append(VolumeStatus(
                    path=str(ancestor), free_bytes=disk.free, total_bytes=disk.total,
                ))
            except OSError as exc:
                critical = True
                warnings.append(f"VOLUME_UNAVAILABLE: {path}: {exc}")
        minimum = self.settings.storage_min_free_disk_bytes
        ratio = self.settings.storage_warning_threshold
        for volume in volumes:
            if volume.free_bytes <= minimum:
                critical = True
                warnings.append(f"FREE_DISK_CRITICAL: {volume.path}")
            elif volume.free_bytes <= minimum / ratio:
                warnings.append(f"FREE_DISK_WARNING: {volume.path}")
        for label, used, budget in (
            ("RAW_AND_QUARANTINE", raw_bytes + quarantine_bytes,
             self.settings.storage_raw_max_bytes),
            ("SHORTS", shorts_bytes, self.settings.storage_shorts_max_bytes),
        ):
            if used >= budget:
                critical = True
                warnings.append(f"{label}_BUDGET_CRITICAL")
            elif used >= budget * ratio:
                warnings.append(f"{label}_BUDGET_WARNING")
        db_bytes: int | None = None
        try:
            if self.database is not None:
                db_bytes = sum(
                    file.stat().st_size for file in (
                        self.database, Path(str(self.database) + "-wal"),
                        Path(str(self.database) + "-shm"), Path(str(self.database) + "-journal"),
                    ) if file.exists()
                )
        except OSError as exc:
            critical = True
            warnings.append(f"SQLITE_STAT_FAILED: {exc}")
        if db_bytes is not None and db_bytes >= self.settings.storage_sqlite_warning_bytes:
            warnings.append("SQLITE_SIZE_WARNING")
        previous_size = None if self.cached is None else self.cached.sqlite_bytes
        state = StorageState.CRITICAL if critical else (
            StorageState.WARNING if warnings else StorageState.OK
        )
        try:
            raw_count = sum(
                1 for file in self.raw.glob("*.webm")
                if not _link(file) and file.with_suffix(".json").is_file()
            )
            shorts_count = sum(
                1 for file in self.shorts.glob("*.mp4")
                if not file.name.startswith(".") and not _link(file)
            )
        except OSError as exc:
            raw_count = shorts_count = 0
            state = StorageState.CRITICAL
            warnings.append(f"COUNT_FAILED: {exc}")
        result = StorageStatus(
            state=state, raw_bytes=raw_bytes, shorts_bytes=shorts_bytes,
            quarantine_bytes=quarantine_bytes, raw_count=raw_count, shorts_count=shorts_count,
            raw_max_bytes=self.settings.storage_raw_max_bytes,
            shorts_max_bytes=self.settings.storage_shorts_max_bytes,
            min_free_disk_bytes=minimum, sqlite_bytes=db_bytes,
            sqlite_growth_bytes=(None if db_bytes is None or previous_size is None
                                 else db_bytes - previous_size),
            sqlite_warning_bytes=self.settings.storage_sqlite_warning_bytes,
            free_disk_bytes=min((v.free_bytes for v in volumes), default=0),
            volumes=volumes, warnings=warnings, measured_at_unix_seconds=time.time(),
        )
        if state != StorageState.OK and (
            self.cached is None or self.cached.state != state
            or now - self.last_warning_monotonic >= 300
        ):
            logging.getLogger(__name__).warning("Storage %s (warn-only): %s", state, warnings)
            self.last_warning_monotonic = now
        self.cached = result
        self.measured_monotonic = now
        return result
