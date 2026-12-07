"""
llm.py - Sends a sentence + dictionary matches to an AI model and gets a translation.

The AI provider is NOT decided yet, so everything is read from the .env file:
    LLM_API_KEY   - your secret key (never commit this!)
    LLM_BASE_URL  - e.g. https://api.openai.com/v1 or the ILMU Console URL
    LLM_MODEL     - the model name the provider gives you

This file uses the "OpenAI-compatible" chat format (POST {base_url}/chat/completions),
which many providers support. If your provider uses a different format, only the
function `_call_provider` below needs to change.

If the key is missing or the call fails, `translate_with_llm` returns None and the
translator falls back to dictionary-only mode, so the demo never breaks.
"""

import json
import os
import re
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))
# Optional HTTPS proxy relay for providers that geo-block cloud-server IPs
# (e.g. Gemini returning "User location is not supported" from Render).
# Set AI_PROXY_URL in the environment to route all AI traffic through it.
AI_PROXY_URL = os.getenv("AI_PROXY_URL", "").strip() or None


def ai_client() -> httpx.Client:
    """Shared client used for every provider call (STT imports this too)."""
    return httpx.Client(proxy=AI_PROXY_URL, timeout=max(LLM_TIMEOUT, 30))

EXAMPLES_FILE = Path(__file__).parent / "data" / "examples.json"
MAX_EXAMPLES = 10

DIRECTION_TEXT = {
    "kel_to_std": "Kelantanese Malay -> standard Malay (Bahasa Melayu)",
    "std_to_kel": "standard Malay (Bahasa Melayu) -> Kelantanese Malay",
}


def is_configured() -> bool:
    """True only if all three AI settings are filled in .env."""
    return bool(LLM_API_KEY and LLM_BASE_URL and LLM_MODEL)


def _load_examples(direction: str) -> str:
    """Verified example sentence pairs make the AI much better at the dialect."""
    try:
        with open(EXAMPLES_FILE, encoding="utf-8") as f:
            pairs = json.load(f)
    except (OSError, json.JSONDecodeError):
        return "(none)"

    lines = []
    for p in pairs[:MAX_EXAMPLES]:
        if direction == "kel_to_std":
            lines.append(f"Kelantan: {p['kelantan']} => Standard: {p['standard']}")
        else:
            lines.append(f"Standard: {p['standard']} => Kelantan: {p['kelantan']}")
    return "\n".join(lines) or "(none)"


def build_prompt(text: str, direction: str, matches: list[dict]) -> str:
    glossary = "\n".join(
        f"- {m['source']} = {m['target']}"
        + (f" (also: {', '.join(m['alt'])})" if m.get("alt") else "")
        for m in matches
    ) or "(no matches)"

    return f"""You translate between Kelantanese Malay and standard Malay (Bahasa Melayu).
Direction: {DIRECTION_TEXT[direction]}
Use the glossary below when relevant. Keep the meaning, add nothing.
If you are unsure about a word, keep it unchanged and list it.
Return ONLY JSON: {{"translation": "...", "uncertain_words": []}}

Glossary:
{glossary}

Examples:
{_load_examples(direction)}

Text: {text}"""


def _call_provider(prompt: str) -> str:
    """Calls an OpenAI-compatible chat endpoint and returns the reply text."""
    with ai_client() as client:
        response = client.post(
            f"{LLM_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {LLM_API_KEY}"},
            json={
                "model": LLM_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            },
        )
    if response.status_code != 200:
        # log the provider's actual error so Render logs show the real reason
        print(f"[llm] provider HTTP {response.status_code}: {response.text[:500]}")
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def _parse_json(reply: str, key: str = "translation") -> dict:
    """AI models sometimes wrap JSON in ```json ... ``` or add extra words. Dig it out."""
    match = re.search(r"\{.*\}", reply, re.DOTALL)
    if not match:
        raise ValueError("No JSON found in AI reply")
    data = json.loads(match.group(0))
    if key not in data:
        raise ValueError(f"AI reply has no '{key}' field")
    return data


def translate_with_llm(text: str, direction: str, matches: list[dict]) -> dict | None:
    """
    Returns {"translation": str, "uncertain_words": [...]} or None if the AI
    is not configured or something went wrong.
    """
    if not is_configured():
        return None
    try:
        reply = _call_provider(build_prompt(text, direction, matches))
        data = _parse_json(reply)
        return {
            "translation": str(data["translation"]).strip(),
            "uncertain_words": list(data.get("uncertain_words", [])),
        }
    except Exception as error:  # network error, quota, bad JSON, etc.
        print(f"[llm] AI call failed, using dictionary fallback: {error}")
        return None


def reconstruct_speech(transcript: str, glossary: str) -> str | None:
    """
    The browser speech recognizer only knows standard Malay, so spoken
    Kelantanese comes back as a standard-Malay transcription that often
    picks the WRONG words (it never writes "gapo", "nok" or "kecek").
    Ask the AI to reconstruct the Kelantanese sentence the speaker
    actually said. Returns None if the AI is not configured or fails.
    """
    if not is_configured():
        return None
    prompt = f"""A speech recognizer that only understands standard Malay (Bahasa Melayu baku)
transcribed a person speaking Kelantanese Malay (loghat Kelate). Because it does not know
the dialect, it chose standard Malay words that approximate the SOUNDS, and often picked
wrong words entirely.

Reconstruct the sentence the speaker most likely said, in Kelantanese spelling
(e.g. gapo, demo, nok, kecek, make, gi, mano, dok, kelik, umoh).

Kelantanese sound changes to keep in mind: final consonants are weakened or dropped
(pergi -> gi, makan -> make, sudah -> doh), a -> o in some words (apa -> gapo, mana -> mano),
r -> y (rumah -> umoh, baru -> baru/bagha), standard "saya" is ambo/kawe, "awak" is demo/mu,
"tidak" is dok, "hendak" is nok.

Standard -> Kelantanese glossary:
{glossary}

Return ONLY JSON: {{"kelantanese": "..."}}

Transcript: {transcript}"""
    try:
        reply = _call_provider(prompt)
        data = _parse_json(reply, key="kelantanese")
        text = str(data.get("kelantanese", "")).strip()
        return text or None
    except Exception as error:
        print(f"[llm] speech reconstruction failed, using dictionary fallback: {error}")
        return None
