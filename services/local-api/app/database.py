import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Union
from uuid import uuid4

from .models import Project, ProjectCreate, RenderJob, RenderStatus
from .settings import settings


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.outputs_dir.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                idea TEXT NOT NULL,
                platform TEXT NOT NULL,
                aspect_ratio TEXT NOT NULL,
                duration_seconds INTEGER NOT NULL,
                brief_json TEXT,
                storyboard_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS render_jobs (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                scene_id TEXT NOT NULL,
                status TEXT NOT NULL,
                model TEXT NOT NULL,
                settings_json TEXT NOT NULL,
                output_path TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        db.commit()


@contextmanager
def connect():
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(settings.database_path)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def row_to_project(row: sqlite3.Row) -> Project:
    return Project(
        id=row["id"],
        idea=row["idea"],
        platform=row["platform"],
        aspect_ratio=row["aspect_ratio"],
        duration_seconds=row["duration_seconds"],
        brief=json.loads(row["brief_json"]) if row["brief_json"] else None,
        storyboard=json.loads(row["storyboard_json"]) if row["storyboard_json"] else None,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def row_to_job(row: sqlite3.Row) -> RenderJob:
    return RenderJob(
        id=row["id"],
        project_id=row["project_id"],
        scene_id=row["scene_id"],
        status=RenderStatus(row["status"]),
        model=row["model"],
        settings=json.loads(row["settings_json"]),
        output_path=row["output_path"],
        error=row["error"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def create_project(payload: ProjectCreate) -> Project:
    project_id = str(uuid4())
    now = utc_now()
    with connect() as db:
        db.execute(
            """
            INSERT INTO projects (id, idea, platform, aspect_ratio, duration_seconds, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                payload.idea,
                payload.platform,
                payload.aspect_ratio,
                payload.duration_seconds,
                now,
                now,
            ),
        )
        db.commit()
    return get_project(project_id)


def list_projects() -> list[Project]:
    with connect() as db:
        rows = db.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [row_to_project(row) for row in rows]


def get_project(project_id: str) -> Project:
    with connect() as db:
        row = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise KeyError(project_id)
        return row_to_project(row)


def update_project_json(project_id: str, field: str, value: Dict[str, Any]) -> Project:
    if field not in {"brief_json", "storyboard_json"}:
        raise ValueError(f"Unsupported JSON field: {field}")
    now = utc_now()
    with connect() as db:
        db.execute(
            f"UPDATE projects SET {field} = ?, updated_at = ? WHERE id = ?",
            (json.dumps(value), now, project_id),
        )
        db.commit()
    return get_project(project_id)


def create_render_job(project_id: str, scene_id: str, model: str, job_settings: Dict[str, Any]) -> RenderJob:
    job_id = str(uuid4())
    now = utc_now()
    with connect() as db:
        db.execute(
            """
            INSERT INTO render_jobs
            (id, project_id, scene_id, status, model, settings_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                project_id,
                scene_id,
                RenderStatus.queued.value,
                model,
                json.dumps(job_settings),
                now,
                now,
            ),
        )
        db.commit()
    return get_render_job(job_id)


def get_render_job(job_id: str) -> RenderJob:
    with connect() as db:
        row = db.execute("SELECT * FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(job_id)
        return row_to_job(row)


def update_render_job(
    job_id: str,
    status: RenderStatus,
    output_path: Optional[Union[str, Path]] = None,
    error: Optional[str] = None,
) -> RenderJob:
    now = utc_now()
    with connect() as db:
        db.execute(
            """
            UPDATE render_jobs
            SET status = ?, output_path = COALESCE(?, output_path), error = ?, updated_at = ?
            WHERE id = ?
            """,
            (status.value, str(output_path) if output_path else None, error, now, job_id),
        )
        db.commit()
    return get_render_job(job_id)
