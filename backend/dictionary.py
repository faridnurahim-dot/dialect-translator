"""
dictionary.py - Looks up Kelantanese <-> standard Malay words and phrases.

How it works:
1. Load data/kelantan.json once when the server starts.
2. Build two lookup tables from the same file:
      dialect -> standard   (for "kel_to_std")
      standard -> dialect   (for "std_to_kel")
3. For a sentence: lowercase it, remove punctuation, then scan left to right.
   At each position try the longest phrase first (4 words, then 3, 2, 1).
4. If a single word has no exact match, try fuzzy matching (rapidfuzz),
   so spelling variants like "gapa" can still match "gapo".
"""

import json
import re
from pathlib import Path

from rapidfuzz import fuzz, process

DATA_FILE = Path(__file__).parent / "data" / "kelantan.json"

MAX_PHRASE_WORDS = 4   # longest phrase we try to match
FUZZY_MIN_SCORE = 85   # 0-100. Higher = stricter fuzzy matching. 75 caused
                       # false matches like "Kota" -> "kotor" (dirty)
FUZZY_MIN_LENGTH = 4   # don't fuzzy match very short words (too many wrong hits)

DIRECTIONS = ("kel_to_std", "std_to_kel")


def normalize(text: str) -> str:
    """Lowercase, remove punctuation, and collapse extra spaces."""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class Dictionary:
    def __init__(self, data_file: Path = DATA_FILE):
        with open(data_file, encoding="utf-8") as f:
            self.entries = json.load(f)

        # Each table maps a normalized key -> {"target": str, "alt": [...], "verified": bool}
        self.tables = {"kel_to_std": {}, "std_to_kel": {}}

        for entry in self.entries:
            dialect = normalize(entry["dialect"])
            standard = normalize(entry["standard"])
            verified = entry.get("verified", False)

            # Dialect -> standard
            self.tables["kel_to_std"][dialect] = {
                "target": standard,
                "alt": entry.get("alt", []),
                "verified": verified,
            }

            # Standard -> dialect. Several dialect words can share one standard word
            # (e.g. "ambo" and "kawe" both mean "saya"). The FIRST one in the file
            # becomes the default; the rest become alternatives.
            reverse = self.tables["std_to_kel"]
            if standard not in reverse:
                reverse[standard] = {"target": dialect, "alt": [], "verified": verified}
            elif dialect != reverse[standard]["target"]:
                reverse[standard]["alt"].append(dialect)

        # Single-word keys, used for fuzzy matching
        self.single_words = {
            direction: [k for k in table if " " not in k]
            for direction, table in self.tables.items()
        }

    def analyze(self, text: str, direction: str) -> list[dict]:
        """
        Split the text into segments. Each segment is either a dictionary match
        or an unknown word. Example result for "gapa kaba":
            [{"source": "gapa", "target": "apa", "match": "fuzzy", "score": 75.0, ...},
             {"source": "kaba", "target": None, "match": "none"}]
        """
        if direction not in DIRECTIONS:
            raise ValueError(f"direction must be one of {DIRECTIONS}")

        table = self.tables[direction]
        words = normalize(text).split()
        segments = []
        i = 0

        while i < len(words):
            found = False

            # 1) Exact match, longest phrase first
            for size in range(min(MAX_PHRASE_WORDS, len(words) - i), 0, -1):
                chunk = " ".join(words[i : i + size])
                if chunk in table:
                    info = table[chunk]
                    segments.append({
                        "source": chunk,
                        "target": info["target"],
                        "alt": info["alt"],
                        "match": "exact",
                        "score": 100.0,
                        "verified": info["verified"],
                    })
                    i += size
                    found = True
                    break
            if found:
                continue

            # 2) Fuzzy match for a single word
            word = words[i]
            # Proper nouns (capitalized in the original text) must never be
            # fuzzy-matched: "Kota Bharu" is a place, not "kotor bawah"
            is_proper = any(
                original_word[:1].isupper()
                for original_word in re.findall(r"\S+", text)
                if original_word.lower() == word
            )
            if len(word) >= FUZZY_MIN_LENGTH and not is_proper:
                best = process.extractOne(
                    word,
                    self.single_words[direction],
                    scorer=fuzz.ratio,
                    score_cutoff=FUZZY_MIN_SCORE,
                )
                if best:
                    key, score, _ = best
                    info = table[key]
                    segments.append({
                        "source": word,
                        "matched_key": key,
                        "target": info["target"],
                        "alt": info["alt"],
                        "match": "fuzzy",
                        "score": round(score, 1),
                        "verified": info["verified"],
                    })
                    i += 1
                    continue

            # 3) No match: keep the word as it is
            segments.append({"source": word, "target": None, "match": "none"})
            i += 1

        return segments

    def find_matches(self, text: str, direction: str) -> list[dict]:
        """Only the segments that matched something (used as the AI glossary)."""
        return [s for s in self.analyze(text, direction) if s["match"] != "none"]

    def word_by_word(self, text: str, direction: str) -> tuple[str, list[str]]:
        """
        Fallback translation: replace each matched word/phrase, keep the rest.
        Returns (translation, list_of_unknown_words).
        """
        segments = self.analyze(text, direction)
        output = [s["target"] if s["target"] else s["source"] for s in segments]
        unknown = [s["source"] for s in segments if s["match"] == "none"]
        return " ".join(output), unknown


# One shared instance, created when the module is first imported
dictionary = Dictionary()
