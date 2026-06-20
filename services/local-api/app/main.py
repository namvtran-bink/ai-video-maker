from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import database
from .assistant import OllamaAssistant
from .executor import executor, start_worker
from .models import (
    ClarifyResponse,
    CreativeBrief,
    IdeaRequest,
    Project,
    ProjectCreate,
    RenderJob,
    RenderSceneRequest,
    Storyboard,
    StoryboardScene,
)
from .settings import settings

app = FastAPI(title=settings.app_name)
assistant = OllamaAssistant()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    database.init_db()
    start_worker()


@app.get("/health")
def health() -> dict:
    return {"ok": True, "app": settings.app_name}


@app.get("/capabilities")
def capabilities() -> dict:
    return {
        "assistant": {
            "provider": "ollama-with-template-fallback",
            "model": settings.assistant_model,
            "ollama_url": settings.ollama_url,
        },
        "executor": executor.check_availability(),
    }


@app.post("/assistant/clarify", response_model=ClarifyResponse)
def clarify_idea(request: IdeaRequest) -> ClarifyResponse:
    return assistant.clarify_idea(request)


@app.post("/assistant/brief", response_model=CreativeBrief)
def create_brief(request: IdeaRequest) -> CreativeBrief:
    return assistant.create_brief(request)


@app.post("/assistant/storyboard", response_model=Storyboard)
def create_storyboard(brief: CreativeBrief) -> Storyboard:
    return assistant.create_storyboard(brief)


@app.post("/assistant/rewrite-scene", response_model=StoryboardScene)
def rewrite_scene(payload: dict) -> StoryboardScene:
    scene = StoryboardScene(**payload["scene"])
    return assistant.rewrite_scene_prompt(scene, payload.get("direction", "make it clearer"))


@app.post("/projects", response_model=Project)
def create_project(payload: ProjectCreate) -> Project:
    return database.create_project(payload)


@app.get("/projects", response_model=list[Project])
def list_projects() -> list[Project]:
    return database.list_projects()


@app.get("/projects/{project_id}", response_model=Project)
def get_project(project_id: str) -> Project:
    try:
        return database.get_project(project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")


@app.post("/projects/{project_id}/brief", response_model=Project)
def save_brief(project_id: str, brief: CreativeBrief) -> Project:
    try:
        return database.update_project_json(project_id, "brief_json", brief.model_dump())
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")


@app.post("/projects/{project_id}/storyboard", response_model=Project)
def save_storyboard(project_id: str, storyboard: Storyboard) -> Project:
    try:
        return database.update_project_json(project_id, "storyboard_json", storyboard.model_dump())
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")


@app.post("/render/estimate")
def estimate_render(request: RenderSceneRequest) -> dict:
    return executor.estimate_render_cost(request)


@app.post("/render/scene", response_model=RenderJob)
def render_scene(request: RenderSceneRequest) -> RenderJob:
    return executor.render_scene(request)


@app.get("/render/jobs/{job_id}", response_model=RenderJob)
def get_render_job(job_id: str) -> RenderJob:
    try:
        return executor.get_job_status(job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Render job not found")


@app.post("/render/jobs/{job_id}/cancel", response_model=RenderJob)
def cancel_render_job(job_id: str) -> RenderJob:
    try:
        return executor.cancel_job(job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Render job not found")
