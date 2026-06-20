from enum import Enum
from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, Field


class RenderStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class RenderMode(str, Enum):
    fast_preview = "fast_preview"
    balanced = "balanced"
    better_quality = "better_quality"


class IdeaRequest(BaseModel):
    idea: str = Field(min_length=3)
    platform: str = "shorts"
    duration_seconds: int = Field(default=3, ge=1, le=5)
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"


class ClarifyResponse(BaseModel):
    questions: list[str]


class CreativeBrief(BaseModel):
    title: str
    goal: str
    audience: str
    mood: str
    visual_style: str
    aspect_ratio: str
    duration_seconds: int
    negative_prompt: str


class StoryboardScene(BaseModel):
    id: str
    order: int
    duration_seconds: int
    visual_prompt: str
    camera: str
    text_overlay: str
    narration: str


class Storyboard(BaseModel):
    scenes: list[StoryboardScene]


class ProjectCreate(BaseModel):
    idea: str = Field(min_length=3)
    platform: str = "shorts"
    aspect_ratio: str = "9:16"
    duration_seconds: int = Field(default=3, ge=1, le=5)


class Project(BaseModel):
    id: str
    idea: str
    platform: str
    aspect_ratio: str
    duration_seconds: int
    brief: Optional[Dict[str, Any]] = None
    storyboard: Optional[Dict[str, Any]] = None
    created_at: str
    updated_at: str


class RenderSettings(BaseModel):
    mode: RenderMode = RenderMode.fast_preview
    width: int = Field(default=576, ge=256, le=768)
    duration_seconds: int = Field(default=3, ge=1, le=5)
    model: str = "ltxv-2b-0.9.8-distilled"


class RenderSceneRequest(BaseModel):
    project_id: str
    scene: StoryboardScene
    settings: RenderSettings = RenderSettings()


class RenderJob(BaseModel):
    id: str
    project_id: str
    scene_id: str
    status: RenderStatus
    model: str
    settings: dict[str, Any]
    output_path: Optional[str] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str
