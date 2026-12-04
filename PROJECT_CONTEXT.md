# Project context (paste this at the start of every AI chat)

## Goal
A web app that translates between Kelantanese Malay and standard Malay (Bahasa Melayu). The user types or speaks (mic), picks a direction, and sees the translation in a result card. Hackathon project, 4 beginner developers.

## Stack
- Backend: Python 3, FastAPI, uvicorn, rapidfuzz (fuzzy matching), httpx (AI calls), python-dotenv
- Frontend (not started): React with Vite, plain `fetch` to call the backend
- Voice: browser Web Speech API, language `ms-MY`, Chrome only
- AI: provider not decided yet (maybe ILMU Console). Called through an OpenAI-compatible `/chat/completions` endpoint, configured in `.env`

## Folder structure
```
backend/main.py          FastAPI app, endpoints, CORS
backend/dictionary.py    Dictionary class: normalize(), analyze(), find_matches(), word_by_word()
backend/llm.py           build_prompt(), translate_with_llm() -> dict or None
backend/translator.py    translate(text, direction): dictionary -> AI -> fallback
backend/evaluate.py      runs data/test_set.json
backend/data/kelantan.json   [{"dialect","standard","alt"?,"type":"word|phrase","verified"}]
backend/data/examples.json   [{"kelantan","standard","verified"}] used in the AI prompt
backend/data/test_set.json   [{"kelantan","standard","verified"}] for testing only
frontend/                not started
```

## API contract
`POST /api/translate`
- Request: `{"text": "Demo nok gi mano?", "direction": "kel_to_std"}` (direction is `kel_to_std` or `std_to_kel`)
- Response: `{"translation": "awak hendak pergi mana", "matches": [{"source","target","alt","match":"exact|fuzzy","score","verified"}], "uncertain": ["word"], "source": "ai" | "dictionary"}`
- Errors: 400 empty text, 422 invalid input

`GET /api/health` → `{"status": "ok", "ai_configured": bool}`

Backend runs at http://127.0.0.1:8000, frontend at http://localhost:5173.

## Rules
- Keep code simple and beginner-friendly, with short comments.
- One small change per request. Don't rewrite files that are not part of the task.
- Never put API keys in code. Read them from `.env` with python-dotenv.
- If the AI call fails, the app must still work using the dictionary (the demo must never break).
- Don't invent Kelantanese words. New dictionary entries need `"verified": false` until a native speaker checks them.
- Keep test sentences separate from dictionary and prompt examples.
