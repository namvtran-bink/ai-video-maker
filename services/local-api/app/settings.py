from pathlib import Path
from typing import Optional
from pydantic import BaseModel
import os


class Settings(BaseModel):
    app_name: str = "AI Video Maker Local API"
    data_dir: Path = Path(os.getenv("AI_VIDEO_MAKER_DATA_DIR", "local_data"))
    database_path: Path = data_dir / "ai_video_maker.sqlite"
    outputs_dir: Path = data_dir / "outputs"
    ollama_url: str = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    assistant_model: str = os.getenv("ASSISTANT_MODEL", "qwen3:4b")
    ltx_video_model_dir: Optional[str] = os.getenv("LTX_VIDEO_MODEL_DIR")


settings = Settings()
