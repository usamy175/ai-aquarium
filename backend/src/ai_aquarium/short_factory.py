from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import textwrap
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from fractions import Fraction
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ai_aquarium.capture import (
    CaptureTriggerMetadata,
    RawCaptureMetadata,
    StoredCaptureReference,
)
from ai_aquarium.domain import EventType, StoryCategory

SHORT_FACTORY_VERSION = "1.0"
MANIFEST_VERSION = "1.0"


class ShortFactoryError(RuntimeError):
    pass


class FFmpegUnavailableError(ShortFactoryError):
    pass


class InvalidRawCaptureError(ShortFactoryError):
    pass


class ShortJobStatus(StrEnum):
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CropStrategy(StrEnum):
    BLURRED_BACKGROUND_FIT = "BLURRED_BACKGROUND_FIT"


class ShortFactoryParameters(BaseModel):
    model_config = ConfigDict(frozen=True)

    output_width: int = 1080
    output_height: int = 1920
    output_fps: int = 30
    video_codec: str = "libx264"
    pixel_format: str = "yuv420p"
    crf: int = 20
    preset: str = "medium"
    foreground_width: int = 960
    foreground_border: int = 8
    background_work_width: int = 540
    background_work_height: int = 960
    background_blur_sigma: int = 24
    maximum_output_seconds: float = 35.0
    preferred_pre_roll_seconds: float = 12.0
    minimum_post_roll_seconds: float = 15.0
    manifest_limit: int = 256
    crop_strategy: CropStrategy = CropStrategy.BLURRED_BACKGROUND_FIT


SHORT_FACTORY_PARAMETERS = ShortFactoryParameters()


class StoredRawCaptureMetadata(RawCaptureMetadata):
    storage: StoredCaptureReference


