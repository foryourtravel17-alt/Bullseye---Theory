import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from render_course_videos import DEFAULT_MANIFEST, validate_manifest


class CourseVideoManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))

    def test_exactly_eleven_unique_lessons(self):
        lessons = self.data["lessons"]
        self.assertEqual(len(lessons), 11)
        self.assertEqual(len({lesson["id"] for lesson in lessons}), 11)
        self.assertEqual([lesson["number"] for lesson in lessons], list(range(1, 12)))

    def test_every_lesson_has_complete_scene_narration(self):
        for lesson in self.data["lessons"]:
            self.assertGreaterEqual(len(lesson["scenes"]), 4)
            for scene in lesson["scenes"]:
                self.assertTrue(scene["title"].strip())
                self.assertGreaterEqual(len(scene["narration"].split()), 20)

    def test_financial_marketing_guardrails(self):
        validate_manifest(self.data)
        for lesson in self.data["lessons"]:
            narration = " ".join(scene["narration"] for scene in lesson["scenes"]).lower()
            self.assertNotIn("guaranteed profit", narration)
            self.assertNotIn("easy money", narration)
            self.assertNotIn("risk-free", narration)

    def test_manifest_covers_full_course_order(self):
        self.assertEqual(
            [lesson["id"] for lesson in self.data["lessons"]],
            [f"lesson-{number:02d}" for number in range(1, 12)],
        )


if __name__ == "__main__":
    unittest.main()
