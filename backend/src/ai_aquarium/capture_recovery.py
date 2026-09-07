"""Explicit offline recovery. Preserve incomplete transactions in quarantine, never purge."""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel

from ai_aquarium.capture import (
    CaptureValidationError,
    RawCaptureMetadata,
    StoredCaptureReference,
)


class CaptureBusyError(RuntimeError):
    pass


@contextmanager
def capture_lease(raw: Path) -> Iterator[None]:
    """Exclude recovery during an upload. OS releases the lease after process death."""
    raw.parent.mkdir(parents=True, exist_ok=True)
    path = raw.parent / f".{raw.name}.capture.lock"
    with path.open("a+b") as lock:
        if path.stat().st_size == 0:
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise CaptureBusyError("capture upload/recovery is active; retry when idle") from exc
        try:
            yield
        finally:
            lock.seek(0)
            if sys.platform == "win32":
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def read_pair_metadata(path: Path) -> StoredCaptureReference:
    if is_link(path) or path.stat().st_size > 128 * 1024:
        raise CaptureValidationError("unsafe or oversized capture sidecar")
    payload = json.loads(path.read_text(encoding="utf-8"))
    storage = StoredCaptureReference.model_validate(payload.pop("storage"))
    # Keep the optional legacy factory-only geometry intact; never rewrite metadata.
    payload.pop("editorial_focus_region", None)
    RawCaptureMetadata.model_validate(payload)
    if storage.metadata_filename != path.name or storage.video_filename != (
        path.with_suffix(".webm").name
    ):
        raise CaptureValidationError("capture filenames must be the local same-stem pair")
    if not storage.capture_id or Path(storage.capture_id).name != storage.capture_id:
        raise CaptureValidationError("invalid capture identity")
    return storage


def validate_pair(sidecar: Path) -> StoredCaptureReference:
    storage = read_pair_metadata(sidecar)
    video = sidecar.with_suffix(".webm")
    if is_link(video) or not video.is_file():
        raise CaptureValidationError("capture video missing or linked")
    if video.stat().st_size <= 0 or video.stat().st_size != storage.size_bytes:
        raise CaptureValidationError("capture video size does not match sidecar")
    return storage


def published_pair(sidecar: Path) -> bool:
    """Legacy flat pairs are accepted; in-flight 5D pairs have a pending barrier."""
    if sidecar.name.startswith(".") or not sidecar.with_suffix(".webm").is_file():
        return False
    if is_link(sidecar) or is_link(sidecar.with_suffix(".webm")):
        return False
    try:
        storage = read_pair_metadata(sidecar)
    except (OSError, ValueError, KeyError, TypeError):
        # Complete-but-invalid pairs still become isolated FAILED factory jobs.
        return not (sidecar.parent / ".pending").exists()
    return not (sidecar.parent / ".pending" / storage.capture_id).exists()


class RecoveryEntry(BaseModel):
    reason: str
    sources: list[str]
    quarantine_directory: str | None = None


class RecoveryReport(BaseModel):
    dry_run: bool
    entries: list[RecoveryEntry]
    skipped_recent: int = 0
    valid_pairs: int = 0


def quarantine_items(raw: Path, items: list[Path], reason: str) -> RecoveryEntry:
    raw = raw.resolve()
    items = list(dict.fromkeys(item for item in items if item.exists()))
    for item in items:
        if is_link(item) or not item.resolve().is_relative_to(raw):
            raise CaptureValidationError("recovery refuses links or paths outside raw storage")
        if item.is_dir() and any(is_link(child) for child in item.rglob("*")):
            raise CaptureValidationError("recovery refuses linked pending content")
    quarantine = raw.parent / "quarantine"
    if is_link(quarantine):
        raise CaptureValidationError("quarantine must not be a link")
    destination = quarantine / uuid4().hex
    destination.mkdir(parents=True)
    entry = RecoveryEntry(
        reason=reason, sources=[str(item) for item in items],
        quarantine_directory=str(destination),
    )
    # Journal first: even an interrupted recovery leaves evidence for manual inspection.
    with (destination / "reason.json").open("x", encoding="utf-8") as output:
        output.write(entry.model_dump_json(indent=2) + "\n")
        output.flush()
        os.fsync(output.fileno())
    for index, item in enumerate(items):
        item.rename(destination / f"{index}-{item.name}")
    logging.getLogger(__name__).warning("Capture quarantined: %s", entry.model_dump_json())
    return entry


def recover_captures(raw: Path, *, minimum_age_seconds: float = 3600, dry_run: bool = True
                     ) -> RecoveryReport:
    """Run with backend and factory stopped. A lease also guards active uploads."""
    raw = raw.resolve()
    report = RecoveryReport(dry_run=dry_run, entries=[])
    if not raw.exists():
        return report
    with capture_lease(raw):
        handled: set[Path] = set()

        def consider(items: list[Path], reason: str) -> None:
            items = list(dict.fromkeys(item for item in items if item.exists()))
            handled.update(items)
            if not items:
                return
            if any(is_link(item) for item in items):
                report.entries.append(RecoveryEntry(
                    reason="UNSAFE_LINK_REQUIRES_MANUAL_REVIEW", sources=[str(p) for p in items],
                ))
                return
            dates = [item.stat().st_mtime for item in items]
            for item in items:
                if item.is_dir():
                    dates.extend(child.stat().st_mtime for child in item.iterdir())
            if time.time() - max(dates) < minimum_age_seconds:
                report.skipped_recent += 1
                return
            report.entries.append(
                RecoveryEntry(reason=reason, sources=[str(p) for p in items]) if dry_run
                else quarantine_items(raw, items, reason)
            )

        pending = raw / ".pending"
        if is_link(pending):
            raise CaptureValidationError("pending directory must not be a link")
        if pending.exists():
            for transaction in sorted(pending.iterdir()):
                items = [transaction]
                if transaction.is_dir() and not is_link(transaction):
                    for child in transaction.iterdir():
                        if child.suffix in {".webm", ".json"}:
                            items.extend([raw / child.name, raw / child.with_suffix(".webm").name,
                                          raw / child.with_suffix(".json").name])
                    # Both files may already have moved before the final barrier removal.
                    for sidecar in raw.glob("*.json"):
                        try:
                            if read_pair_metadata(sidecar).capture_id == transaction.name:
                                items.extend([sidecar, sidecar.with_suffix(".webm")])
                        except (OSError, ValueError, KeyError, TypeError):
                            pass
                consider(items, "ABANDONED_PENDING_TRANSACTION")
        for path in sorted(raw.iterdir()):
            if path in handled or path.name == ".pending" or path.name == ".gitkeep":
                continue
            if path.suffix == ".tmp":
                consider([path], "ABANDONED_TEMPORARY_UPLOAD")
            elif path.suffix in {".webm", ".json"}:
                video, sidecar = path.with_suffix(".webm"), path.with_suffix(".json")
                if video in handled or sidecar in handled:
                    continue
                if not video.exists() or not sidecar.exists():
                    consider([video, sidecar], "ORPHAN_CAPTURE_PAIR")
                    continue
                try:
                    validate_pair(sidecar)
                    report.valid_pairs += 1
                    handled.update([video, sidecar])
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    consider([video, sidecar], f"INVALID_CAPTURE_PAIR: {str(exc)[:500]}")
        if not dry_run and pending.is_dir():
            with suppress(OSError):
                pending.rmdir()  # Only remove the empty infrastructure directory.
    return report
