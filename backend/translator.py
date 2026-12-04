"""
translator.py - Combines the dictionary and the AI.

Steps:
1. Find dictionary matches in the input.
2. Ask the AI to translate, giving it the matches as a glossary.
3. If the AI is not set up or fails, replace words one by one from the dictionary.
"""

from dictionary import dictionary
from llm import translate_with_llm


def translate(text: str, direction: str) -> dict:
    matches = dictionary.find_matches(text, direction)

    ai_result = translate_with_llm(text, direction, matches)
    if ai_result is not None:
        return {
            "translation": ai_result["translation"],
            "matches": matches,
            "uncertain": ai_result["uncertain_words"],
            "source": "ai",
        }

    translation, unknown = dictionary.word_by_word(text, direction)
    # Fuzzy matches are guesses, so mark them as uncertain too
    fuzzy = [m["source"] for m in matches if m["match"] == "fuzzy"]
    return {
        "translation": translation,
        "matches": matches,
        "uncertain": unknown + fuzzy,
        "source": "dictionary",
    }
