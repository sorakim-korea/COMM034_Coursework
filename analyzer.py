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

# Coursework Figure 1 English Stop Words
STOP_WORDS = {
        "i", "me", "my", "myself", "we", "our", "ours", "ourselves", "you", "your", "yours",
        "yourself", "yourselves", "he", "him", "his", "himself", "she", "her", "hers", "herself", "it",
        "its", "itself", "they", "them", "their", "theirs", "themselves", "what", "which", "who",
        "whom", "this", "that", "these", "those", "am", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "having", "do", "does", "did", "doing", "a", "an", "the", "and",
        "but", "if", "or", "because", "as", "until", "while", "of", "at", "by", "for", "with", "about",
        "against", "between", "into", "through", "during", "before", "after", "above", "below", "to",
        "from", "up", "down", "in", "out", "on", "off", "over", "under", "again", "further", "then",
        "once", "here", "there", "when", "where", "why", "how", "all", "any", "both", "each", "few",
        "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so",
        "than", "too", "very", "s", "t", "can", "will", "just", "don", "should", "now"
}




def load_text(filename: str) -> str:
    """Read a text file while preserving exact filename case."""
    with open(filename, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def split_sentences(text: str) -> list[str]:
    """Split text into sentences at ., !, or ? followed by whitespace."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s for s in sentences if s.strip()]


def extract_words(text: str) -> list[str]:
    """Lowercase text content and extract alphabetic words."""
    return re.findall(r"[a-z]+", text.lower())


# --- String-based helpers (reused by Task A1 file functions & Task A2-A4 API) ---

def top_words_from_text(text: str, top_n: int = 50) -> list[list]:
    words = extract_words(text)
    meaningful = [w for w in words if w not in STOP_WORDS]
    return [[word, count] for word, count in Counter(meaningful).most_common(top_n)]


def sentence_start_words_from_text(text: str, top_n: int = 30) -> list[list]:
    starts = []
    for sentence in split_sentences(text):
        words = extract_words(sentence)
        if words:
            starts.append(words[0])
    return [[word, count] for word, count in Counter(starts).most_common(top_n)]


def sentence_length_stats_from_text(text: str) -> dict[str, float]:
    lengths = [len(extract_words(s)) for s in split_sentences(text)]
    lengths = [length for length in lengths if length > 0]
    if not lengths:
        return {"mean": 0.0, "median": 0.0, "stdev": 0.0}
    return {
        "mean": round(statistics.mean(lengths), 2),
        "median": round(statistics.median(lengths), 2),
        "stdev": round(statistics.stdev(lengths), 2) if len(lengths) > 1 else 0.0,
    }


# --- Required Task A1 functions (take filename as input) ---

def get_top_words(filename: str):
    """1) Top 50 most frequent words excluding stop words."""
    return top_words_from_text(load_text(filename), top_n=50)


def get_sentence_start_words(filename: str):
    """2) Top 30 most frequent sentence-starting words."""
    return sentence_start_words_from_text(load_text(filename), top_n=30)


def get_sentence_length_stats(filename: str):
    """3) Mean, median, and standard deviation of sentence lengths (in words)."""
    return sentence_length_stats_from_text(load_text(filename))


def analyse_text(text: str, tasks: list[str] | None = None) -> dict:
    """Run selected analysis tasks on raw text string (for Task A2-A4)."""
    if not tasks:
        tasks = ["word_freq", "sentence_start", "sentence_length"]
    result = {}
    if "word_freq" in tasks:
        result["word_freq"] = top_words_from_text(text)
    if "sentence_start" in tasks:
        result["sentence_start"] = sentence_start_words_from_text(text)
    if "sentence_length" in tasks:
        result["sentence_length"] = sentence_length_stats_from_text(text)
    return result


def analyse_text_string(text, tasks):
result = {}
words = extract_words(text)
sentences = split_sentences(text)
if "word_freq" in tasks:
result["word_freq"] = Counter([w for w in words if w not in STOP_WORDS]).most_common(50)
if "sentence_start" in tasks:
starts = [extract_words(s)[0] for s in sentences if extract_words(s)]
result["sentence_start"] = Counter(starts).most_common(30)
if "sentence_length" in tasks:
lengths = [len(extract_words(s)) for s in sentences]
lengths = [n for n in lengths if n > 0]
result["sentence_length"] = {
"mean": round(statistics.mean(lengths), 2) if lengths else 0.0,
"median": round(statistics.median(lengths), 2) if lengths else 0.0,
"stdev": round(statistics.stdev(lengths), 2) if len(lengths) > 1 else 0.0,
}
return result