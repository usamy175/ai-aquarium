from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ai_aquarium.config import Settings
from ai_aquarium.short_factory import (
    FFmpegToolchain,
    ShortFactory,
    ShortFactoryError,
    ShortFactoryParameters,
    ShortJob,
    ShortJobStatus,
)
from ai_aquarium.world import AGENT_NAMES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transforma captures raw WebM + JSON em Shorts verticais MP4."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--clip", type=Path, help="WebM específico; manual_test é permitido aqui.")
    source.add_argument(
        "--all", action="store_true", help="Processa raws elegíveis ainda pendentes."
    )
    parser.add_argument(
        "--include-manual",
        action="store_true",
        help="Inclui manual_test no batch; nunca é usado por padrão.",
    )
    parser.add_argument(
        "--force", action="store_true", help="Reprocessa o mesmo job explicitamente."
    )
    parser.add_argument("--raw-dir", type=Path, help="Sobrescreve captures/raw.")
    parser.add_argument("--output-dir", type=Path, help="Sobrescreve captures/shorts.")
    parser.add_argument("--ffmpeg-path", type=Path, help="Executável ffmpeg.")
    parser.add_argument("--ffprobe-path", type=Path, help="Executável ffprobe.")
    parser.add_argument("--ffprobe-timeout", type=float, help="Limite em segundos por probe.")
    parser.add_argument("--ffmpeg-timeout", type=float, help="Limite em segundos por render.")
    return parser.parse_args()


def _print_job(job: ShortJob) -> None:
    prefix = "OK" if job.status is ShortJobStatus.COMPLETED else "FAILED"
    output = job.output_path or "sem vídeo"
    print(f"[{prefix}] {job.job_id} | {job.source_clip} -> {output}")
    if job.generated_text:
        print(f"  hook: {job.generated_text.hook}")
        print(f"  título: {job.generated_text.short_title}")
        print(f"  descrição: {job.generated_text.description_stub}")
    print(f"  composição: {job.crop_strategy} | {job.crop_reason}")
    if job.output_duration_seconds:
        print(
            f"  {job.output_width}x{job.output_height} | "
            f"{job.output_duration_seconds:.3f}s | {job.output_codec} | {job.output_fps:g} FPS"
        )
    if job.error:
        print(f"  erro: {job.error}")
    for entry in job.processing_log:
        print(f"  log: {entry}")


def main() -> int:
    args = parse_args()
    settings = Settings()
    try:
        toolchain = FFmpegToolchain(
            ffmpeg=args.ffmpeg_path or settings.ffmpeg_path,
            ffprobe=args.ffprobe_path or settings.ffprobe_path,
            probe_timeout_seconds=(
                args.ffprobe_timeout if args.ffprobe_timeout is not None
                else settings.ffprobe_timeout_seconds
            ),
            render_timeout_seconds=(
                args.ffmpeg_timeout if args.ffmpeg_timeout is not None
                else settings.ffmpeg_render_timeout_seconds
            ),
        )
    except (ShortFactoryError, ValueError) as exc:
        print(f"Short Factory indisponível: {exc}", file=sys.stderr)
        return 2
    print(toolchain.ffmpeg_version)
    print(toolchain.ffprobe_version)
    agent_names = {
        f"agent-{index:02d}": name for index, name in enumerate(AGENT_NAMES, start=1)
    }
    parameters = ShortFactoryParameters(manifest_limit=settings.short_manifest_limit)
    factory = ShortFactory(
        raw_directory=args.raw_dir or settings.capture_directory,
        output_directory=args.output_dir or settings.shorts_directory,
        processor=toolchain,
        agent_names=agent_names,
        parameters=parameters,
    )
    if args.clip:
        jobs = [factory.process_clip(args.clip, force=args.force)]
    else:
        jobs = factory.process_all(force=args.force, include_manual=args.include_manual)
    if not jobs:
        print("Nenhum raw elegível pendente.")
        return 0
    for job in jobs:
        _print_job(job)
    failed = sum(job.status is ShortJobStatus.FAILED for job in jobs)
    completed = sum(job.status is ShortJobStatus.COMPLETED for job in jobs)
    print(f"Resumo: {completed} concluído(s), {failed} falho(s).")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
