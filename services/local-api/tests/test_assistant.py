import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.assistant import TemplateAssistant
from app.models import IdeaRequest


class TemplateAssistantTest(unittest.TestCase):
    def test_creates_structured_brief_and_storyboard(self):
        assistant = TemplateAssistant()
        request = IdeaRequest(idea="A cozy coffee shop launch video", duration_seconds=3)

        brief = assistant.create_brief(request)
        storyboard = assistant.create_storyboard(brief)

        self.assertEqual(brief.duration_seconds, 3)
        self.assertGreaterEqual(len(storyboard.scenes), 3)
        self.assertTrue(storyboard.scenes[0].visual_prompt)


if __name__ == "__main__":
    unittest.main()
