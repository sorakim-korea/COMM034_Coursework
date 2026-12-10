import sys
from pathlib import Path
from analyzer import get_top_words, get_sentence_start_words, get_sentence_length_stats

# Default folder containing sample text files (can be overridden via CLI argument)
DEFAULT_SAMPLE_DIR = Path(
    r"C:\Users\shezv\OneDrive - University of Surrey\Comm034_Coursework\SampleTexts"
)


def analyse_folder(folder_path: Path) -> None:
    if not folder_path.exists() or not folder_path.is_dir():
        print(f"[Error] Folder not found: {folder_path}")
        print("Please verify the path or pass a valid folder path as a CLI argument.")
        return

    txt_files = sorted(folder_path.rglob("*.txt"))
    if not txt_files:
        print(f"[Info] No .txt files found in: {folder_path}")
        return

    print(f"Analysing {len(txt_files)} .txt file(s) in: {folder_path}\n")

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
    target_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SAMPLE_DIR
    analyse_folder(target_dir)
