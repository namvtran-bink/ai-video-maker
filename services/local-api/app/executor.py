import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import database
from .models import RenderJob, RenderSceneRequest, RenderStatus
from .settings import settings


class VideoExecutor:
    def check_availability(self) -> dict:
        ffmpeg_path = shutil.which("ffmpeg")
        return {
            "ffmpeg": bool(ffmpeg_path),
            "ffmpeg_path": ffmpeg_path,
            "ltx_video_model_dir": settings.ltx_video_model_dir,
            "ltx_video_ready": bool(settings.ltx_video_model_dir and Path(settings.ltx_video_model_dir).exists()),
            "mode": "ltx-video" if settings.ltx_video_model_dir else "placeholder",
        }

    def estimate_render_cost(self, request: RenderSceneRequest) -> dict:
        seconds = request.settings.duration_seconds
        width = request.settings.width
        multiplier = {"fast_preview": 1.0, "balanced": 1.7, "better_quality": 2.6}[request.settings.mode.value]
        estimated_seconds = int(max(8, seconds * (width / 256) * 10 * multiplier))
        return {
            "estimated_runtime_seconds": estimated_seconds,
            "memory_profile": "M2 16GB friendly" if width <= 576 else "higher memory pressure",
            "local_only": True,
        }

    def render_scene(self, request: RenderSceneRequest) -> RenderJob:
        job = database.create_render_job(
            project_id=request.project_id,
            scene_id=request.scene.id,
            model=request.settings.model,
            job_settings=request.settings.model_dump(),
        )
        render_queue.put((job.id, request))
        return job

    def cancel_job(self, job_id: str) -> RenderJob:
        return database.update_render_job(job_id, RenderStatus.cancelled, error="Cancelled by user")

    def get_job_status(self, job_id: str) -> RenderJob:
        return database.get_render_job(job_id)


render_queue: queue.Queue[tuple[str, RenderSceneRequest]] = queue.Queue()
executor = VideoExecutor()


def start_worker() -> None:
    thread = threading.Thread(target=_worker_loop, name="local-video-render-worker", daemon=True)
    thread.start()


def _worker_loop() -> None:
    while True:
        job_id, request = render_queue.get()
        try:
            current = database.get_render_job(job_id)
            if current.status == RenderStatus.cancelled:
                continue
            database.update_render_job(job_id, RenderStatus.running)
            output_path = _render_placeholder_or_ffmpeg(job_id, request)
            current = database.get_render_job(job_id)
            if current.status != RenderStatus.cancelled:
                database.update_render_job(job_id, RenderStatus.completed, output_path=output_path)
        except Exception as exc:
            database.update_render_job(job_id, RenderStatus.failed, error=str(exc))
        finally:
            render_queue.task_done()


def _render_placeholder_or_ffmpeg(job_id: str, request: RenderSceneRequest) -> Path:
    settings.outputs_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        output_path = settings.outputs_dir / f"{job_id}.mp4"
        width = request.settings.width
        height = int(width * 16 / 9) if request.scene else 1024
        duration = request.settings.duration_seconds
        command = [
            ffmpeg_path,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size={width}x{height}:rate=24:duration={duration}",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
        subprocess.run(command, check=True, capture_output=True)
        return output_path

    output_path = settings.outputs_dir / f"{job_id}.txt"
    output_path.write_text(
        "\n".join(
            [
                "Placeholder local render artifact",
                f"Project: {request.project_id}",
                f"Scene: {request.scene.id}",
                f"Prompt: {request.scene.visual_prompt}",
                "Install FFmpeg and configure LTX_VIDEO_MODEL_DIR to enable real local video rendering.",
            ]
        ),
        encoding="utf-8",
    )
    time.sleep(1)
    return output_path
