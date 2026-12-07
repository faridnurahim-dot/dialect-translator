"""
stt.py - AI speech-to-text tuned for spoken Kelantanese (Kecek Kelate).

Uses an OpenAI-compatible audio endpoint, configured in .env:
    STT_API_KEY    - falls back to LLM_API_KEY
    STT_BASE_URL   - falls back to LLM_BASE_URL
    STT_MODEL      - multimodal model name (default "gemini-3.5-flash")

Two request styles are tried in order:
1. POST {base_url}/chat/completions with input_audio content
   (multimodal models such as gemini-3.5-flash)
2. POST {base_url}/audio/transcriptions  (Whisper multipart endpoint,
   with a Kelantanese bias prompt - Whisper supports prompt conditioning)

If both fail (or nothing is configured) transcribe_audio() returns None and
the caller falls back to the browser's Web Speech transcript.

The transcription prompt is built from the REAL dictionary (data/kelantan.json)
so the model is biased toward our actual dialect vocabulary.
"""

import base64
import json
import os
import re
import time
import wave
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

STT_API_KEY = os.getenv("STT_API_KEY", os.getenv("LLM_API_KEY", "")).strip()
STT_BASE_URL = os.getenv("STT_BASE_URL", os.getenv("LLM_BASE_URL", "")).strip().rstrip("/")
STT_MODEL = os.getenv("STT_MODEL", "gemini-3.5-flash").strip()
# Model for the Whisper-style multipart /audio/transcriptions endpoint
# (used by providers like Groq/OpenAI where audio goes through Whisper).
STT_WHISPER_MODEL = os.getenv("STT_WHISPER_MODEL", "whisper-large-v3").strip()
# Bias prompt for Whisper transcription (short: Whisper prompts max ~224 tokens)
STT_WHISPER_PROMPT = os.getenv(
    "STT_WHISPER_PROMPT",
    "Kelantanese Malay (Kecek Kelate) conversation. Use dialect spellings: "
    "gapo, kawe, ambo, demo, mu, nok, gi, mano, dok, doh, make, kelik, umoh, "
    "kecek, tido, guano, bakpo, bilo, sngat, sedak, laok, pitis, dokde, bulih.",
)
# Free-tier daily quotas are per-model, so a second model keeps voice working
# after the primary model's daily request limit is used up.
STT_FALLBACK_MODEL = os.getenv("STT_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
STT_TIMEOUT = float(os.getenv("STT_TIMEOUT_SECONDS", "30"))

DICTIONARY_FILE = Path(__file__).parent / "data" / "kelantan.json"


def is_configured() -> bool:
    return bool(STT_API_KEY and STT_BASE_URL)


def _load_dict_words() -> list[str]:
    """Dialect words from the real dictionary, most useful first (short & common)."""
    try:
        with open(DICTIONARY_FILE, encoding="utf-8") as f:
            entries = json.load(f)
        words = [e["dialect"] for e in entries if " " not in e["dialect"]]
        # Single words only for the vocab list; phrases go in the guide separately
        phrases = [e["dialect"] for e in entries if " " in e["dialect"]][:40]
        return words, phrases
    except (OSError, json.JSONDecodeError):
        return [], []


EXAMPLES_FILE = Path(__file__).parent / "data" / "examples.json"


def _load_examples() -> list[str]:
    """Example Kelantanese sentences spoken by real dialect speakers."""
    try:
        with open(EXAMPLES_FILE, encoding="utf-8") as f:
            pairs = json.load(f)
        return [p["kelantan"] for p in pairs]
    except (OSError, json.JSONDecodeError):
        return []


def _build_prompt() -> str:
    """Transcription prompt biased toward our actual dictionary vocabulary."""
    words, phrases = _load_dict_words()
    vocab = ", ".join(words[:250]) if words else "kawe, demo, gapo, nok, gi, mano, dok"
    phrase_lines = "\n".join(f"  {p}" for p in phrases) if phrases else "  gapo kaba, nok gi mano"
    examples = _load_examples()
    example_lines = "\n".join(f"  {e}" for e in examples) if examples else "  gapo kaba, nok gi mano"
    return f"""You are transcribing a recording of Kelantanese Malay (Kecek Kelate, loghat Kelantan),
spoken in Malaysia. The speaker may mix dialect words with standard Malay words.
NOT standard Malay, NOT English.

Write the transcript using Kelantanese spellings. Prefer these dialect words whenever the
sounds match (they are the correct Kelantanese forms):
{vocab}

Common phrases:
{phrase_lines}

Typical full sentences in this dialect (use these spellings as reference):
{example_lines}

Kelantanese sound rules:
- final -a often becomes -o (apa -> gapo, mana -> mano, sama -> samo, bila -> bilo)
- final -n / -m / -ng / -r are weakened or dropped (makan -> make, jalan -> jale,
  rumah -> umoh, pergi -> gi, sudah -> doh)
- initial r can become gh (rumah -> umoh, ragi -> ghagi)
- standard "saya" is ambo/kawe, "awak" is demo/mu, "tidak" is dok, "hendak" is nok
- common dialect words: kaba (khabar), sngat (sangat), sedak (sedap), laok (lauk),
  merket (pasar), pungko (bawa), mokte (rambutan), umoh (rumah), tubik (keluar),
  jupo/jumo (jumpa), pitis (duit), budok (budak), anok (anak), ore/oghe (orang),
  denge (dengan), sampe (sampai), kene (kena), bulih/buleh/leh (boleh), dapa (dapat),
  baco (baca), carik (cari), tanyo (tanya), kate (kata), keje (kerja), kelik (balik),
  tido (tidur), molek (elok), comey (comel), sokmo (selalu), pitih (duit), doh (sudah),
  abih (habis), takdok (tiada), hok (yang), nik/ni (ini), tu (itu), semo (semua),
  banyok (banyak), guano (bagaimana), bakpo (kenapa), bilo (bila), sapo (siapa),
  loni (sekarang), kemaghin (semalam), semale (malam tadi), jange (jangan),
  toksoh (tak usah), gak (juga), kito (kita), dio (dia), saing (kawan)

Rules:
- Transcribe ONLY what is spoken, in Kelantanese spelling.
- Never invent words. Never output English.
- If a word does not match any dialect word above, spell it phonetically the
  Kelantanese way.
- Return the transcript text only, nothing else."""


def _post_chat_audio(audio_b64: str, content_type: str, model: str) -> str | None:
    """Multimodal chat endpoint with inline base64 audio."""
    from llm import ai_client

    fmt = "webm" if "webm" in content_type else ("mp4" if "mp4" in content_type else "wav")
    with ai_client() as client:
        response = client.post(
            f"{STT_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {STT_API_KEY}"},
            json={
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": _build_prompt()},
                            {"type": "input_audio", "input_audio": {"data": audio_b64, "format": fmt}},
                        ],
                    }
                ],
                "temperature": 0,
            },
        )
    if response.status_code != 200:
        # log Gemini's actual error so failures are diagnosable in Render logs
        print(f"[stt] chat audio HTTP {response.status_code} ({model}): {response.text[:500]}")
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip() or None


