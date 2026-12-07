"""
main.py - The web API (FastAPI).

Run it (inside the backend folder, with the venv active):
    uvicorn main:app --reload
Then open http://127.0.0.1:8000 (frontend) or http://127.0.0.1:8000/docs (API docs).
"""

import os
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import database as db
import context_engine
import llm
import stt
from translator import translate

load_dotenv()

app = FastAPI(title="Kelantan Dialect Translator API", version="0.2.0")

allowed_origins = os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000, examples=["Demo nok gi mano?"])
    direction: Literal["kel_to_std", "std_to_kel"] = "kel_to_std"
    speech: bool = False  # true when text came from the mic (recognizer outputs standard spellings)


class ContextNote(BaseModel):
    tone_level: Literal["Sopan / Umum", "Kawan Rapat / Santai", "Hormat / Orang Tua"]
    explanation: str
    alternative_pronoun_tip: str


class TranslateResponse(BaseModel):
    translation: str
    matches: list[dict]
    uncertain: list[str]
    source: Literal["ai", "dictionary"]
    context_note: ContextNote | None = None


class HistoryCreate(BaseModel):
    source_lang: Literal["kelantan", "standard"]
    target_lang: Literal["kelantan", "standard"]
    source_text: str = Field(..., min_length=1, max_length=1000)
    target_text: str = Field(..., min_length=1, max_length=1000)


class ThemeRequest(BaseModel):
    client_id: str = Field(..., min_length=1, max_length=100)
    theme: Literal["light", "dark"]


# --- Serve the frontend (frontend/ folder) ---
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR, html=True), name="static")

    @app.api_route("/", methods=["GET", "HEAD"])
    @app.api_route("/app", methods=["GET", "HEAD"])
    def frontend():
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
else:
    @app.get("/")
    def home():
        return {"message": "Kelantan translator API is running. Go to /docs to test it."}


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "ai_configured": llm.is_configured(),
        "stt_configured": stt.stt_available(),
        "stt_last_error": stt.last_error(),
    }
@app.post("/api/transcribe-voice")
async def api_transcribe_voice(request: Request, audio: UploadFile | None = File(None)):
    """
    AI transcription tuned for spoken Kelantanese. Accepts the audio either
    as a multipart file upload (field "audio") or as a raw request body
    (audio/webm / audio/mp4), which is what fetch(body: Blob) sends.
    """
    content_type = None
    if audio is not None:
        audio_bytes = await audio.read()
        content_type = audio.content_type
    else:
        # raw Blob body: no multipart form, content-type is the blob's type
        audio_bytes = await request.body()
        content_type = request.headers.get("content-type", "")
        if "json" in content_type:
            raise HTTPException(status_code=422, detail="Send audio as multipart file or raw audio body")
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio is empty")
    if len(audio_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Recording too long (max 15 MB)")
    # transcribe_audio does blocking httpx calls, so it must run in a worker
    # thread; awaiting it directly would freeze the event loop and make every
    # other request (health check, translate, static files) hang behind it
    transcript = await run_in_threadpool(
        stt.transcribe_audio, audio_bytes, content_type or "audio/webm"
    )
    if not transcript:
        raise HTTPException(status_code=502, detail="Transcription failed upstream")
    return {
        "transcript": transcript,
        "standard": stt.phonetic_to_kelantanese(transcript),
        "source": "ai",
    }


@app.post("/api/translate", response_model=TranslateResponse)
def api_translate(request: TranslateRequest):
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is empty")
    result = translate(text, request.direction, speech=request.speech)
    # Cultural/pronoun register note derived from the ORIGINAL text (dialect
    # input) or the TRANSLATION (standard->dialect output carries the pronouns)
    result["context_note"] = context_engine.analyze(
        text if request.direction == "kel_to_std" else result["translation"]
    )
    return result


@app.get("/api/history")
def api_history(limit: int = 200):
    return db.list_history(limit)


@app.get("/api/phrases")
def api_phrases(category: str | None = None):
    """Quick phrasebook entries, optionally filtered by category key."""
    return db.list_phrases(category)


@app.post("/api/history")
def api_history_create(entry: HistoryCreate):
    return db.add_history(
        entry.source_lang, entry.target_lang, entry.source_text, entry.target_text
    )


@app.delete("/api/history/{entry_id}")
def api_history_delete(entry_id: int):
    if entry_id == -1:  # -1 clears the whole feed
        return {"deleted": db.clear_history()}
    if not db.delete_history(entry_id):
        raise HTTPException(status_code=404, detail="History entry not found")
    return {"deleted": 1}


@app.get("/api/settings/theme")
def api_get_theme(client_id: str):
    return {"theme": db.get_theme(client_id)}


@app.put("/api/settings/theme")
def api_set_theme(request: ThemeRequest):
    return {"theme": db.set_theme(request.client_id, request.theme)}
