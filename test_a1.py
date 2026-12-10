
import sys
import unittest
import tempfile
from pathlib import Path

from analyzer import (
    get_top_words,
    get_sentence_start_words,
    get_sentence_length_stats,
    split_sentences,
)

DEFAULT_SAMPLE_DIR = Path(__file__).resolve().parent / "Sample Texts Path"


# Unit tests for Task A1
class TestA1(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.test_file = Path(self.temp_dir.name) / "test.txt"

        self.test_file.write_text(
            "The cloud awakens. "
            "The cloud processes digital manuscripts. "
            "A server quietly counts forgotten words.",
            encoding="utf-8"
        )

    def test_word_frequency(self):
        expected = [
            ["cloud", 2],
            ["awakens", 1],
            ["processes", 1],
            ["digital", 1],
            ["manuscripts", 1],
            ["server", 1],
            ["quietly", 1],
            ["counts", 1],
            ["forgotten", 1],
            ["words", 1],
        ]

        self.assertEqual(
            get_top_words(str(self.test_file)),
            expected
        )

    def test_sentence_start_words(self):
        expected = [
            ["the", 2],
            ["a", 1],
        ]

        self.assertEqual(
            get_sentence_start_words(str(self.test_file)),
            expected
        )

    def test_sentence_length_stats(self):
        expected = {
            "mean": 4.67,
            "median": 5.0,
            "stdev": 1.25,
        }

        self.assertEqual(
            get_sentence_length_stats(str(self.test_file)),
            expected
        )

    def test_empty_file(self):
        self.test_file.write_text("", encoding="utf-8")

        self.assertEqual(
            get_top_words(str(self.test_file)), []
        )

        self.assertEqual(
            get_sentence_start_words(str(self.test_file)), []
        )

        self.assertEqual(
            get_sentence_length_stats(str(self.test_file)),
            {"mean": 0.0, "median": 0.0, "stdev": 0.0}
        )

    def test_single_sentence(self):
        self.test_file.write_text(
            "The cloud awakens.",
            encoding="utf-8"
        )

        self.assertEqual(
            get_sentence_length_stats(str(self.test_file)),
            {"mean": 3.0, "median": 3.0, "stdev": 0.0}
        )

    def test_abbreviations(self):
        text = (
            "Dr. Morgan uploaded a manuscript. "
            "Prof. Taylor reviewed the analysis."
        )

        self.assertEqual(
            split_sentences(text),
            [
                "Dr. Morgan uploaded a manuscript.",
                "Prof. Taylor reviewed the analysis.",
            ]
        )

    def test_quotation_marks(self):
        text = (
            'The engineer announced, "Analysis complete!" '
            "The server returned the results."
        )

        self.assertEqual(
            split_sentences(text),
            [
                'The engineer announced, "Analysis complete!"',
                "The server returned the results.",
            ]
        )

    def test_stop_words(self):
        self.test_file.write_text(
            "This is what we have. "
            "They are here with us.".replace(" us", " them"),
            encoding="utf-8"
        )

        self.assertEqual(
            get_top_words(str(self.test_file)), []
        )

    def test_result_limits(self):
        words = [
            "word" + chr(97 + i // 26) + chr(97 + i % 26)
            for i in range(60)
        ]

        text = ". ".join(words) + "."

        self.test_file.write_text(text, encoding="utf-8")

        self.assertEqual(
            len(get_top_words(str(self.test_file))), 50
        )

        self.assertEqual(
            len(get_sentence_start_words(str(self.test_file))), 30
        )


# Analyse the coursework sample files
def analyse_folder(folder_path: Path) -> None:

    if not folder_path.exists() or not folder_path.is_dir():
        print(f"[Error] Folder not found: {folder_path}")
        return

    txt_files = sorted(folder_path.rglob("*.txt"))

    if not txt_files:
        print(f"[Info] No .txt files found in: {folder_path}")
        return

    print(f"Analysing {len(txt_files)} .txt file(s)\n")

    for file_path in txt_files:

        print("=" * 60)
        print(f"File: {file_path.name}")
        print("=" * 60)

        print("1. Top 50 Words (showing first 10):")
        print(get_top_words(str(file_path))[:10])

        print("\n2. Top 30 Sentence Start Words (showing first 10):")
        print(get_sentence_start_words(str(file_path))[:10])

        print("\n3. Sentence Length Stats (in words):")
        print(get_sentence_length_stats(str(file_path)))

        print()


if __name__ == "__main__":

    if len(sys.argv) > 1 and sys.argv[1] == "--samples":

        target_dir = (
            Path(sys.argv[2])
            if len(sys.argv) > 2
            else DEFAULT_SAMPLE_DIR
        )

        analyse_folder(target_dir)

    else:
        unittest.main(verbosity=2)