def _post_whisper(audio: bytes, content_type: str) -> str | None:
    """Whisper-style multipart /audio/transcriptions endpoint (fallback)."""
    from llm import ai_client

    ext = "webm" if "webm" in content_type else ("mp4" if "mp4" in content_type else "webm")
    with ai_client() as client:
        response = client.post(
            f"{STT_BASE_URL}/audio/transcriptions",
            headers={"Authorization": f"Bearer {STT_API_KEY}"},
            files={"file": (f"speech.{ext}", audio, content_type)},
            data={
                "model": STT_WHISPER_MODEL,
                "language": "ms",
                "prompt": STT_WHISPER_PROMPT,
                "temperature": "0",
            },
        )
    response.raise_for_status()
    return response.json().get("text", "").strip() or None


def _is_daily_quota_error(error: Exception) -> bool:
    """True when the 429 body says the per-DAY limit is gone (retrying won't help)."""
    text = str(getattr(error, "response", None) and error.response.text or error)
    return "per day limit exceeded" in text or "per day" in text.lower()[:400]

# Models whose free-tier DAILY quota is exhausted; skipped instantly for the
# rest of the process lifetime so requests fail over without wasted retries
_daily_exhausted: set[str] = set()

# After a total transcription failure (all models failed, e.g. per-minute RPM
# limits), pause STT briefly so /api/health can tell the client to fall back
# to the browser recognizer instead of sending audio into another dead wait
_stt_cooldown_until = 0.0
STT_COOLDOWN_SECONDS = 15.0
_last_stt_error = "none"  # short reason of the most recent total failure (diagnostics)


def stt_available() -> bool:
    """False while STT is cooling down after a total failure."""
    return is_configured() and time.time() >= _stt_cooldown_until
