<img width="720" height="1280" alt="image" src="https://github.com/user-attachments/assets/0d600e06-6963-406f-814c-f27816b57f52" /># Kelantan Dialect Translator

Tap the mic, speak Kelantanese, and see standard Malay text. Press the swap button to go the other way (standard Malay → Kelantanese). Built for the IlmuCode hackathon.

```
Browser (React)  →  Backend (Python FastAPI)  →  Dictionary + AI model
 mic / text box        /api/translate              returns translation
```

## MVP (everyone agreed)

**Must have**
- [ ] Text box with direction toggle: Kelantan → Standard and Standard → Kelantan
- [ ] Translate button with a result card
- [ ] Mic button (speech to text, then translate)

**Nice to have** (only after the must-haves work)
- [ ] History list
- [ ] Copy button
- [ ] Word highlighting
- [ ] Play the standard Malay result as audio
- [ ] A second dialect

## Folder structure

```
kelantan-translator/
├── backend/               Python FastAPI server
│   ├── main.py            API endpoints (/api/translate, /api/health)
│   ├── dictionary.py      Dictionary lookup (phrases first, then fuzzy match)
│   ├── llm.py             AI model call (provider set in .env)
│   ├── translator.py      Dictionary + AI, with dictionary-only fallback
│   ├── evaluate.py        Runs the test set and counts correct answers
│   ├── data/
│   │   ├── kelantan.json  Dictionary (dialect ↔ standard)
│   │   ├── examples.json  Verified example sentences for the AI prompt
│   │   └── test_set.json  Test sentences (keep separate from the dictionary!)
│   ├── requirements.txt
│   └── .env.example       Copy to .env and fill in (never commit .env)
├── frontend/              React app (not started yet, waiting for design)
├── docs/GIT_GUIDE.md      How our team uses Git and GitHub
├── PROJECT_CONTEXT.md     Paste this at the start of every AI chat
└── README.md
```

## Run the backend

Windows (PowerShell, inside VS Code terminal):

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn main:app --reload
```

Mac: use `python3 -m venv venv`, `source venv/bin/activate` and `cp .env.example .env`.

Open http://127.0.0.1:8000/docs, click **POST /api/translate → Try it out**, and send:

```json
{"text": "Demo nok gi mano?", "direction": "kel_to_std"}
```

Without an AI key in `.env`, the app works in **dictionary-only mode** (`"source": "dictionary"` in the result). With a key it uses the AI (`"source": "ai"`).

Check the test set: `python evaluate.py`

## API

| Endpoint | Input | Output |
|---|---|---|
| `POST /api/translate` | `{"text": "...", "direction": "kel_to_std"}` or `"std_to_kel"` | `{"translation": "...", "matches": [...], "uncertain": [...], "source": "ai" \| "dictionary"}` |
| `GET /api/health` | – | `{"status": "ok", "ai_configured": true/false}` |

## ⚠️ Data warning

Every entry in `backend/data/*.json` is a **sample, not checked yet** (`"verified": false`). A native Kelantanese speaker must check each entry and change it to `"verified": true`. Never trust AI for Kelantanese words.

## Team

| Name | Main area |
|---|---|
| AQIL | Backend + leader|
| ALYA DAMIA | Frontend + feature design|
| ALIYA PUTRI | Frontend + design |
| FARID | Backend + git + data |

See [docs/GIT_GUIDE.md](docs/GIT_GUIDE.md) for how we work together with Git.
