import unittest
from pathlib import Path
from upload_course_videos import build_object_path

ROOT = Path(__file__).resolve().parents[2]
REVIEW_WORKFLOW = ROOT / ".github" / "workflows" / "course-video-review-drafts.yml"


class ReviewWorkflowSafetyTests(unittest.TestCase):
    def test_review_workflow_requires_private_bucket_and_never_publishes(self):
        workflow = REVIEW_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn(".public == false", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("upload_course_videos.py --review dist/course-videos", workflow)
        self.assertIn("COURSE_VIDEOS/review/", workflow)
        self.assertNotIn("upload-artifact", workflow)
        self.assertNotIn("publish_approved=true", workflow)


class UploadPathTests(unittest.TestCase):
    def test_review_upload_is_under_admin_only_prefix(self):
        self.assertEqual(build_object_path("lesson-01.mp4", True), "review/lesson-01.mp4")

    def test_approved_upload_is_in_student_course_root(self):
        self.assertEqual(build_object_path("lesson-11.mp4", False), "lesson-11.mp4")


if __name__ == "__main__":
    unittest.main()
