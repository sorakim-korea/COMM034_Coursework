"""
Task A4: Automated Functional Testing
Validate SHA-256 hashing and Firestore caching behaviour.
"""

import io
import unittest
from unittest.mock import patch

from app import app, process_single_file
from analyzer import analyse_text
from cache import generate_file_hash


# ============================================================
# 1. Test Configuration
# ============================================================

class TestA4(unittest.TestCase):

    def setUp(self):

        app.config["TESTING"] = True
        self.client = app.test_client()

        # Simulate Firestore using an in-memory dictionary
        self.cache = {}

        self.tasks = [
            "word_freq",
            "sentence_start",
            "sentence_length"
        ]

        self.file_bytes = (
            b"Cloud computing is useful. Cloud services scale."
        )

        patches = [
            patch("app.USE_FIRESTORE", True),
            patch(
                "app.get_cached_result",
                side_effect=self.cache.get
            ),
            patch(
                "app.save_cached_result",
                side_effect=self.save_result
            ),
            patch(
                "app.run_worker",
                side_effect=analyse_text
            )
        ]

        self.mocks = []

        for patcher in patches:
            self.mocks.append(patcher.start())
            self.addCleanup(patcher.stop)

        self.worker = self.mocks[3]

    def save_result(self, file_hash, filename, result):
        self.cache.setdefault(file_hash, result)


    # ========================================================
    # 2. Hashing Tests
    # ========================================================

    def test_01_identical_content(self):

        hash1 = generate_file_hash(self.file_bytes)
        hash2 = generate_file_hash(self.file_bytes)

        self.assertEqual(hash1, hash2)
        self.assertEqual(len(hash1), 64)

    def test_02_different_content(self):

        hash1 = generate_file_hash(self.file_bytes)
        hash2 = generate_file_hash(b"Modified content.")

        self.assertNotEqual(hash1, hash2)


    # ========================================================
    # 3. Cache Hit and Miss Tests
    # ========================================================

    def test_03_cache_miss(self):

        result = process_single_file(
            ("sample.txt", self.file_bytes),
            self.tasks
        )

        self.assertEqual(result["cache_status"], "MISS")
        self.assertEqual(len(self.cache), 1)
        self.assertEqual(self.worker.call_count, 1)

    def test_04_cache_hit(self):

        first = process_single_file(
            ("sample.txt", self.file_bytes),
            self.tasks
        )

        second = process_single_file(
            ("sample.txt", self.file_bytes),
            self.tasks
        )

        self.assertEqual(first["cache_status"], "MISS")
        self.assertEqual(second["cache_status"], "HIT")
        self.assertEqual(first["result"], second["result"])
        self.assertEqual(self.worker.call_count, 1)


    # ========================================================
    # 4. Content-based Identification Tests
    # ========================================================

    def test_05_renamed_file(self):

        process_single_file(
            ("original.txt", self.file_bytes),
            self.tasks
        )

        result = process_single_file(
            ("renamed.txt", self.file_bytes),
            self.tasks
        )

        self.assertEqual(result["cache_status"], "HIT")
        self.assertEqual(result["filename"], "renamed.txt")
        self.assertEqual(len(self.cache), 1)
        self.assertEqual(self.worker.call_count, 1)

    def test_06_modified_file(self):

        process_single_file(
            ("sample.txt", self.file_bytes),
            self.tasks
        )

        result = process_single_file(
            ("sample.txt", b"Modified content."),
            self.tasks
        )

        self.assertEqual(result["cache_status"], "MISS")
        self.assertEqual(len(self.cache), 2)
        self.assertEqual(self.worker.call_count, 2)


    # ========================================================
    # 5. Analysis Selection Testing
    # ========================================================

    def test_07_selected_analysis(self):

        first = process_single_file(
            ("sample.txt", self.file_bytes),
            ["word_freq"]
        )

        second = process_single_file(
            ("sample.txt", self.file_bytes),
            ["sentence_length"]
        )

        self.assertEqual(
            list(first["result"]), ["word_freq"]
        )

        self.assertEqual(
            list(second["result"]), ["sentence_length"]
        )

        self.assertEqual(second["cache_status"], "HIT")
        self.assertEqual(self.worker.call_count, 1)


    # ========================================================
    # 6. Parallel Multi-file Testing
    # ========================================================

    def test_08_parallel_duplicate_files(self):

        response = self.client.post(
            "/",
            data={
                "files": [
                    (io.BytesIO(self.file_bytes), "file1.txt"),
                    (io.BytesIO(self.file_bytes), "file2.txt")
                ],
                "tasks": self.tasks,
                "mode": "parallel"
            },
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"CACHE MISS", response.data)
        self.assertIn(b"CACHE HIT", response.data)

        self.assertEqual(len(self.cache), 1)
        self.assertEqual(self.worker.call_count, 1)


    # ========================================================
    # 7. Cache Disabled Testing
    # ========================================================

    def test_09_cache_disabled(self):

        with patch("app.USE_FIRESTORE", False):

            result = process_single_file(
                ("sample.txt", self.file_bytes),
                ["word_freq"]
            )

        self.assertEqual(result["cache_status"], "DISABLED")
        self.assertEqual(len(self.cache), 0)
        self.worker.assert_called_once_with(
            self.file_bytes.decode("utf-8"),
            ["word_freq"]
        )


# ============================================================
# 8. Test Execution
# ============================================================

if __name__ == "__main__":
    unittest.main(verbosity=2)