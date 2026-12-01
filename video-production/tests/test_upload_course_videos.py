import unittest
from upload_course_videos import build_object_path


class UploadPathTests(unittest.TestCase):
    def test_review_upload_is_under_admin_only_prefix(self):
        self.assertEqual(build_object_path("lesson-01.mp4", True), "review/lesson-01.mp4")

    def test_approved_upload_is_in_student_course_root(self):
        self.assertEqual(build_object_path("lesson-11.mp4", False), "lesson-11.mp4")


if __name__ == "__main__":
    unittest.main()
