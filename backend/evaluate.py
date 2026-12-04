"""
evaluate.py - Runs every sentence in data/test_set.json through the translator
and counts how many come out exactly right.

Run (inside backend, venv active):
    python evaluate.py
"""

import json
from pathlib import Path

from dictionary import normalize
from translator import translate

TEST_FILE = Path(__file__).parent / "data" / "test_set.json"


def main():
    with open(TEST_FILE, encoding="utf-8") as f:
        tests = json.load(f)

    correct = 0
    for t in tests:
        result = translate(t["kelantan"], "kel_to_std")
        ok = normalize(result["translation"]) == normalize(t["standard"])
        correct += ok
        mark = "OK  " if ok else "FAIL"
        print(f"[{mark}] {t['kelantan']}")
        if not ok:
            print(f"       expected: {t['standard']}")
            print(f"       got:      {result['translation']}  (via {result['source']})")

    print(f"\n{correct}/{len(tests)} correct")


if __name__ == "__main__":
    main()
