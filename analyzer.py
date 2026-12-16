"""
Task A1: Text File Analysis
Adapted from: balapriyac/python-basics (text_word_frequency_analyzer.py)
Source URL: https://github.com/balapriyac/python-basics/blob/main/beginner-friendly-automation-scripts/text_word_frequency_analyzer.py
Modifications:
  - Replaced STOP_WORDS with the coursework Figure 1 stop-word list.
  - Separated into 3 required functions taking filename as input.
  - Added sentence-start word frequency and median/stdev sentence length stats.
  - Added string-based helpers so Task A2-A4 web endpoints can reuse the same logic.
"""

import re
import statistics
from collections import Counter

# ============================================================
# 1. Coursework Figure 1 English Stop Words
# ============================================================

STOP_WORDS = {
        "i", "me", "my", "myself", "we", "our", "ours", "ourselves", "you", "your", "yours", "yourself", "yourselves", "he", "him", "his", "himself", "she", "her", "hers", "herself", "it",
        "its", "itself", "they", "them", "their", "theirs", "themselves", "what", "which", "who", "whom", "this", "that", "these", "those", "am", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "having", "do", "does", "did", "doing", "a", "an", "the", "and", "but", "if", "or", "because", "as", "until", "while", "of", "at", "by", "for", "with", "about",
        "against", "between", "into", "through", "during", "before", "after", "above", "below", "to", "from", "up", "down", "in", "out", "on", "off", "over", "under", "again", "further", "then",
        "once", "here", "there", "when", "where", "why", "how", "all", "any", "both", "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so",
        "than", "too", "very", "s", "t", "can", "will", "just", "don", "should", "now"
                }


# ============================================================
# 2. Common Text Preprocessing
# ============================================================

# Load text files
def load_text(filename: str) -> str:
    """Read a text file while preserving exact filename case."""
    with open(filename, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


# Extract individual words
def extract_words(text: str) -> list[str]:
    """Lowercase text content and extract alphabetic words."""
    return re.findall(r"[a-z]+", text.lower())


# Identify sentence boundaries
def split_sentences(text: str) -> list[str]:
    """Split text into sentences using punctuation."""

    # Protect common abbreviations from sentence splitting
    protected_text = re.sub(
        r"\b(Mr|Mrs|Ms|Dr|Prof|Rev|St|Sr|Jr)\.",
        r"\1<PERIOD>",
        text,
        flags=re.IGNORECASE
    )

    # Split sentences, including those ending with quotation marks
    sentences = re.split(
        r"""(?<=[.!?])\s+|(?<=[.!?]["'”’])\s+""",
        protected_text.strip()
    )

    # Restore abbreviation periods and remove empty sentences
    return [
        s.replace("<PERIOD>", ".").strip()
        for s in sentences
        if s.strip()
    ]



# ============================================================
# 3. Word Frequency Analysis
# ============================================================

# File-based word frequency analysis
def get_top_words(filename: str) -> list[list]:
    """Return the 50 most frequent words in a text file."""
    return top_words_from_text(load_text(filename), top_n=50)


# Text-based word frequency analysis
def top_words_from_text(text: str, top_n: int = 50) -> list[list]:
    """Calculate word frequencies excluding stop words."""

    # Extract words
    words = extract_words(text)

    # Filter out stop words
    meaningful = (w for w in words if w not in STOP_WORDS)

    # Calculate word frequencies
    word_counts = Counter(meaningful)

    # Select and return the most frequent words
    return [
        [word, count]
        for word, count in word_counts.most_common(top_n)
    ]


# ============================================================
# 4. Sentence Start Words
# ============================================================

# File-based sentence-start word analysis
def get_sentence_start_words(filename: str) -> list[list]:
    """Return the 30 most frequent sentence-start words."""
    return sentence_start_words_from_text(
        load_text(filename), top_n=30
    )


# Text-based sentence-start word analysis
def sentence_start_words_from_text(
    text: str, top_n: int = 30
) -> list[list]:
    """Calculate the frequency of sentence-start words."""

    # Initialise the frequency counter
    counts = Counter()

    # Extract and count the first word of each sentence
    for sentence in split_sentences(text):
        first_word = re.search(r"[a-z]+", sentence.lower())

        if first_word:
            counts[first_word.group()] += 1

    # Select and return the most frequent starting words
    return [
        [word, count]
        for word, count in counts.most_common(top_n)
    ]


# ============================================================
# 5. Sentence Length Distribution
# ============================================================

# File-based sentence length analysis
def get_sentence_length_stats(filename: str) -> dict[str, float]:
    """Return sentence length statistics for a text file."""
    return sentence_length_stats_from_text(load_text(filename))


# Text-based sentence length analysis
def sentence_length_stats_from_text(text: str) -> dict[str, float]:
    """Calculate descriptive statistics for sentence lengths."""

    # Calculate sentence lengths in words
    lengths = []

    for sentence in split_sentences(text):
        length = len(extract_words(sentence))

        if length > 0:
            lengths.append(length)

    # Handle input containing no valid sentences
    if not lengths:
        return {
            "mean": 0.0,
            "median": 0.0,
            "stdev": 0.0
        }

    # Calculate and return descriptive statistics
    return {
        "mean": round(statistics.mean(lengths), 2),
        "median": round(statistics.median(lengths), 2),
        "stdev": round(statistics.pstdev(lengths), 2)
    }



# ============================================================
# 6. Web Service Integration
# ============================================================

# Execute selected text analysis tasks
def analyse_text(
    text: str, tasks: list[str] | None = None
) -> dict:
    """Perform selected analysis tasks for web services."""

    # Define available analysis tasks
    valid_tasks = [
        "word_freq",
        "sentence_start",
        "sentence_length"
    ]

    # Select all tasks by default
    if tasks is None:
        tasks = valid_tasks

    # Validate input text and selected tasks
    if not isinstance(text, str):
        raise ValueError("Text must be a string.")

    # Reject invalid task types and explicitly empty task selections.
    # At least one analysis task must be selected.
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("Select at least one analysis task.")

    if any(task not in valid_tasks for task in tasks):
        raise ValueError("Invalid analysis task selected.")

    # Execute selected analysis tasks
    result = {}

    if "word_freq" in tasks:
        result["word_freq"] = top_words_from_text(text)

    if "sentence_start" in tasks:
        result["sentence_start"] = sentence_start_words_from_text(text)

    if "sentence_length" in tasks:
        result["sentence_length"] = sentence_length_stats_from_text(text)

    return result