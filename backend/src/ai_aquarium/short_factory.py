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
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ai_aquarium.capture import (
    AuthoritativeFocusRegion,
    CaptureTriggerMetadata,
    RawCaptureMetadata,
    StoredCaptureReference,
)
from ai_aquarium.capture_recovery import published_pair
from ai_aquarium.domain import EventType, StoryCategory
from ai_aquarium.short_templates import (
    DEFAULT_SHORT_LOCALE,
    display_names,
    render_editorial_template,
)

SHORT_FACTORY_VERSION = "1.3"
MANIFEST_VERSION = "1.3"


class ShortFactoryError(RuntimeError):
    pass


class FFmpegUnavailableError(ShortFactoryError):
    pass


class InvalidRawCaptureError(ShortFactoryError):
    pass


class MediaTimeoutError(ShortFactoryError):
    pass


class ShortJobStatus(StrEnum):
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CropStrategy(StrEnum):
    FULL_SCENE = "FULL_SCENE"
    FOCUS_CROP = "FOCUS_CROP"
    TEMPORAL_FOCUS = "TEMPORAL_FOCUS"
    # Retained so a 5C V1 manifest remains readable during the additive upgrade.
    BLURRED_BACKGROUND_FIT = "BLURRED_BACKGROUND_FIT"


class TemporalFramingStrategy(StrEnum):
    FULL_SCENE = "FULL_SCENE"
    LEGACY_STATIC = "LEGACY_STATIC"
    AUTHORITATIVE_WINDOW = "AUTHORITATIVE_WINDOW"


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
    focus_crop_max_zoom: float = 1.045
    focus_crop_zoom_seconds: float = 2.0
    focus_crop_horizontal_padding: int = 36
    focus_crop_vertical_padding: int = 28
    temporal_transition_max_seconds: float = 0.45
    temporal_focus_minimum_seconds: float = 1.2
    hook_maximum_characters: int = 82
    title_maximum_characters: int = 76
    description_maximum_characters: int = 220
    manifest_limit: int = 256
    allow_focus_crop: bool = True
    crop_strategy: CropStrategy = CropStrategy.FULL_SCENE


SHORT_FACTORY_PARAMETERS = ShortFactoryParameters()


