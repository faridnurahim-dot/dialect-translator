"""
stt.py - AI speech-to-text tuned for spoken Kelantanese (Kecek Kelate).

Uses an OpenAI-compatible audio endpoint, configured in .env:
    STT_API_KEY    - falls back to LLM_API_KEY
    STT_BASE_URL   - falls back to LLM_BASE_URL
    STT_MODEL      - Whisper-compatible model name (default "whisper-1")

Two request styles are tried in order:
1. POST {base_url}/audio/transcriptions  (Whisper multipart endpoint,
   with a Kelantanese bias prompt - Whisper supports prompt conditioning)
2. POST {base_url}/chat/completions with input_audio content
   (multimodal models such as gpt-4o-audio-preview / gemini-audio)

If both fail (or nothing is configured) transcribe_audio() returns None and
the caller falls back to the browser's Web Speech transcript.

After transcription, phonetic_to_kelantanese() rewrites standard-Malay
spellings into Kelantanese orthography so the translation engine sees
"nok gi mano", not "nak pergi mana".
"""

import os
import re

import httpx
from dotenv import load_dotenv

load_dotenv()

STT_API_KEY = os.getenv("STT_API_KEY", os.getenv("LLM_API_KEY", "")).strip()
STT_BASE_URL = os.getenv("STT_BASE_URL", os.getenv("LLM_BASE_URL", "")).strip().rstrip("/")
STT_MODEL = os.getenv("STT_MODEL", "whisper-1").strip()
STT_TIMEOUT = float(os.getenv("STT_TIMEOUT_SECONDS", "30"))

# Prompt biasing: Whisper and multimodal models both use it to prefer
# these spellings when the sounds are ambiguous.
KELANTAN_STT_PROMPT = """Kecek Kelate (Kelantanese Malay dialect), Bahasa Melayu Kelantan.
Kosakata: kawe, demo, mu, ambo, kito, ore, gapo, bakpo, guano, lagumano, dok, tok, nok,
gi, mari, kelik, tubik, masuk, oyak, royak, kecek, pahe, supo, sokmo, blako, molek,
comel, huduh, pitih, ghoyak, make, jale, mano, apo, samo, bilo, umoh, wak, wat, doh.
Ejaan Kelate: bunyi akhir -a jadi -o (mano, apo, samo, bilo), bunyi -an/-am/-ang jadi
nasal -e (make, jale, pahe, iye), r- awal jadi gh- (ghoyak, oghe), kata dipendekkan
(pergi -> gi, sudah -> doh, tidak -> dok, hendak -> nok, rumah -> umoh).
Jangan tulis dalam Bahasa Melayu baku atau Bahasa Inggeris."""


def is_configured() -> bool:
    return bool(STT_API_KEY and STT_BASE_URL)


def _post_whisper(audio: bytes, content_type: str) -> str | None:
    """Whisper-style multipart /audio/transcriptions endpoint."""
    ext = "webm" if "webm" in content_type else ("mp4" if "mp4" in content_type else "webm")
    response = httpx.post(
        f"{STT_BASE_URL}/audio/transcriptions",
        headers={"Authorization": f"Bearer {STT_API_KEY}"},
        files={"file": (f"speech.{ext}", audio, content_type)},
        data={
            "model": STT_MODEL,
            "language": "ms",
            "prompt": KELANTAN_STT_PROMPT,
            "temperature": "0",
        },
        timeout=STT_TIMEOUT,
    )
    response.raise_for_status()
    return response.json().get("text", "").strip() or None


def _post_chat_audio(audio_b64: str, content_type: str) -> str | None:
    """Multimodal chat endpoint with inline base64 audio."""
    fmt = "webm" if "webm" in content_type else ("mp4" if "mp4" in content_type else "webm")
    response = httpx.post(
        f"{STT_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {STT_API_KEY}"},
        json={
            "model": STT_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Transcribe this recording exactly as spoken, in "
                            "Kelantanese Malay (Kecek Kelate) spelling. Language hint: "
                            "Malay (ms), Kelantan dialect. Never output English.\n\n"
                            + KELANTAN_STT_PROMPT,
                        },
                        {"type": "input_audio", "input_audio": {"data": audio_b64, "format": fmt}},
                    ],
                }
            ],
            "temperature": 0,
        },
        timeout=STT_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip() or None


def transcribe_audio(audio: bytes, content_type: str) -> str | None:
    """Returns the Kelantanese transcript, or None if STT is unavailable/failed."""
    if not is_configured() or not audio:
        return None
    import base64

    audio_b64 = base64.b64encode(audio).decode()
    for attempt in (_post_whisper, _post_chat_audio):
        try:
            return attempt(audio, content_type) if attempt is _post_whisper else attempt(audio_b64, content_type)
        except Exception as error:
            print(f"[stt] {attempt.__name__} failed: {error}")
    return None


# --- Phonetic post-processing: standard spellings -> Kelantanese spelling ---
# Applied to the transcript before translation (kel direction) so words the
# acoustic model wrote in baku Malay still reach the dictionary/LLM as dialect.
PHONETIC_MAP = [
    (r"\bpergi\b", "gi"),
    (r"\bhendak\b", "nok"),
    (r"\bnak\b", "nok"),
    (r"\bapa\b", "gapo"),
    (r"\bmana\b", "mano"),
    (r"\bbagaimana\b", "lagumano"),
    (r"\bmacam mana\b", "lagumano"),
    (r"\bkenapa\b", "bakpo"),
    (r"\bmengapa\b", "bakpo"),
    (r"\bsama\b", "samo"),
    (r"\bbila\b", "bilo"),
    (r"\bbilama\b", "bilo"),
    (r"\bsaya\b", "kawe"),
    (r"\bawak\b", "demo"),
    (r"\bkamu\b", "mu"),
    (r"\bkita\b", "kito"),
    (r"\borg\b", "ore"),
    (r"\borang\b", "ore"),
    (r"\btidak\b", "dok"),
    (r"\btak\b", "dok"),
    (r"\bbuat\b", "wat"),
    (r"\bbercakap\b", "kecek"),
    (r"\bbercakap-cakap\b", "kecek"),
    (r"\bmakan\b", "make"),
    (r"\bjalan\b", "jale"),
    (r"\brumah\b", "umoh"),
    (r"\bsudah\b", "doh"),
    (r"\bbetul-betul\b", "sokmo"),
    (r"\bbetul\b", "beto"),
    (r"\bmane\b", "mano"),
    (r"\bape\b", "gapo"),
    (r"\bjakun\b", "huduh"),
]


def phonetic_to_kelantanese(text: str) -> str:
    """Rewrites standard-Malay spellings into Kelantanese orthography."""
    result = text
    for pattern, replacement in PHONETIC_MAP:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    return result
