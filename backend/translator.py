"""
translator.py - Combines the dictionary and the AI.

Steps:
1. Find dictionary matches in the input.
2. Ask the AI to translate, giving it the matches as a glossary.
3. If the AI is not set up or fails, replace words one by one from the dictionary.
"""

from dictionary import dictionary
from llm import reconstruct_speech, translate_with_llm


def _glossary() -> str:
    """Standard -> dialect lines used to guide the speech reconstruction."""
    lines = []
    for std, info in dictionary.tables["std_to_kel"].items():
        line = f"- {std} = {info['target']}"
        if info["alt"]:
            line += f" (also: {', '.join(info['alt'])})"
        lines.append(line)
    return "\n".join(lines)


def speech_normalize(text: str) -> str:
    """
    Mic input arrives here. Two cases:
    - AI STT transcript: already in Kelantanese spelling (stt.py biases the
      model to our dictionary), so just fix any stray standard spellings
      via the phonetic map and skip the extra AI round-trip.
    - Web Speech fallback transcript: standard-Malay spelling with often
      wrong words; ask the AI to reconstruct the Kelantanese sentence,
      falling back to the reverse dictionary mapping if the AI is down.
    """
    from stt import phonetic_to_kelantanese

    normalized = phonetic_to_kelantanese(text)
    matches = dictionary.find_matches(normalized, "kel_to_std")
    unknown = [s for s in normalized.lower().split() if s.strip(".,!?")]
    known = {m["source"] for m in matches}
    unknown_words = [w for w in unknown if w not in known]
    # Mostly dialect already: no need for the reconstruction round-trip
    if matches and len(unknown_words) <= max(1, len(unknown) // 3):
        return normalized

    reconstructed = reconstruct_speech(text, _glossary())
    if reconstructed:
        return reconstructed
    segments = dictionary.analyze(text, "std_to_kel")
    output = [s["target"] if s["target"] else s["source"] for s in segments]
    return " ".join(output)


def translate(text: str, direction: str, speech: bool = False) -> dict:
    if speech and direction == "kel_to_std":
        text = speech_normalize(text)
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