def transcribe_audio(audio: bytes, content_type: str) -> str | None:
    """Returns the Kelantanese transcript, or None if STT is unavailable/failed."""
    if not is_configured() or not audio:
        return None

    # Browsers record webm/opus, which Gemini's input_audio does not accept.
    # Convert any container/codec to 16kHz mono WAV first (no-op for wav).
    audio, content_type = _ensure_wav(audio, content_type)
    if audio is None:
        return None

    audio_b64 = base64.b64encode(audio).decode()
    models = [STT_MODEL]
    if STT_FALLBACK_MODEL and STT_FALLBACK_MODEL != STT_MODEL:
        models.append(STT_FALLBACK_MODEL)
    # Whisper-only providers (Groq/OpenAI) reject input_audio in chat, so
    # skip straight to the multipart endpoint instead of wasting two calls
    whisper_only = "whisper" in STT_MODEL.lower() or STT_BASE_URL.endswith("api.groq.com")
    for model in models:
        if model in _daily_exhausted:
            continue  # daily quota gone: fail over immediately, no retries
        for retry in range(2):  # free tier RPM limit: one quick retry after a 429
            attempts = [(_post_whisper, (audio, content_type))]
            if not whisper_only:
                attempts.insert(0, (_post_chat_audio, (audio_b64, content_type, model)))
            for attempt, args in attempts:
                try:
                    return attempt(*args)
                except Exception as error:
                    status = getattr(getattr(error, "response", None), "status_code", None)
                    print(f"[stt] {attempt.__name__} ({model}) failed: {error}")
                    global _last_stt_error
                    body = str(getattr(error, "response", None) and error.response.text or error)
                    _last_stt_error = f"{attempt.__name__}({model}) HTTP {status}: {body[:180]}"
                    if status == 429 and _is_daily_quota_error(error):
                        _daily_exhausted.add(model)
                        print(f"[stt] {model}: daily quota exhausted, failing over")
                        break
                    if status != 429:
                        break  # non-quota error: next attempt style, not a retry
            else:
                break
            if retry == 0:
                time.sleep(2.5)
    global _stt_cooldown_until
    _stt_cooldown_until = time.time() + STT_COOLDOWN_SECONDS
    return None


def last_error() -> str:
    """Short reason of the most recent total STT failure (for diagnostics)."""
    return _last_stt_error


def _ensure_wav(audio: bytes, content_type: str) -> tuple[bytes | None, str]:
    """
    Convert compressed browser audio (webm/opus, mp4/aac) to 16kHz mono WAV
    using PyAV. Returns the input unchanged when it is already WAV or when
    conversion is impossible (caller will try it as-is).
    """
    if "wav" in (content_type or "") and audio[:4] == b"RIFF":
        return audio, "audio/wav"
    try:
        import av
        import io

        input_ = av.open(io.BytesIO(audio))
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        pcm = bytearray()
        for frame in input_.decode(audio=0):
            for chunk in resampler.resample(frame):
                pcm.extend(memoryview(chunk.planes[0]).tobytes())
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(bytes(pcm))
        return out.getvalue(), "audio/wav"
    except Exception as error:
        print(f"[stt] wav conversion failed ({error}); trying original bytes")
        return audio, content_type or "audio/webm"


# --- Phonetic post-processing: standard spellings -> Kelantanese spelling ---
# Applied to the transcript before translation (kel direction) so words the
# acoustic model wrote in baku Malay still reach the dictionary/LLM as dialect.
# Built from the same dictionary, so it never produces words we don't know.
PHONETIC_MAP: list[tuple[str, str]] = []


def _build_phonetic_map() -> list[tuple[str, str]]:
    """std -> kel regex pairs from the dictionary's reverse table."""
    from dictionary import dictionary

    pairs = []
    for std, info in dictionary.tables["std_to_kel"].items():
        kel = info["target"]
        if " " not in std and " " not in kel:
            pairs.append((r"\b" + std + r"\b", kel))
    # longer/multi-word standards handled by the dictionary analyzer itself
    return pairs


def phonetic_to_kelantanese(text: str) -> str:
    """Rewrites standard-Malay spellings into Kelantanese orthography."""
    global PHONETIC_MAP
    if not PHONETIC_MAP:
        PHONETIC_MAP = _build_phonetic_map()
    result = text
    for pattern, replacement in PHONETIC_MAP:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    return result