class VideoProbe(BaseModel):
    model_config = ConfigDict(frozen=True)

    duration_seconds: float = Field(gt=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: float | None = Field(default=None, gt=0)
    codec: str
    pixel_format: str | None = None
    format_name: str
    size_bytes: int = Field(gt=0)
    has_audio: bool = False


class GeneratedShortText(BaseModel):
    model_config = ConfigDict(frozen=True)

    hook: str
    participants: str
    simulated_time: str
    context: str
    category: str
    brand: str = "AI AQUARIUM"


class ShortJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = SHORT_FACTORY_VERSION
    job_id: str
    source_capture_id: str | None = None
    source_clip: str
    source_metadata: str
    status: ShortJobStatus
    trigger: CaptureTriggerMetadata | None = None
    secondary_triggers: list[CaptureTriggerMetadata] = Field(default_factory=list)
    participants: list[str] = Field(default_factory=list)
    participant_names: list[str] = Field(default_factory=list)
    category: str | None = None
    score: float | None = None
    input_duration_seconds: float | None = None
    input_width: int | None = None
    input_height: int | None = None
    input_codec: str | None = None
    input_has_audio: bool | None = None
    output_duration_seconds: float | None = None
    output_width: int | None = None
    output_height: int | None = None
    output_fps: float | None = None
    output_codec: str | None = None
    output_pixel_format: str | None = None
    crop_strategy: CropStrategy
    trim_start_seconds: float | None = None
    generated_text: GeneratedShortText | None = None
    output_path: str | None = None
    metadata_path: str
    requested_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    ffmpeg_version: str | None = None
    ffprobe_version: str | None = None
    processing_log: list[str] = Field(default_factory=list, max_length=40)
    error: str | None = None


class ShortManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = MANIFEST_VERSION
    updated_at: datetime
    jobs: list[ShortJob] = Field(default_factory=list)


class MediaProcessor(Protocol):
    ffmpeg_version: str
    ffprobe_version: str

    def probe(self, path: Path) -> VideoProbe: ...

    def render(
        self,
        *,
        source: Path,
        destination: Path,
        overlay_ass: Path,
        trim_start_seconds: float,
        output_duration_seconds: float,
        parameters: ShortFactoryParameters,
    ) -> list[str]: ...


def _run_process(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(command),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise FFmpegUnavailableError(f"não foi possível executar {command[0]}: {exc}") from exc


def _resolve_executable(explicit: Path | None, environment_name: str, command: str) -> Path:
    candidate = explicit
    if candidate is None:
        configured = os.environ.get(environment_name)
        candidate = Path(configured) if configured else None
    if candidate is None:
        discovered = shutil.which(command)
        candidate = Path(discovered) if discovered else None
    if candidate is None or not candidate.is_file():
        raise FFmpegUnavailableError(
            f"{command} não encontrado; informe --{command}-path ou {environment_name}"
        )
    return candidate.resolve()


def _tool_version(executable: Path) -> str:
    result = _run_process([str(executable), "-version"])
    if result.returncode != 0:
        raise FFmpegUnavailableError(
            f"{executable.name} não pôde ser iniciado: {result.stderr.strip()}"
        )
    first_line = result.stdout.splitlines()[0] if result.stdout.splitlines() else ""
    if not first_line:
        raise FFmpegUnavailableError(f"{executable.name} não informou sua versão")
    return first_line.strip()


def _parse_fraction(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A"}:
        return None
    try:
        parsed = float(Fraction(value))
    except (ValueError, ZeroDivisionError):
        return None
    return parsed if 0 < parsed <= 240 else None


def _duration_from_packets(ffprobe: Path, source: Path) -> float:
    result = _run_process(
        [
            str(ffprobe),
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "packet=pts_time,duration_time",
            "-of",
            "csv=p=0",
            str(source),
        ]
    )
    if result.returncode != 0:
        raise InvalidRawCaptureError(
            f"ffprobe não conseguiu medir o vídeo: {result.stderr.strip()}"
        )
    maximum = 0.0
    for line in result.stdout.splitlines():
        values = line.split(",")
        try:
            pts = float(values[0])
            packet_duration = float(values[1]) if len(values) > 1 and values[1] else 0.0
        except ValueError:
            continue
        maximum = max(maximum, pts + packet_duration)
    if maximum <= 0:
        raise InvalidRawCaptureError("o vídeo não possui timestamps válidos")
    return maximum


def _filter_path(path: Path) -> str:
    return path.resolve().as_posix().replace(":", r"\:").replace("'", r"\'")


class FFmpegToolchain:
    def __init__(self, *, ffmpeg: Path | None = None, ffprobe: Path | None = None) -> None:
        self.ffmpeg = _resolve_executable(ffmpeg, "AQUARIUM_FFMPEG_PATH", "ffmpeg")
        self.ffprobe = _resolve_executable(ffprobe, "AQUARIUM_FFPROBE_PATH", "ffprobe")
        self.ffmpeg_version = _tool_version(self.ffmpeg)
        self.ffprobe_version = _tool_version(self.ffprobe)

    def probe(self, path: Path) -> VideoProbe:
        result = _run_process(
            [
                str(self.ffprobe),
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,r_frame_rate,duration",
                "-show_entries",
                "format=duration,size,format_name",
                "-of",
                "json",
                str(path),
            ]
        )
        if result.returncode != 0:
            raise InvalidRawCaptureError(f"ffprobe rejeitou {path.name}: {result.stderr.strip()}")
        try:
            payload = json.loads(result.stdout)
            streams = payload["streams"]
            video = next(stream for stream in streams if stream.get("codec_type") == "video")
            audio = any(stream.get("codec_type") == "audio" for stream in streams)
            format_info = payload["format"]
            duration_value = format_info.get("duration") or video.get("duration")
            duration = (
                float(duration_value)
                if duration_value
                else _duration_from_packets(self.ffprobe, path)
            )
            return VideoProbe(
                duration_seconds=round(duration, 3),
                width=int(video["width"]),
                height=int(video["height"]),
                fps=_parse_fraction(video.get("avg_frame_rate") or video.get("r_frame_rate")),
                codec=str(video["codec_name"]),
                pixel_format=video.get("pix_fmt"),
                format_name=str(format_info["format_name"]),
                size_bytes=int(format_info["size"]),
                has_audio=audio,
            )
        except (KeyError, StopIteration, TypeError, ValueError, ValidationError) as exc:
            raise InvalidRawCaptureError(
                f"ffprobe retornou dados incompletos para {path.name}"
            ) from exc

    def render(
        self,
        *,
        source: Path,
        destination: Path,
        overlay_ass: Path,
        trim_start_seconds: float,
        output_duration_seconds: float,
        parameters: ShortFactoryParameters,
    ) -> list[str]:
        border_width = parameters.foreground_width + 2 * parameters.foreground_border
        filter_graph = (
            "[0:v]split=2[background][foreground];"
            f"[background]scale={parameters.background_work_width}:"
            f"{parameters.background_work_height}:force_original_aspect_ratio=increase,"
            f"crop={parameters.background_work_width}:{parameters.background_work_height},"
            f"gblur=sigma={parameters.background_blur_sigma},"
            f"scale={parameters.output_width}:{parameters.output_height},"
            "eq=brightness=-0.24:saturation=0.72[background_ready];"
            f"[foreground]scale={parameters.foreground_width}:-2:"
            "force_original_aspect_ratio=decrease,"
            f"pad={border_width}:ih+{2 * parameters.foreground_border}:"
            f"{parameters.foreground_border}:{parameters.foreground_border}:"
            "color=0xD8FFF0@0.70[foreground_ready];"
            "[background_ready][foreground_ready]overlay=(W-w)/2:(H-h)/2[composed];"
            f"[composed]subtitles=filename='{_filter_path(overlay_ass)}'[output]"
        )
        command = [
            str(self.ffmpeg),
            "-hide_banner",
            "-loglevel",
            "warning",
            "-y",
            "-ss",
            f"{trim_start_seconds:.3f}",
            "-i",
            str(source),
            "-t",
            f"{output_duration_seconds:.3f}",
            "-filter_complex",
            filter_graph,
            "-map",
            "[output]",
            "-an",
            "-r",
            str(parameters.output_fps),
            "-c:v",
            parameters.video_codec,
            "-preset",
            parameters.preset,
            "-crf",
            str(parameters.crf),
            "-pix_fmt",
            parameters.pixel_format,
            "-movflags",
            "+faststart",
            str(destination),
        ]
        result = _run_process(command)
        log = [line for line in result.stderr.splitlines() if line.strip()][-30:]
        if result.returncode != 0:
            detail = "\n".join(log[-8:]) or f"código {result.returncode}"
            raise ShortFactoryError(f"FFmpeg falhou ao compor o Short: {detail}")
        return log


CATEGORY_LABELS: Mapping[str, str] = {
    StoryCategory.ROMANCE.value: "RELACIONAMENTO",
    StoryCategory.SOCIAL.value: "VIDA SOCIAL",
    StoryCategory.HOUSING.value: "NOVO LAR",
    StoryCategory.ECONOMY.value: "VIDA FINANCEIRA",
    StoryCategory.PERSONAL_GOAL.value: "OBJETIVO PESSOAL",
    StoryCategory.SURVIVAL.value: "BEM-ESTAR",
    "manual_test": "TESTE MANUAL",
}


def _participant_phrase(names: Sequence[str]) -> str:
    if not names:
        return "um morador"
    if len(names) == 1:
        return names[0]
    return " e ".join(names[:2])


def _hook_for(trigger: CaptureTriggerMetadata, names: Sequence[str]) -> str:
    people = _participant_phrase(names)
    templates: Mapping[str, str] = {
        EventType.ROMANTIC_RELATIONSHIP_STARTED.value: f"{people} começaram a namorar",
        EventType.ROMANTIC_RELATIONSHIP_ENDED.value: f"{people} encerraram o relacionamento",
        EventType.MUTUAL_ROMANTIC_INTEREST_FORMED.value: (
            f"O interesse entre {people} virou recíproco"
        ),
        EventType.ROMANTIC_INTEREST_FORMED.value: f"{people} percebeu um novo interesse",
        EventType.FRIENDSHIP_FORMED.value: f"{people} fortaleceram uma amizade",
        EventType.RIVALRY_FORMED.value: f"Uma rivalidade surgiu entre {people}",
        EventType.FRIENDSHIP_ENDED.value: f"A amizade entre {people} mudou",
        EventType.RIVALRY_ENDED.value: f"A rivalidade entre {people} chegou ao fim",
        EventType.HOME_CHANGED.value: f"{people} mudou de casa",
        EventType.RECURRING_EXPENSE_MISSED.value: f"{people} enfrentou pressão financeira",
        EventType.FINANCIAL_RESERVE_LOW.value: f"A reserva de {people} ficou baixa",
        EventType.GOAL_COMPLETED.value: f"{people} cumpriu um objetivo pessoal",
        EventType.GOAL_ABANDONED.value: f"{people} precisou rever um objetivo",
        EventType.HUNGER_HIGH.value: f"{people} chegou a um momento crítico de fome",
        EventType.ENERGY_LOW.value: f"{people} ficou com pouca energia",
        "MANUAL_TEST": "Um momento de teste no Aquário",
    }
    fallback: Mapping[str, str] = {
        StoryCategory.ROMANCE.value: f"Um novo capítulo romântico para {people}",
        StoryCategory.SOCIAL.value: f"Um encontro importante para {people}",
        StoryCategory.HOUSING.value: f"Uma mudança importante para {people}",
        StoryCategory.ECONOMY.value: f"Uma decisão financeira marcou {people}",
        StoryCategory.PERSONAL_GOAL.value: f"Um objetivo marcou o dia de {people}",
        StoryCategory.SURVIVAL.value: f"{people} precisou cuidar de si",
        "manual_test": "Um momento de teste no Aquário",
    }
    return templates.get(
        trigger.event_type,
        fallback.get(trigger.category, "Algo importante aconteceu no Aquário"),
    )


def _simulated_time(total_minutes: float) -> str:
    whole = max(0, math.floor(total_minutes))
    day = whole // (24 * 60) + 1
    minute_of_day = whole % (24 * 60)
    return f"Dia {day} · {minute_of_day // 60:02d}:{minute_of_day % 60:02d}"


def generate_short_text(
    metadata: StoredRawCaptureMetadata,
    agent_names: Mapping[str, str],
) -> GeneratedShortText:
    trigger = metadata.primary_trigger
    names = [agent_names.get(agent_id, agent_id) for agent_id in trigger.participant_ids]
    participants = " + ".join(names) if names else "Registro de validação"
    if metadata.secondary_triggers:
        context = "Outro momento importante aconteceu na mesma cena"
    elif trigger.story_thread_id:
        context = "Momento ligado a uma história acompanhada pelo Aquário"
    else:
        context = "Momento registrado pelo Diretor"
    return GeneratedShortText(
        hook=_hook_for(trigger, names),
        participants=participants,
        simulated_time=_simulated_time(trigger.simulated_timestamp),
        context=context,
        category=CATEGORY_LABELS.get(trigger.category, "MOMENTO DO AQUÁRIO"),
    )


def _wrap_ass(value: str, width: int, maximum_lines: int) -> str:
    cleaned = " ".join(value.split())
    lines = textwrap.wrap(cleaned, width=width, break_long_words=False, break_on_hyphens=False)
    if len(lines) > maximum_lines:
        lines = lines[:maximum_lines]
        lines[-1] = lines[-1].rstrip(" .") + "…"
    escaped = [line.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}") for line in lines]
    return r"\N".join(escaped)


def build_ass_overlay(text: GeneratedShortText, duration_seconds: float) -> str:
    end_seconds = max(1, math.ceil(duration_seconds))
    hours, remainder = divmod(end_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    end = f"{hours}:{minutes:02d}:{seconds:02d}.00"
    hook = _wrap_ass(text.hook, 27, 2)
    participants = _wrap_ass(text.participants, 34, 1)
    context = _wrap_ass(text.context, 48, 2)
    category = _wrap_ass(text.category, 28, 1)
    brand = _wrap_ass(text.brand, 24, 1)
    simulated_time = _wrap_ass(text.simulated_time, 28, 1)
    format_line = (
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding"
    )
    styles = [
        (
            "Style: Hook,Segoe UI Semibold,64,&H00FFFFFF,&H00FFFFFF,&H0021130E,"
            "&H88130D09,-1,0,0,0,100,100,0,0,3,3,0,8,72,72,92,1"
        ),
        (
            "Style: People,Segoe UI Semibold,43,&H003EEBD1,&H003EEBD1,&H0021130E,"
            "&H90130D09,-1,0,0,0,100,100,0,0,3,2,0,8,84,84,320,1"
        ),
        (
            "Style: Context,Segoe UI,31,&H00E8F5F2,&H00E8F5F2,&H0021130E,"
            "&H70130D09,0,0,0,0,100,100,0,0,3,2,0,8,90,90,398,1"
        ),
        (
            "Style: Category,Segoe UI Semibold,34,&H006E80FF,&H006E80FF,&H0021130E,"
            "&H90130D09,-1,0,0,0,100,100,1,0,3,2,0,2,110,160,320,1"
        ),
        (
            "Style: Time,Segoe UI,31,&H00FFFFFF,&H00FFFFFF,&H0021130E,&H90130D09,"
            "0,0,0,0,100,100,0,0,3,2,0,2,110,160,250,1"
        ),
        (
            "Style: Brand,Segoe UI Semibold,27,&H00D1F3EC,&H00D1F3EC,&H0021130E,"
            "&H80130D09,-1,0,0,0,100,100,2,0,3,2,0,1,82,210,178,1"
        ),
    ]
    event_format = (
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    )
    events = [
        f"Dialogue: 0,0:00:00.00,{end},Hook,,0,0,0,,{hook}",
        f"Dialogue: 0,0:00:00.00,{end},People,,0,0,0,,{participants}",
        f"Dialogue: 0,0:00:00.00,{end},Context,,0,0,0,,{context}",
        f"Dialogue: 0,0:00:00.00,{end},Category,,0,0,0,,{category}",
        f"Dialogue: 0,0:00:00.00,{end},Time,,0,0,0,,{simulated_time}",
        f"Dialogue: 0,0:00:00.00,{end},Brand,,0,0,0,,{brand}",
    ]
    return "\n".join(
        [
            "[Script Info]",
            "ScriptType: v4.00+",
            "PlayResX: 1080",
            "PlayResY: 1920",
            "WrapStyle: 2",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            format_line,
            *styles,
            "",
            "[Events]",
            event_format,
            *events,
            "",
        ]
    )


def _trim_plan(
    input_duration: float,
    event_offset: float,
    parameters: ShortFactoryParameters,
) -> tuple[float, float]:
    if input_duration <= parameters.maximum_output_seconds:
        return 0.0, input_duration
    start = max(0.0, event_offset - parameters.preferred_pre_roll_seconds)
    start = min(start, input_duration - parameters.maximum_output_seconds)
    duration = min(parameters.maximum_output_seconds, input_duration - start)
    if input_duration - event_offset < parameters.minimum_post_roll_seconds:
        start = max(0.0, input_duration - parameters.maximum_output_seconds)
        duration = input_duration - start
    return round(start, 3), round(duration, 3)


def _job_id(source_identity: str) -> str:
    material = f"{source_identity}|short-factory-{SHORT_FACTORY_VERSION}|1080x1920"
    return hashlib.sha256(material.encode()).hexdigest()[:24]


class ShortManifestStore:
    def __init__(self, path: Path, *, limit: int) -> None:
        self.path = path.resolve()
        self.limit = limit

    def load(self) -> ShortManifest:
        if not self.path.exists():
            return ShortManifest(updated_at=datetime.now(UTC))
        try:
            return ShortManifest.model_validate_json(self.path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as exc:
            raise ShortFactoryError(f"manifest inválido: {self.path}") from exc

    def find(self, job_id: str) -> ShortJob | None:
        return next((job for job in self.load().jobs if job.job_id == job_id), None)

    def upsert(self, job: ShortJob) -> None:
        manifest = self.load()
        jobs = [existing for existing in manifest.jobs if existing.job_id != job.job_id]
        jobs.append(job)
        jobs.sort(key=lambda item: item.requested_at, reverse=True)
        updated = ShortManifest(updated_at=datetime.now(UTC), jobs=jobs[: self.limit])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(f".{self.path.name}.tmp")
        temporary.write_text(updated.model_dump_json(indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, self.path)


class ShortFactory:
    def __init__(
        self,
        *,
        raw_directory: Path,
        output_directory: Path,
        processor: MediaProcessor,
        agent_names: Mapping[str, str] | None = None,
        parameters: ShortFactoryParameters = SHORT_FACTORY_PARAMETERS,
    ) -> None:
        self.raw_directory = raw_directory.resolve()
        self.output_directory = output_directory.resolve()
        self.processor = processor
        self.agent_names = dict(agent_names or {})
        self.parameters = parameters
        self.manifest = ShortManifestStore(
            self.output_directory / "manifest.json", limit=parameters.manifest_limit
        )

    def process_clip(self, clip: Path, *, force: bool = False) -> ShortJob:
        source = clip.resolve()
        metadata_path = source.with_suffix(".json")
        return self._process(metadata_path, explicit_source=source, allow_manual=True, force=force)

    def process_all(self, *, force: bool = False, include_manual: bool = False) -> list[ShortJob]:
        results: list[ShortJob] = []
        for metadata_path in sorted(self.raw_directory.glob("*.json")):
            try:
                metadata = self._load_metadata(metadata_path)
                if metadata.primary_trigger.manual_test and not include_manual:
                    continue
                if (
                    not metadata.primary_trigger.manual_test
                    and metadata.primary_trigger.directed_moment_level not in {"FOCUS", "HIGHLIGHT"}
                ):
                    continue
            except ShortFactoryError:
                pass
            results.append(
                self._process(
                    metadata_path,
                    explicit_source=None,
                    allow_manual=include_manual,
                    force=force,
                )
            )
        return results

    def _load_metadata(self, metadata_path: Path) -> StoredRawCaptureMetadata:
        try:
            return StoredRawCaptureMetadata.model_validate_json(
                metadata_path.read_text(encoding="utf-8")
            )
        except (OSError, ValidationError) as exc:
            raise InvalidRawCaptureError(f"metadata inválida: {metadata_path.name}") from exc

    def _validate_source(
        self,
        metadata_path: Path,
        metadata: StoredRawCaptureMetadata,
        explicit_source: Path | None,
        *,
        allow_manual: bool,
    ) -> tuple[Path, VideoProbe]:
        source = explicit_source or metadata_path.with_name(metadata.storage.video_filename)
        if not source.is_file():
            raise InvalidRawCaptureError(f"vídeo ausente: {source.name}")
        if source.suffix.lower() != ".webm":
            raise InvalidRawCaptureError("o input precisa ser WebM")
        if metadata_path.name != metadata.storage.metadata_filename:
            raise InvalidRawCaptureError("metadata_filename não corresponde ao sidecar")
        if source.name != metadata.storage.video_filename:
            raise InvalidRawCaptureError("video_filename não corresponde ao arquivo processado")
        if source.stat().st_size != metadata.storage.size_bytes:
            raise InvalidRawCaptureError("tamanho do WebM não corresponde ao metadata")
        trigger = metadata.primary_trigger
        if trigger.manual_test:
            if trigger.directed_moment_level != "MANUAL_TEST" or not allow_manual:
                raise InvalidRawCaptureError("manual_test exige processamento explícito")
        else:
            try:
                EventType(trigger.event_type)
                StoryCategory(trigger.category)
            except ValueError as exc:
                raise InvalidRawCaptureError("event type ou category desconhecido") from exc
            if trigger.directed_moment_level not in {"FOCUS", "HIGHLIGHT"}:
                raise InvalidRawCaptureError("somente FOCUS/HIGHLIGHT entram no batch")
            if trigger.score is None:
                raise InvalidRawCaptureError("evento automático precisa de score")
        probe = self.processor.probe(source)
        if "webm" not in probe.format_name and "matroska" not in probe.format_name:
            raise InvalidRawCaptureError("container real não é WebM/Matroska")
        if probe.width != metadata.width or probe.height != metadata.height:
            raise InvalidRawCaptureError("dimensões reais não correspondem ao metadata")
        if probe.codec.lower() != metadata.codec.lower():
            raise InvalidRawCaptureError("codec real não corresponde ao metadata")
        tolerance = max(1.0, metadata.actual_duration_seconds * 0.05)
        if abs(probe.duration_seconds - metadata.actual_duration_seconds) > tolerance:
            raise InvalidRawCaptureError("duração real não corresponde ao metadata")
        return source, probe

    def _process(
        self,
        metadata_path: Path,
        *,
        explicit_source: Path | None,
        allow_manual: bool,
        force: bool,
    ) -> ShortJob:
        requested_at = datetime.now(UTC)
        source_name = (
            explicit_source.name
            if explicit_source
            else metadata_path.with_suffix(".webm").name
        )
        identity = metadata_path.stem
        job_id = _job_id(identity)
        metadata: StoredRawCaptureMetadata | None = None
        job = ShortJob(
            job_id=job_id,
            source_clip=source_name,
            source_metadata=metadata_path.name,
            status=ShortJobStatus.PROCESSING,
            crop_strategy=self.parameters.crop_strategy,
            metadata_path=f"short-{job_id}.json",
            requested_at=requested_at,
            started_at=requested_at,
            ffmpeg_version=self.processor.ffmpeg_version,
            ffprobe_version=self.processor.ffprobe_version,
        )
        temporary_video = self.output_directory / f".{job_id}.tmp.mp4"
        temporary_metadata = self.output_directory / f".{job_id}.tmp.json"
        overlay_path = self.output_directory / f".{job_id}.overlay.ass"
        output_path = self.output_directory / f"short-{job_id}.mp4"
        final_metadata_path = self.output_directory / f"short-{job_id}.json"
        try:
            metadata = self._load_metadata(metadata_path)
            job_id = _job_id(metadata.storage.capture_id)
            existing = self.manifest.find(job_id)
            existing_output = (
                self.output_directory / (existing.output_path or "") if existing else None
            )
            existing_metadata = self.output_directory / existing.metadata_path if existing else None
            if (
                existing
                and existing.status is ShortJobStatus.COMPLETED
                and existing_output
                and existing_output.is_file()
                and existing_metadata
                and existing_metadata.is_file()
                and not force
            ):
                return existing
            temporary_video = self.output_directory / f".{job_id}.tmp.mp4"
            temporary_metadata = self.output_directory / f".{job_id}.tmp.json"
            overlay_path = self.output_directory / f".{job_id}.overlay.ass"
            output_path = self.output_directory / f"short-{job_id}.mp4"
            final_metadata_path = self.output_directory / f"short-{job_id}.json"
            source, input_probe = self._validate_source(
                metadata_path, metadata, explicit_source, allow_manual=allow_manual
            )
            generated_text = generate_short_text(metadata, self.agent_names)
            trim_start, planned_duration = _trim_plan(
                input_probe.duration_seconds,
                metadata.actual_pre_roll_seconds,
                self.parameters,
            )
            participant_names = [
                self.agent_names.get(agent_id, agent_id)
                for agent_id in metadata.primary_trigger.participant_ids
            ]
            job = ShortJob(
                job_id=job_id,
                source_capture_id=metadata.storage.capture_id,
                source_clip=source.name,
                source_metadata=metadata_path.name,
                status=ShortJobStatus.PROCESSING,
                trigger=metadata.primary_trigger,
                secondary_triggers=list(metadata.secondary_triggers),
                participants=list(metadata.primary_trigger.participant_ids),
                participant_names=participant_names,
                category=metadata.primary_trigger.category,
                score=metadata.primary_trigger.score,
                input_duration_seconds=input_probe.duration_seconds,
                input_width=input_probe.width,
                input_height=input_probe.height,
                input_codec=input_probe.codec,
                input_has_audio=input_probe.has_audio,
                crop_strategy=self.parameters.crop_strategy,
                trim_start_seconds=trim_start,
                generated_text=generated_text,
                metadata_path=final_metadata_path.name,
                requested_at=requested_at,
                started_at=datetime.now(UTC),
                ffmpeg_version=self.processor.ffmpeg_version,
                ffprobe_version=self.processor.ffprobe_version,
            )
            self.output_directory.mkdir(parents=True, exist_ok=True)
            self.manifest.upsert(job)
            overlay_path.write_text(
                build_ass_overlay(generated_text, planned_duration), encoding="utf-8-sig"
            )
            log = self.processor.render(
                source=source,
                destination=temporary_video,
                overlay_ass=overlay_path,
                trim_start_seconds=trim_start,
                output_duration_seconds=planned_duration,
                parameters=self.parameters,
            )
            output_probe = self.processor.probe(temporary_video)
            if (output_probe.width, output_probe.height) != (
                self.parameters.output_width,
                self.parameters.output_height,
            ):
                raise ShortFactoryError("FFmpeg produziu resolução inesperada")
            if abs(output_probe.width / output_probe.height - 9 / 16) > 0.001:
                raise ShortFactoryError("FFmpeg produziu aspect ratio diferente de 9:16")
            if (
                output_probe.codec != "h264"
                or output_probe.pixel_format != self.parameters.pixel_format
            ):
                raise ShortFactoryError("FFmpeg produziu codec ou pixel format incompatível")
            if output_probe.fps is None or abs(output_probe.fps - self.parameters.output_fps) > 0.1:
                raise ShortFactoryError("FFmpeg produziu FPS inesperado")
            completed = job.model_copy(
                update={
                    "status": ShortJobStatus.COMPLETED,
                    "output_duration_seconds": output_probe.duration_seconds,
                    "output_width": output_probe.width,
                    "output_height": output_probe.height,
                    "output_fps": output_probe.fps,
                    "output_codec": output_probe.codec,
                    "output_pixel_format": output_probe.pixel_format,
                    "output_path": output_path.name,
                    "finished_at": datetime.now(UTC),
                    "processing_log": [
                        (
                            "Input validado: "
                            f"{input_probe.width}x{input_probe.height}, "
                            f"{input_probe.codec}, {input_probe.duration_seconds:.3f}s"
                        ),
                        (
                            "Recorte planejado: "
                            f"início {trim_start:.3f}s, duração {planned_duration:.3f}s"
                        ),
                        "FFmpeg: composição vertical concluída",
                        *log,
                    ][-40:],
                    "error": None,
                }
            )
            temporary_metadata.write_text(
                completed.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            os.replace(temporary_video, output_path)
            os.replace(temporary_metadata, final_metadata_path)
            self.manifest.upsert(completed)
            return completed
        except Exception as exc:
            message = str(exc)[:2_000] or exc.__class__.__name__
            failed = job.model_copy(
                update={
                    "job_id": job_id,
                    "source_capture_id": metadata.storage.capture_id if metadata else None,
                    "metadata_path": final_metadata_path.name,
                    "status": ShortJobStatus.FAILED,
                    "finished_at": datetime.now(UTC),
                    "error": message,
                }
            )
            self.output_directory.mkdir(parents=True, exist_ok=True)
            temporary_metadata.write_text(
                failed.model_dump_json(indent=2) + "\n", encoding="utf-8"
            )
            os.replace(temporary_metadata, final_metadata_path)
            self.manifest.upsert(failed)
            return failed
        finally:
            temporary_video.unlink(missing_ok=True)
            temporary_metadata.unlink(missing_ok=True)
            overlay_path.unlink(missing_ok=True)
