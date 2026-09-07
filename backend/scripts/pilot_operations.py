"""Explicit local diagnostics and non-destructive capture recovery."""

import argparse
import sys

from ai_aquarium.capture_recovery import CaptureBusyError, recover_captures
from ai_aquarium.config import Settings
from ai_aquarium.storage_status import StorageMonitor


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Aquarium pilot storage operations")
    parser.add_argument("command", choices=["storage", "recover"])
    parser.add_argument(
        "--apply", action="store_true", help="Move incomplete captures to quarantine",
    )
    parser.add_argument("--minimum-age-seconds", type=float, default=None)
    args = parser.parse_args()
    settings = Settings()
    if args.command == "storage":
        print(StorageMonitor(settings).status().model_dump_json(indent=2))
        return 0
    minimum_age = (settings.capture_recovery_min_age_seconds
                   if args.minimum_age_seconds is None else args.minimum_age_seconds)
    if minimum_age < 0:
        parser.error("minimum age must be non-negative")
    try:
        report = recover_captures(
            settings.capture_directory, minimum_age_seconds=minimum_age, dry_run=not args.apply,
        )
    except (CaptureBusyError, OSError, ValueError) as exc:
        print(f"Recovery unavailable: {exc}", file=sys.stderr)
        return 1
    print(report.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
