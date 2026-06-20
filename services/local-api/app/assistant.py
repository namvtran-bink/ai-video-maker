import json
import re
import urllib.error
import urllib.request
from typing import Any, Dict, Optional
from uuid import uuid4

from .models import ClarifyResponse, CreativeBrief, IdeaRequest, Storyboard, StoryboardScene
from .settings import settings


class AssistantProvider:
    def clarify_idea(self, request: IdeaRequest) -> ClarifyResponse:
        raise NotImplementedError

    def create_brief(self, request: IdeaRequest, answers: Optional[Dict[str, str]] = None) -> CreativeBrief:
        raise NotImplementedError

    def create_storyboard(self, brief: CreativeBrief) -> Storyboard:
        raise NotImplementedError

    def rewrite_scene_prompt(self, scene: StoryboardScene, direction: str) -> StoryboardScene:
        raise NotImplementedError


class OllamaAssistant(AssistantProvider):
    def __init__(self, fallback: Optional[AssistantProvider] = None) -> None:
        self.fallback = fallback or TemplateAssistant()

    def clarify_idea(self, request: IdeaRequest) -> ClarifyResponse:
        prompt = (
            "Create 5 short plain-language questions to clarify this AI video idea. "
            "Return JSON only with key questions as an array of strings.\n"
            f"Idea: {request.idea}\nPlatform: {request.platform}\n"
        )
        data = self._generate_json(prompt)
        if isinstance(data, dict) and isinstance(data.get("questions"), list):
            return ClarifyResponse(questions=[str(q) for q in data["questions"]][:6])
        return self.fallback.clarify_idea(request)

    def create_brief(self, request: IdeaRequest, answers: Optional[Dict[str, str]] = None) -> CreativeBrief:
        prompt = (
            "Turn this rough video idea into a concise JSON creative brief. "
            "Return keys: title, goal, audience, mood, visual_style, aspect_ratio, "
            "duration_seconds, negative_prompt.\n"
            f"Idea: {request.idea}\n"
            f"Platform: {request.platform}\nAspect ratio: {request.aspect_ratio}\n"
            f"Duration seconds: {request.duration_seconds}\nAnswers: {answers or {}}\n"
        )
        data = self._generate_json(prompt)
        if isinstance(data, dict):
            try:
                return CreativeBrief(
                    title=str(data.get("title") or "Untitled Video"),
                    goal=str(data.get("goal") or f"Create a clear video about {request.idea}"),
                    audience=str(data.get("audience") or "solo creator audience"),
                    mood=str(data.get("mood") or "clear, energetic, approachable"),
                    visual_style=str(data.get("visual_style") or "cinematic social video"),
                    aspect_ratio=str(data.get("aspect_ratio") or request.aspect_ratio),
                    duration_seconds=int(data.get("duration_seconds") or request.duration_seconds),
                    negative_prompt=str(data.get("negative_prompt") or "blurry, distorted text, extra fingers, low quality"),
                )
            except (TypeError, ValueError):
                pass
        return self.fallback.create_brief(request, answers)

    def create_storyboard(self, brief: CreativeBrief) -> Storyboard:
        prompt = (
            "Create a JSON storyboard for a short AI video. Return key scenes as an array. "
            "Each scene needs order, duration_seconds, visual_prompt, camera, text_overlay, narration.\n"
            f"Brief: {brief.model_dump_json()}\n"
        )
        data = self._generate_json(prompt)
        raw_scenes = data.get("scenes") if isinstance(data, dict) else None
        if isinstance(raw_scenes, list) and raw_scenes:
            scenes: list[StoryboardScene] = []
            for index, scene in enumerate(raw_scenes[:4], start=1):
                if not isinstance(scene, dict):
                    continue
                scenes.append(
                    StoryboardScene(
                        id=str(scene.get("id") or uuid4()),
                        order=int(scene.get("order") or index),
                        duration_seconds=max(1, min(5, int(scene.get("duration_seconds") or 3))),
                        visual_prompt=str(scene.get("visual_prompt") or brief.goal),
                        camera=str(scene.get("camera") or "gentle handheld push-in"),
                        text_overlay=str(scene.get("text_overlay") or brief.title),
                        narration=str(scene.get("narration") or brief.goal),
                    )
                )
            if scenes:
                return Storyboard(scenes=scenes)
        return self.fallback.create_storyboard(brief)

    def rewrite_scene_prompt(self, scene: StoryboardScene, direction: str) -> StoryboardScene:
        prompt = (
            "Rewrite this scene visual prompt using the user's direction. Return JSON with visual_prompt only.\n"
            f"Scene: {scene.model_dump_json()}\nDirection: {direction}\n"
        )
        data = self._generate_json(prompt)
        if isinstance(data, dict) and data.get("visual_prompt"):
            return scene.model_copy(update={"visual_prompt": str(data["visual_prompt"])})
        return self.fallback.rewrite_scene_prompt(scene, direction)

    def _generate_json(self, prompt: str) -> Any:
        body = json.dumps(
            {
                "model": settings.assistant_model,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.4},
            }
        ).encode("utf-8")
        try:
            req = urllib.request.Request(
                f"{settings.ollama_url}/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return parse_json(payload.get("response", ""))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None


class TemplateAssistant(AssistantProvider):
    def clarify_idea(self, request: IdeaRequest) -> ClarifyResponse:
        return ClarifyResponse(
            questions=[
                "Who is the video for?",
                "What should viewers do or feel after watching?",
                "Should the style feel realistic, cinematic, playful, product-focused, or educational?",
                "What subject or object must appear in the first second?",
                "Are there any visuals, words, or moods to avoid?",
            ]
        )

    def create_brief(self, request: IdeaRequest, answers: Optional[Dict[str, str]] = None) -> CreativeBrief:
        idea = request.idea.strip()
        return CreativeBrief(
            title=make_title(idea),
            goal=f"Make the idea easy to understand and visually memorable: {idea}",
            audience=answers.get("audience", "solo creators and social video viewers") if answers else "solo creators and social video viewers",
            mood=answers.get("mood", "clear, warm, energetic") if answers else "clear, warm, energetic",
            visual_style=answers.get("visual_style", "cinematic social video with natural light") if answers else "cinematic social video with natural light",
            aspect_ratio=request.aspect_ratio,
            duration_seconds=request.duration_seconds,
            negative_prompt="blurry, low quality, distorted faces, unreadable text, watermark, extra limbs",
        )

    def create_storyboard(self, brief: CreativeBrief) -> Storyboard:
        per_scene = max(1, min(brief.duration_seconds, 3))
        scenes = [
            StoryboardScene(
                id=str(uuid4()),
                order=1,
                duration_seconds=per_scene,
                visual_prompt=f"Opening hook for {brief.title}. {brief.visual_style}. Show the main subject immediately with clean composition.",
                camera="slow push-in",
                text_overlay=brief.title,
                narration=brief.goal,
            ),
            StoryboardScene(
                id=str(uuid4()),
                order=2,
                duration_seconds=per_scene,
                visual_prompt=f"Show the key benefit for {brief.audience}. Mood: {brief.mood}. Avoid: {brief.negative_prompt}.",
                camera="smooth lateral move",
                text_overlay="Make the idea clear",
                narration=f"Designed for {brief.audience}.",
            ),
            StoryboardScene(
                id=str(uuid4()),
                order=3,
                duration_seconds=per_scene,
                visual_prompt=f"Final memorable moment for {brief.title}, polished and shareable, {brief.visual_style}.",
                camera="gentle pull-back",
                text_overlay="Ready to create",
                narration="End with a simple visual payoff.",
            ),
        ]
        return Storyboard(scenes=scenes)

    def rewrite_scene_prompt(self, scene: StoryboardScene, direction: str) -> StoryboardScene:
        return scene.model_copy(update={"visual_prompt": f"{scene.visual_prompt} Revision direction: {direction.strip()}"})


def make_title(idea: str) -> str:
    words = re.sub(r"\s+", " ", idea).strip().split(" ")
    return " ".join(words[:7]).title() or "Untitled Video"


def parse_json(text: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        return json.loads(match.group(0))
