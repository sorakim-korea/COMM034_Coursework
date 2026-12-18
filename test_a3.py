
"""
Task A3: Automated Functional Testing
Validate multi-file processing and web interface functionality.
"""

import io
import unittest
from unittest.mock import patch

from app import app, process_single_file


# ============================================================
# 1. Test Configuration
# ============================================================

class TestA3(unittest.TestCase):

    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

        # Use local analysis instead of external Cloud Run requests.
        worker_patch = patch("app.WORKER_URL", "")
        worker_patch.start()
        self.addCleanup(worker_patch.stop)

        self.tasks = [
            "word_freq",
            "sentence_start",
            "sentence_length"
        ]

    def create_test_files(self):
        return [
            (io.BytesIO(b"Cloud computing is useful. Cloud services scale."),
             "sample1.txt"),

            (io.BytesIO(b"Python supports text analysis. Python is popular."),
             "sample2.txt"),

            (io.BytesIO(b"Parallel processing handles multiple tasks."),
             "sample3.txt")
        ]

    def submit_files(self, mode, tasks):
        return self.client.post(
            "/",
            data={
                "files": self.create_test_files(),
                "tasks": tasks,
                "mode": mode
            },
            content_type="multipart/form-data"
        )


    # ========================================================
    # 2. Web Interface Testing
    # ========================================================

    def test_01_upload_page(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Text Analysis Service", response.data)


    # ========================================================
    # 3. Multi-file Processing Testing
    # ========================================================

    def test_02_parallel_processing(self):
        response = self.submit_files("parallel", self.tasks)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Parallel", response.data)

        for filename in ["sample1.txt", "sample2.txt", "sample3.txt"]:
            self.assertIn(filename.encode(), response.data)

        self.assertIn(b"Word Frequency Analysis", response.data)
        self.assertIn(b"Sentence Start Words", response.data)
        self.assertIn(b"Sentence Length Statistics", response.data)

    def test_03_sequential_processing(self):
        response = self.submit_files("sequential", self.tasks)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Sequential", response.data)

        for filename in ["sample1.txt", "sample2.txt", "sample3.txt"]:
            self.assertIn(filename.encode(), response.data)


    # ========================================================
    # 4. Analysis Selection Testing
    # ========================================================

    def test_04_selected_analysis_only(self):
        response = self.submit_files("parallel", ["word_freq"])

        self.assertEqual(response.status_code, 200)

        # Verify that the selected analysis is displayed.
        self.assertIn(
            b"<h3>Word Frequency Analysis</h3>",
            response.data
        )

        # Verify that unselected analyses are not displayed.
        self.assertNotIn(
            b"<h3>Sentence Start Words</h3>",
            response.data
        )

        self.assertNotIn(
            b"<h3>Sentence Length Statistics</h3>",
            response.data
        )


    # ========================================================
    # 5. Input Validation Testing
    # ========================================================

    def test_05_no_files(self):
        response = self.client.post(
            "/",
            data={
                "tasks": self.tasks,
                "mode": "parallel"
            },
            content_type="multipart/form-data"
        )

        self.assertIn(
            b"Please select at least one .txt file.",
            response.data
        )

    def test_06_no_analysis_selected(self):
        response = self.submit_files("parallel", [])

        self.assertIn(
            b"Please select at least one analysis task.",
            response.data
        )

    def test_07_invalid_file_extension(self):
        response = self.client.post(
            "/",
            data={
                "files": (io.BytesIO(b"Invalid file"), "sample.csv"),
                "tasks": self.tasks,
                "mode": "parallel"
            },
            content_type="multipart/form-data"
        )

        self.assertIn(
            b"Only .txt files are supported.",
            response.data
        )


    # ========================================================
    # 6. Result Consistency Testing
    # ========================================================

    def test_08_result_consistency(self):

        from concurrent.futures import ThreadPoolExecutor

        files = [
            (filename, content.getvalue())
            for content, filename in self.create_test_files()
        ]

        # Execute sequential analysis.
        sequential_results = [
            process_single_file(item, self.tasks)
            for item in files
        ]

        # Execute parallel analysis.
        with ThreadPoolExecutor(max_workers=5) as executor:
            parallel_results = list(
                executor.map(
                    lambda item: process_single_file(item, self.tasks),
                    files
                )
            )

        # Compare analysis results, excluding execution time.
        for sequential, parallel in zip(
            sequential_results, parallel_results
        ):
            self.assertEqual(
                sequential["filename"],
                parallel["filename"]
            )

            self.assertEqual(
                sequential["result"],
                parallel["result"]
            )


    # ========================================================
    # 7. A2 API Regression Testing
    # ========================================================

    def test_09_existing_a2_endpoint(self):
        response = self.client.post(
            "/analyse",
            json={
                "text": "Cloud computing. Cloud services.",
                "tasks": self.tasks
            }
        )

        self.assertEqual(response.status_code, 200)

        result = response.get_json()

        for task in self.tasks:
            self.assertIn(task, result)


# ============================================================
# 8. Test Execution
# ============================================================

if __name__ == "__main__":
    unittest.main(verbosity=2)
