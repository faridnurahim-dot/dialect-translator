"""
main.py - The web API (FastAPI).

Run it (inside the backend folder, with the venv active):
    uvicorn main:app --reload
Then open http://127.0.0.1:8000/docs to test it in your browser.
"""

import os
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import llm
from translator import translate

load_dotenv()

app = FastAPI(title="Kelantan Dialect Translator API", version="0.1.0")

# CORS lets the React frontend (another address) call this API.
# Add your deployed frontend URL to ALLOWED_ORIGINS in .env later.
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


class TranslateResponse(BaseModel):
    translation: str
    matches: list[dict]
    uncertain: list[str]
    source: Literal["ai", "dictionary"]


@app.get("/")
def home():
    return {"message": "Kelantan translator API is running. Go to /docs to test it."}


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_configured": llm.is_configured()}


@app.post("/api/translate", response_model=TranslateResponse)
def api_translate(request: TranslateRequest):
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is empty")
    return translate(text, request.direction)
