# AI Video Maker

Local-first AI video maker scaffold for a MacBook M2 16GB workflow.

The project has two local AI roles:

- **AI Assistant:** Ollama-backed prompt, brief, and storyboard assistant. Defaults to `qwen3:4b`.
- **AI Executor:** local render queue designed for LTX-Video. The current scaffold includes capability checks and a placeholder renderer so the full app flow works before heavy model setup.

## Structure

- `apps/mobile`: Expo React Native app for mobile and web.
- `apps/desktop`: Tauri wrapper shell for desktop packaging later.
- `services/local-api`: FastAPI local backend with SQLite, Ollama integration, and render jobs.

## Local Setup

Install Python dependencies:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r services/local-api/requirements.txt
```

Install frontend dependencies:

```sh
cd apps/mobile
npm install
```

Optional local model setup:

```sh
ollama pull qwen3:4b
```

Optional video tooling:

```sh
brew install ffmpeg
```

## Run

Start the local API:

```sh
npm run api
```

Start the web/mobile app:

```sh
npm run web
```

The API runs on `http://127.0.0.1:8787`.

## Notes

- If Ollama is not running, the assistant falls back to deterministic local templates.
- If FFmpeg or LTX-Video is not installed, render jobs produce a placeholder artifact so the queue, project flow, and UI can still be tested.
- Set `LTX_VIDEO_MODEL_DIR` when wiring the real LTX-Video worker.