class EditorialFocusRegion(BaseModel):
    """Legacy 5C2 controlled-fixture framing kept readable for old sidecars."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    frame_width: int = Field(gt=0)
    frame_height: int = Field(gt=0)
    participant_ids: list[str] = Field(min_length=1, max_length=20)
    confidence: Literal["AUTHORITATIVE"] = "AUTHORITATIVE"


class StoredRawCaptureMetadata(RawCaptureMetadata):
    storage: StoredCaptureReference
    editorial_focus_region: EditorialFocusRegion | None = None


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

    locale: str = DEFAULT_SHORT_LOCALE
    template_variant: int = Field(default=0, ge=0)
    hook: str = Field(min_length=1, max_length=82)
    short_title: str = Field(default="", max_length=76)
    description_stub: str = Field(default="", max_length=220)
    participants: str
    simulated_time: str
    context: str
    category: str
    event_reinforcement: str = "MOMENTO IMPORTANTE"
    ending: str = "Uma história do Aquário"
    brand: str = "AI AQUARIUM"


class ShortTimeline(BaseModel):
    model_config = ConfigDict(frozen=True)

    hook_start_seconds: float = Field(ge=0)
    hook_end_seconds: float = Field(gt=0)
    participants_start_seconds: float = Field(ge=0)
    participants_end_seconds: float = Field(gt=0)
    context_start_seconds: float = Field(ge=0)
    context_end_seconds: float = Field(gt=0)
    event_start_seconds: float = Field(ge=0)
    event_end_seconds: float = Field(gt=0)
    closing_start_seconds: float = Field(ge=0)
    closing_end_seconds: float = Field(gt=0)


class CropPlan(BaseModel):
    model_config = ConfigDict(frozen=True)

    strategy: CropStrategy
    temporal_strategy: TemporalFramingStrategy = TemporalFramingStrategy.FULL_SCENE
    reason: str
    crop_x: int | None = None
    crop_y: int | None = None
    crop_width: int | None = None
    crop_height: int | None = None
    maximum_zoom: float = 1.0
    source_width: int | None = None
    source_height: int | None = None
    source_event_offset_seconds: float | None = None
    source_focus_start_seconds: float | None = None
    source_focus_end_seconds: float | None = None
    event_offset_seconds: float | None = None
    focus_start_seconds: float | None = None
    focus_end_seconds: float | None = None
    transition_duration_seconds: float | None = None
    fallback_reason: str | None = None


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
    temporal_framing_strategy: TemporalFramingStrategy = (
        TemporalFramingStrategy.FULL_SCENE
    )
    crop_reason: str = "legacy 5C V1 composition"
    focus_region: AuthoritativeFocusRegion | EditorialFocusRegion | None = None
    crop_plan: CropPlan | None = None
    trim_start_seconds: float | None = None
    timeline: ShortTimeline | None = None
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
        crop_plan: CropPlan,
        timeline: ShortTimeline,
        parameters: ShortFactoryParameters,
    ) -> list[str]: ...


def _run_process(
    command: Sequence[str], *, timeout_seconds: float
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(command),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as exc:
        # subprocess.run kills AND waits for this direct child on Windows and POSIX.
        # No shell or wrapper process is used for the configured native executables.
        raise MediaTimeoutError(
            f"{Path(command[0]).name}: timeout após {timeout_seconds:g}s; "
            "processo encerrado e aguardado; input preservado, retry permitido"
        ) from exc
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


def _tool_version(executable: Path, *, timeout_seconds: float) -> str:
    result = _run_process([str(executable), "-version"], timeout_seconds=timeout_seconds)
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


def _duration_from_packets(ffprobe: Path, source: Path, *, timeout_seconds: float) -> float:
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
        ],
        timeout_seconds=timeout_seconds,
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
    def __init__(
        self, *, ffmpeg: Path | None = None, ffprobe: Path | None = None,
        probe_timeout_seconds: float = 60.0, render_timeout_seconds: float = 900.0,
    ) -> None:
        if not all(math.isfinite(value) and value > 0 for value in (
            probe_timeout_seconds, render_timeout_seconds,
        )):
            raise ValueError("media timeouts must be finite and positive")
        self.probe_timeout_seconds = probe_timeout_seconds
        self.render_timeout_seconds = render_timeout_seconds
        self.ffmpeg = _resolve_executable(ffmpeg, "AQUARIUM_FFMPEG_PATH", "ffmpeg")
        self.ffprobe = _resolve_executable(ffprobe, "AQUARIUM_FFPROBE_PATH", "ffprobe")
        self.ffmpeg_version = _tool_version(self.ffmpeg, timeout_seconds=probe_timeout_seconds)
        self.ffprobe_version = _tool_version(self.ffprobe, timeout_seconds=probe_timeout_seconds)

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
            ],
            timeout_seconds=self.probe_timeout_seconds,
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
                else _duration_from_packets(
                    self.ffprobe, path, timeout_seconds=self.probe_timeout_seconds
                )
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
        crop_plan: CropPlan,
        timeline: ShortTimeline,
        parameters: ShortFactoryParameters,
    ) -> list[str]:
        fade_out_start = max(0.0, output_duration_seconds - 0.7)
        if crop_plan.strategy in {
            CropStrategy.FOCUS_CROP,
            CropStrategy.TEMPORAL_FOCUS,
        }:
            crop_values = (
                crop_plan.crop_x,
                crop_plan.crop_y,
                crop_plan.crop_width,
                crop_plan.crop_height,
            )
            if any(value is None for value in crop_values):
                raise ShortFactoryError("crop focal exige retângulo validado")
            crop_x, crop_y, crop_width, crop_height = crop_values
            zoom_start_seconds = (
                crop_plan.focus_start_seconds
                if crop_plan.strategy is CropStrategy.TEMPORAL_FOCUS
                and crop_plan.focus_start_seconds is not None
                else timeline.event_start_seconds - parameters.focus_crop_zoom_seconds
            )
            zoom_start_frame = max(0, round(zoom_start_seconds * parameters.output_fps))
            zoom_step = (crop_plan.maximum_zoom - 1.0) / max(
                1.0, parameters.focus_crop_zoom_seconds * parameters.output_fps
            )
            focus_filter = (
                f"crop={crop_width}:{crop_height}:{crop_x}:{crop_y},"
                f"scale={parameters.output_width}:{parameters.output_height}:flags=lanczos,"
                "zoompan="
                f"z='if(lte(on,{zoom_start_frame}),1,min(zoom+{zoom_step:.7f},"
                f"{crop_plan.maximum_zoom:.4f}))':"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d=1:s={parameters.output_width}x{parameters.output_height}:"
                f"fps={parameters.output_fps}"
            )
            if crop_plan.strategy is CropStrategy.FOCUS_CROP:
                composition = f"[0:v]{focus_filter}[composed];"
            else:
                focus_start = crop_plan.focus_start_seconds
                focus_end = crop_plan.focus_end_seconds
                transition = crop_plan.transition_duration_seconds
                if focus_start is None or focus_end is None or transition is None:
                    raise ShortFactoryError("TEMPORAL_FOCUS exige janela temporal validada")
                transition_in_end = focus_start + transition
                transition_out_start = focus_end - transition
                blend_weight = (
                    f"if(lt(T,{focus_start:.3f}),0,"
                    f"if(lt(T,{transition_in_end:.3f}),"
                    f"(T-{focus_start:.3f})/{transition:.3f},"
                    f"if(lt(T,{transition_out_start:.3f}),1,"
                    f"if(lt(T,{focus_end:.3f}),"
                    f"({focus_end:.3f}-T)/{transition:.3f},0))))"
                )
                blend_expression = f"A*(1-({blend_weight}))+B*({blend_weight})"
                border_width = parameters.foreground_width + 2 * parameters.foreground_border
                composition = (
                    "[0:v]setpts=PTS-STARTPTS,split=3[background][foreground][focus_source];"
                    f"[background]scale={parameters.background_work_width}:"
                    f"{parameters.background_work_height}:force_original_aspect_ratio=increase:"
                    "flags=lanczos,"
                    f"crop={parameters.background_work_width}:{parameters.background_work_height},"
                    f"gblur=sigma={parameters.background_blur_sigma},"
                    f"scale={parameters.output_width}:{parameters.output_height}:flags=lanczos,"
                    "eq=brightness=-0.24:saturation=0.72[background_ready];"
                    f"[foreground]scale={parameters.foreground_width}:-2:"
                    "force_original_aspect_ratio=decrease:flags=lanczos,"
                    f"pad={border_width}:ih+{2 * parameters.foreground_border}:"
                    f"{parameters.foreground_border}:{parameters.foreground_border}:"
                    "color=0xD8FFF0@0.70[foreground_ready];"
                    "[background_ready][foreground_ready]"
                    f"overlay=(W-w)/2:(H-h)/2:shortest=1,fps={parameters.output_fps}"
                    "[full_scene];"
                    f"[focus_source]{focus_filter}[focus_scene];"
                    "[full_scene][focus_scene]"
                    f"blend=all_expr='{blend_expression}':shortest=1[composed];"
                )
        else:
            border_width = parameters.foreground_width + 2 * parameters.foreground_border
            composition = (
                "[0:v]split=2[background][foreground];"
                f"[background]scale={parameters.background_work_width}:"
                f"{parameters.background_work_height}:force_original_aspect_ratio=increase:"
                "flags=lanczos,"
                f"crop={parameters.background_work_width}:{parameters.background_work_height},"
                f"gblur=sigma={parameters.background_blur_sigma},"
                f"scale={parameters.output_width}:{parameters.output_height}:flags=lanczos,"
                "eq=brightness=-0.24:saturation=0.72[background_ready];"
                f"[foreground]scale={parameters.foreground_width}:-2:"
                "force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={border_width}:ih+{2 * parameters.foreground_border}:"
                f"{parameters.foreground_border}:{parameters.foreground_border}:"
                "color=0xD8FFF0@0.70[foreground_ready];"
                "[background_ready][foreground_ready]overlay=(W-w)/2:(H-h)/2[composed];"
            )
        filter_graph = (
            composition
            + "[composed]"
            + f"fade=t=in:st=0:d=0.15,fade=t=out:st={fade_out_start:.3f}:d=0.7"
            + "[timed];"
            + f"[timed]subtitles=filename='{_filter_path(overlay_ass)}'[output]"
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
        result = _run_process(command, timeout_seconds=self.render_timeout_seconds)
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
    names = display_names(trigger.participant_ids, agent_names)
    participants = " + ".join(names) if names else "Registro de validação"
    simulated_time = _simulated_time(trigger.simulated_timestamp)
    editorial = render_editorial_template(trigger, names, simulated_time)
    if metadata.secondary_triggers:
        context = "A mesma cena também registrou outro momento importante"
    elif trigger.story_thread_id:
        context = "Esta cena faz parte de uma história acompanhada"
    else:
        context = ""
    return GeneratedShortText(
        locale=DEFAULT_SHORT_LOCALE,
        template_variant=editorial.variant,
        hook=editorial.hook,
        short_title=editorial.short_title,
        description_stub=editorial.description_stub,
        participants=participants,
        simulated_time=simulated_time,
        context=context,
        category=CATEGORY_LABELS.get(trigger.category, "MOMENTO DO AQUÁRIO"),
        event_reinforcement=editorial.reinforcement,
        ending=f"História registrada no {simulated_time.split(' ·')[0]}",
    )


def _wrap_ass(value: str, width: int, maximum_lines: int) -> str:
    cleaned = " ".join(value.split())
    lines = textwrap.wrap(cleaned, width=width, break_long_words=False, break_on_hyphens=False)
    if len(lines) > maximum_lines:
        lines = lines[:maximum_lines]
        lines[-1] = lines[-1].rstrip(" .") + "…"
    escaped = [line.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}") for line in lines]
    return r"\N".join(escaped)


def _timeline_plan(
    output_duration: float,
    event_offset: float,
    trim_start: float,
) -> ShortTimeline:
    duration = max(0.1, output_duration)
    hook_end = min(duration, 3.2)
    participants_start = min(duration * 0.2, 1.4)
    participants_end = min(duration, max(participants_start + 0.1, 5.6))
    context_start = min(duration * 0.35, 3.6)
    context_end = min(duration, max(context_start + 0.1, 7.2))
    event_start = max(0.0, min(duration - 0.1, event_offset - trim_start))
    event_end = min(duration, max(event_start + 0.1, event_start + 2.8))
    closing_start = max(event_end + 0.5, duration - 2.6)
    closing_start = min(closing_start, max(0.0, duration - 0.1))
    return ShortTimeline(
        hook_start_seconds=0.0,
        hook_end_seconds=round(hook_end, 3),
        participants_start_seconds=round(participants_start, 3),
        participants_end_seconds=round(participants_end, 3),
        context_start_seconds=round(context_start, 3),
        context_end_seconds=round(context_end, 3),
        event_start_seconds=round(event_start, 3),
        event_end_seconds=round(event_end, 3),
        closing_start_seconds=round(closing_start, 3),
        closing_end_seconds=round(duration, 3),
    )


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, remainder = divmod(centiseconds, 360_000)
    minutes, remainder = divmod(remainder, 6_000)
    whole_seconds, fraction = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{whole_seconds:02d}.{fraction:02d}"


CATEGORY_ACCENTS: Mapping[str, str] = {
    "RELACIONAMENTO": "&H009C7AFF",
    "VIDA SOCIAL": "&H00D1EB3E",
    "NOVO LAR": "&H0060B8F4",
    "VIDA FINANCEIRA": "&H006EA3FF",
    "OBJETIVO PESSOAL": "&H00FFA97C",
    "BEM-ESTAR": "&H00806EFF",
    "TESTE MANUAL": "&H00D1EB3E",
}


def build_ass_overlay(text: GeneratedShortText, timeline: ShortTimeline) -> str:
    hook = _wrap_ass(text.hook, 25, 2)
    participants = _wrap_ass(text.participants.upper(), 30, 1)
    context = _wrap_ass(text.context, 42, 2)
    information = _wrap_ass(f"{text.category}  ·  {text.simulated_time}", 38, 2)
    reinforcement = _wrap_ass(text.event_reinforcement, 27, 2)
    ending = _wrap_ass(text.ending, 38, 1)
    brand = _wrap_ass(text.brand, 24, 1)
    accent = CATEGORY_ACCENTS.get(text.category, "&H00D1EB3E")
    format_line = (
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding"
    )
    styles = [
        (
            "Style: Brand,Segoe UI Semibold,24,&H00D1F3EC,&H00D1F3EC,&H0021130E,"
            "&H70130D09,-1,0,0,0,100,100,2,0,3,2,0,7,72,220,54,1"
        ),
        (
            "Style: Hook,Segoe UI Semibold,61,&H00FFFFFF,&H00FFFFFF,&H0021130E,"
            "&H94130D09,-1,0,0,0,100,100,0,0,3,3,0,7,72,220,128,1"
        ),
        (
            f"Style: People,Segoe UI Semibold,41,{accent},{accent},&H0021130E,"
            "&H90130D09,-1,0,0,0,100,100,1,0,3,2,0,7,78,220,318,1"
        ),
        (
            "Style: Context,Segoe UI,30,&H00E8F5F2,&H00E8F5F2,&H0021130E,"
            "&H78130D09,0,0,0,0,100,100,0,0,3,2,0,7,78,220,402,1"
        ),
        (
            f"Style: Info,Segoe UI Semibold,27,{accent},{accent},&H0021130E,"
            "&H78130D09,-1,0,0,0,100,100,1,0,3,2,0,7,78,220,486,1"
        ),
        (
            f"Style: Event,Segoe UI Semibold,48,{accent},{accent},&H0021130E,"
            "&HA0130D09,-1,0,0,0,100,100,1,0,3,3,0,2,72,220,420,1"
        ),
        (
            "Style: ClosingBrand,Segoe UI Semibold,48,&H00D1F3EC,&H00D1F3EC,"
            "&H0021130E,&H90130D09,-1,0,0,0,100,100,2,0,3,3,0,5,72,220,0,1"
        ),
        (
            "Style: Ending,Segoe UI,29,&H00FFFFFF,&H00FFFFFF,&H0021130E,"
            "&H80130D09,0,0,0,0,100,100,0,0,3,2,0,5,72,220,118,1"
        ),
    ]
    event_format = (
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    )
    def cue(start: float, end: float, style: str, value: str) -> str:
        return (
            f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},{style},,0,0,0,,"
            f"{{\\fad(140,260)}}{value}"
        )
    events = [
        cue(0.1, timeline.closing_start_seconds, "Brand", brand),
        cue(timeline.hook_start_seconds, timeline.hook_end_seconds, "Hook", hook),
        cue(
            timeline.participants_start_seconds,
            timeline.participants_end_seconds,
            "People",
            participants,
        ),
        cue(timeline.context_start_seconds, timeline.context_end_seconds, "Info", information),
        cue(
            timeline.event_start_seconds,
            timeline.event_end_seconds,
            "Event",
            reinforcement,
        ),
        cue(
            timeline.closing_start_seconds,
            timeline.closing_end_seconds,
            "ClosingBrand",
            brand,
        ),
        cue(
            timeline.closing_start_seconds,
            timeline.closing_end_seconds,
            "Ending",
            ending,
        ),
    ]
    if context:
        events.insert(
            4,
            cue(
                timeline.context_start_seconds,
                timeline.context_end_seconds,
                "Context",
                context,
            ),
        )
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


def _crop_plan(
    metadata: StoredRawCaptureMetadata,
    probe: VideoProbe,
    parameters: ShortFactoryParameters,
    *,
    trim_start_seconds: float = 0.0,
    output_duration_seconds: float | None = None,
) -> CropPlan:
    def fallback(reason: str) -> CropPlan:
        return CropPlan(
            strategy=CropStrategy.FULL_SCENE,
            temporal_strategy=TemporalFramingStrategy.FULL_SCENE,
            reason=reason,
            source_width=probe.width,
            source_height=probe.height,
            fallback_reason=reason,
        )

    if not parameters.allow_focus_crop:
        return fallback("crop focal desativado; cena completa preservada")
    region: EditorialFocusRegion | None
    authoritative = metadata.focus_region
    if authoritative is not None:
        if not authoritative.crop_eligible:
            return fallback(
                "foco autoritativo marcou fallback: "
                f"{authoritative.eligibility_reason}"
            )
        if (
            authoritative.canvas_resolution.width,
            authoritative.canvas_resolution.height,
        ) != (probe.width, probe.height):
            return fallback(
                "resolução do foco autoritativo não corresponde ao vídeo"
            )
        screen = authoritative.screen_bounds
        normalized = authoritative.normalized_bounds
        normalized_screen = (
            normalized.x * probe.width,
            normalized.y * probe.height,
            normalized.width * probe.width,
            normalized.height * probe.height,
        )
        if any(
            abs(expected - actual) > 1.5
            for expected, actual in zip(
                normalized_screen,
                (screen.x, screen.y, screen.width, screen.height),
                strict=True,
            )
        ):
            return fallback("geometria normalizada do foco é inconsistente")
        left = math.floor(screen.x)
        top = math.floor(screen.y)
        right = math.ceil(screen.x + screen.width)
        bottom = math.ceil(screen.y + screen.height)
        region = EditorialFocusRegion(
            x=left,
            y=top,
            width=right - left,
            height=bottom - top,
            frame_width=probe.width,
            frame_height=probe.height,
            participant_ids=list(authoritative.participant_ids),
        )
        success_reason = "foco autoritativo do Director cobre os participantes"
        horizontal_padding = 0
        vertical_padding = 0
    else:
        region = metadata.editorial_focus_region
        success_reason = "região editorial legada cobre os participantes"
        horizontal_padding = parameters.focus_crop_horizontal_padding
        vertical_padding = parameters.focus_crop_vertical_padding
    if region is None:
        return fallback("raw sem região de foco autoritativa; cena completa preservada")
    if (region.frame_width, region.frame_height) != (probe.width, probe.height):
        return fallback("região editorial não corresponde ao frame")
    if region.x + region.width > probe.width or region.y + region.height > probe.height:
        return fallback("região editorial excede o frame")
    participants = set(metadata.primary_trigger.participant_ids)
    if not participants or not participants.issubset(region.participant_ids):
        return fallback("região editorial não cobre todos os participantes")
    crop_height = probe.height - (probe.height % 2)
    crop_width = int(crop_height * 9 / 16)
    crop_width -= crop_width % 2
    if probe.width <= probe.height or crop_width > probe.width:
        return fallback("fonte vertical preservada integralmente em FULL_SCENE")
    if region.width + 2 * horizontal_padding > crop_width:
        return fallback("participantes não cabem com segurança no crop 9:16")
    if region.height + 2 * vertical_padding > crop_height:
        return fallback("região vertical não cabe com margem segura")
    center_x = region.x + region.width / 2
    crop_x = round(center_x - crop_width / 2)
    crop_x = max(0, min(crop_x, probe.width - crop_width))
    crop_x -= crop_x % 2
    safe_left = crop_x + horizontal_padding
    safe_right = crop_x + crop_width - horizontal_padding
    if region.x < safe_left or region.x + region.width > safe_right:
        return fallback("foco ficaria sem margem horizontal segura no crop")
    plan = CropPlan(
        strategy=CropStrategy.FOCUS_CROP,
        temporal_strategy=TemporalFramingStrategy.LEGACY_STATIC,
        reason=success_reason,
        crop_x=crop_x,
        crop_y=0,
        crop_width=crop_width,
        crop_height=crop_height,
        maximum_zoom=parameters.focus_crop_max_zoom,
        source_width=probe.width,
        source_height=probe.height,
    )
    timestamps = metadata.focus_timestamps
    if authoritative is None or timestamps is None or not timestamps.has_temporal_window:
        return plan.model_copy(
            update={"reason": f"{success_reason}; validade temporal legada ausente"}
        )
    assert timestamps.event_offset_seconds is not None
    assert timestamps.focus_start_seconds is not None
    assert timestamps.focus_end_seconds is not None
    duration = output_duration_seconds or probe.duration_seconds
    source_event = timestamps.event_offset_seconds
    source_start = timestamps.focus_start_seconds
    source_end = timestamps.focus_end_seconds
    event_offset = source_event - trim_start_seconds
    focus_start = max(0.0, source_start - trim_start_seconds)
    focus_end = min(duration, source_end - trim_start_seconds)
    if event_offset < 0 or event_offset > duration:
        return fallback("evento focal ficou fora do recorte editorial")
    focus_duration = focus_end - focus_start
    if focus_duration < parameters.temporal_focus_minimum_seconds:
        return fallback("janela focal temporal curta demais para transição segura")
    transition = min(
        parameters.temporal_transition_max_seconds,
        focus_duration / 3,
    )
    if transition < 0.15:
        return fallback("janela focal não comporta transição temporal legível")
    return plan.model_copy(
        update={
            "strategy": CropStrategy.TEMPORAL_FOCUS,
            "temporal_strategy": TemporalFramingStrategy.AUTHORITATIVE_WINDOW,
            "reason": "janela temporal e geometria autoritativas do Director",
            "source_event_offset_seconds": round(source_event, 3),
            "source_focus_start_seconds": round(source_start, 3),
            "source_focus_end_seconds": round(source_end, 3),
            "event_offset_seconds": round(event_offset, 3),
            "focus_start_seconds": round(focus_start, 3),
            "focus_end_seconds": round(focus_end, 3),
            "transition_duration_seconds": round(transition, 3),
        }
    )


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
        if source.parent != self.raw_directory or not published_pair(metadata_path):
            raise InvalidRawCaptureError(
                "capture is incomplete, pending or outside the raw directory"
            )
        return self._process(metadata_path, explicit_source=source, allow_manual=True, force=force)

    def process_all(self, *, force: bool = False, include_manual: bool = False) -> list[ShortJob]:
        results: list[ShortJob] = []
        for metadata_path in sorted(self.raw_directory.glob("*.json")):
            if not published_pair(metadata_path):
                continue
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
        if source.resolve().parent != self.raw_directory or source.is_symlink():
            raise InvalidRawCaptureError("capture must remain inside the configured raw directory")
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
        if any(not participant.strip() for participant in trigger.participant_ids):
            raise InvalidRawCaptureError("participants contém identificador vazio")
        if len(set(trigger.participant_ids)) != len(trigger.participant_ids):
            raise InvalidRawCaptureError("participants contém identificador duplicado")
        if metadata.directed_moment_level != trigger.directed_moment_level:
            raise InvalidRawCaptureError("nível do trigger não corresponde ao metadata")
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
            if trigger.score_components is None:
                raise InvalidRawCaptureError("evento automático precisa dos componentes do score")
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
            if len(generated_text.hook) > self.parameters.hook_maximum_characters:
                raise ShortFactoryError("hook excede o limite editorial")
            if len(generated_text.short_title) > self.parameters.title_maximum_characters:
                raise ShortFactoryError("short_title excede o limite editorial")
            if (
                len(generated_text.description_stub)
                > self.parameters.description_maximum_characters
            ):
                raise ShortFactoryError("description_stub excede o limite editorial")
            trim_start, planned_duration = _trim_plan(
                input_probe.duration_seconds,
                metadata.actual_pre_roll_seconds,
                self.parameters,
            )
            timeline = _timeline_plan(
                planned_duration,
                metadata.actual_pre_roll_seconds,
                trim_start,
            )
            crop_plan = _crop_plan(
                metadata,
                input_probe,
                self.parameters,
                trim_start_seconds=trim_start,
                output_duration_seconds=planned_duration,
            )
            participant_names = display_names(
                metadata.primary_trigger.participant_ids, self.agent_names
            )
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
                crop_strategy=crop_plan.strategy,
                temporal_framing_strategy=crop_plan.temporal_strategy,
                crop_reason=crop_plan.reason,
                focus_region=metadata.focus_region or metadata.editorial_focus_region,
                crop_plan=crop_plan,
                trim_start_seconds=trim_start,
                timeline=timeline,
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
                build_ass_overlay(generated_text, timeline), encoding="utf-8-sig"
            )
            log = self.processor.render(
                source=source,
                destination=temporary_video,
                overlay_ass=overlay_path,
                trim_start_seconds=trim_start,
                output_duration_seconds=planned_duration,
                crop_plan=crop_plan,
                timeline=timeline,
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
                        f"Composição: {crop_plan.strategy} ({crop_plan.reason})",
                        (
                            "Framing temporal: "
                            f"{crop_plan.temporal_strategy}; evento "
                            f"{crop_plan.event_offset_seconds}, foco "
                            f"{crop_plan.focus_start_seconds}-"
                            f"{crop_plan.focus_end_seconds}s, transição "
                            f"{crop_plan.transition_duration_seconds}s"
                        ),
                        (
                            "Timeline: hook "
                            f"0-{timeline.hook_end_seconds:.3f}s, evento "
                            f"{timeline.event_start_seconds:.3f}s, fechamento "
                            f"{timeline.closing_start_seconds:.3f}s"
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
