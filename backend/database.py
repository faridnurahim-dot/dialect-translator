"""
database.py - SQLite persistence for translation history, phrases, and settings.

One file-based database (data/app.db). Tables:
    history   - every translation (id, source_lang, target_lang, source_text, target_text, created_at)
    phrases   - seeded quick phrasebook entries (category, kelantan, standard)
    settings  - per-client theme preference (client_id -> theme)
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_FILE = Path(__file__).parent / "data" / "app.db"

# Seeded once at startup; safe to extend — missing rows are inserted, existing ones untouched.
PHRASE_SEED: list[tuple[str, str, str]] = [
    # --- Kedai Makan & Pasar (food & market) ---
    ("food", "Brapo hargo ni?", "Berapa harga ini?"),
    ("food", "Brapo rial ni?", "Berapa ringgit ini?"),
    ("food", "Nok bungkus ko make sini?", "Nak bungkus atau makan di sini?"),
    ("food", "Kurang manis sikit deh", "Kurangkan manis sedikit ya"),
    ("food", "Buleh kure lagi ko?", "Boleh kurang harga lagi tak?"),
    ("food", "Khau sokmo sedak!", "Nasi memang sedap!"),
    ("food", "Nok beli ike segar ado?", "Ada ikan segar untuk dijual?"),
    ("food", "Brapo ghargo goreng?", "Berapa harga goreng?"),
    ("food", "Agi ghok ulok", "Tambah sedikit lagi (makanan)"),
    ("food", "Nok minum ayaq sejuk", "Nak minum air sejuk"),
    ("food", "Ayaq papan sebotol", "Air sirap sebotol"),
    ("food", "Nok make sini dre", "Makannya di sini sahaja"),
    ("food", "Bayo ni brapo?", "Yang ini bayar berapa?"),
    ("food", "Dio toksoh bayo", "Dia tidak perlu bayar"),
    ("food", "Pungko bungkuih ngok", "Bawa bungkusan itu"),
    ("food", "Silok ado ko dok?", "Ada cili atau tidak?"),
    ("food", "Nok sata sepuluh batang", "Nak satay sepuluh cucuk"),
    ("food", "Kerepok losok sedak tu", "Keropok lekor itu sedap"),
    ("food", "Ghulai tu pedah dok?", "Gulai itu pedas atau tidak?"),
    ("food", "Nok kokobuleh ko kuregh", "Nak dicampur atau dikurangkan"),
    # --- Tanya Arah (directions) ---
    ("directions", "Nok gi Kota Bharu ikot mano?", "Nak ke Kota Bharu ikut jalan mana?"),
    ("directions", "Jauh lagi ko tempat ni?", "Jauh lagi ke tempat ini?"),
    ("directions", "Kat mano masjid terdekat?", "Di mana masjid terdekat?"),
    ("directions", "Pusing kana ko kiri?", "Belok kanan atau kiri?"),
    ("directions", "Nok naik teksi, deke ko jauh?", "Nak naik teksi, dekat atau jauh?"),
    ("directions", "Gi pasar ikot jale gheto", "Pergi ke pasar ikut jalan jambatan"),
    ("directions", "Ikot jale ni teros samo", "Ikut jalan ini terus sahaja"),
    ("directions", "Blako sikit, umoh ambo sono", "Undur sedikit, rumah saya di situ"),
    ("directions", "Bas ke Kote Bharu jom mano?", "Bas ke Kota Bharu berhenti di mana?"),
    ("directions", "Brapo tambang gi Pantai Cinta Berahi?", "Berapa tambang ke Pantai Cinta Berahi?"),
    ("directions", "Nok gi Wakaf Baru ikot mano?", "Nak ke Wakaf Baru ikut jalan mana?"),
    ("directions", "Tempat parking mano luwe?", "Tempat letak kereta mana luas?"),
    ("directions", "Deke lagi ko dah sano?", "Dekat lagi atau sudah di sana?"),
    ("directions", "Lalu dabong ko dok?", "Lalui Dabong atau tidak?"),
    ("directions", "Kito patu mano ni?", "Kita perlu ke arah mana sekarang?"),
    # --- Sapaan & Gurauan (greetings & banter) ---
    ("greetings", "Gapo kaba demo?", "Apa khabar awak?"),
    ("greetings", "Demo sihat ko?", "Awak sihat ke?"),
    ("greetings", "Lamo dok jupo, wat gapo loni?", "Lama tak jumpa, buat apa sekarang?"),
    ("greetings", "Kemah keming!", "Mantap / terbaik!"),
    ("greetings", "Bereh boh!", "Baik bos / setuju!"),
    ("greetings", "Mu dok ke mano?", "Awak tidak ke mana-mana?"),
    ("greetings", "Dok gi mano, dudok umoh dre", "Tidak pergi mana, duduk rumah sahaja"),
    ("greetings", "Wak popo demo?", "Kenapa dengan awak? (gurauan)"),
    ("greetings", "Demo nok pogi mano ni?", "Awak nak pergi ke mana ni?"),
    ("greetings", "Ari ni ghang hangat", "Hari ini panas terik"),
    ("greetings", "Ambo bukak pokedai", "Saya buka kedai"),
    ("greetings", "Joget saket, badan sakit", "Jangan menari sangat, badan sakit (gurauan)"),
    ("greetings", "Demo ni, dok bulih dok!", "Awak ni, memang tidak boleh! (bergurau)"),
    ("greetings", "Nyo ghogo dok mari", "Dia dijemput pun tidak datang"),
    ("greetings", "Dokde keje gapo hari ni?", "Tiada kerja apa hari ini?"),
    ("greetings", "Kito make same-sama nanti", "Kita makan bersama nanti"),
    # --- Kecemasan (emergency) ---
    ("emergency", "Tolong kawe sikit", "Tolong saya sebentar"),
    ("emergency", "Kawe sesat jale", "Saya sesat jalan"),
    ("emergency", "Kat mano klinik?", "Di mana klinik?"),
    ("emergency", "Kat mano hospital?", "Di mana hospital?"),
    ("emergency", "Tolong, timbangak ghawak!", "Tolong, panggil dokter cepat!"),
    ("emergency", "Kawe lupo jale ke umoh", "Saya lupa jalan ke rumah"),
    ("emergency", "Anok kawe ilang!", "Anak saya hilang!"),
    ("emergency", "Kete bruno jale ni", "Kereta rosak di jalan ini"),
    ("emergency", "Api! Golok ghawak!", "Kebakaran! Panggil cepat!"),
    ("emergency", "Ore tak dok kesengsar", "Orang menghadapi kemalangan"),
    ("emergency", "Tolong ambe ke hospital", "Tolong bawa ke hospital"),
    ("emergency", "Dio sesak napok!", "Dia sesak nafas!"),
    ("emergency", "Ujo dale, ayaq boyok!", "Hujan lebat, air banjir!"),
    ("emergency", "Tolong, dokde pitih nok balo", "Tolong, tiada duit untuk bayar (susah)"),
    ("emergency", "Kawe dok tawo jale balik", "Saya tidak tahu jalan pulang"),
]
PHRASE_CATEGORIES = {"food", "directions", "greetings", "emergency"}

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_FILE = Path(__file__).parent / "data" / "app.db"


def get_conn() -> sqlite3.Connection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                source_text TEXT NOT NULL,
                target_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                client_id TEXT PRIMARY KEY,
                theme TEXT NOT NULL DEFAULT 'light'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS phrases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                kelantan TEXT NOT NULL,
                standard TEXT NOT NULL
            )
            """
        )
        # Seed any missing phrases (idempotent: existing rows keep their ids)
        existing = {r[0] for r in conn.execute("SELECT kelantan FROM phrases")}
        new_rows = [(c, k, s) for c, k, s in PHRASE_SEED if k not in existing]
        if new_rows:
            conn.executemany(
                "INSERT INTO phrases (category, kelantan, standard) VALUES (?, ?, ?)",
                new_rows,
            )


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --- History ---

def add_history(source_lang: str, target_lang: str, source_text: str, target_text: str) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO history (source_lang, target_lang, source_text, target_text, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (source_lang, target_lang, source_text, target_text, _iso_now()),
        )
        row = conn.execute("SELECT * FROM history WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_history(limit: int = 200) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM history ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def delete_history(entry_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM history WHERE id = ?", (entry_id,))
        return cur.rowcount > 0


def clear_history() -> int:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM history")
        return cur.rowcount


# --- Phrasebook ---

def list_phrases(category: str | None = None) -> list[dict]:
    """All phrasebook entries, optionally filtered by category key."""
    with get_conn() as conn:
        if category and category in PHRASE_CATEGORIES:
            rows = conn.execute(
                "SELECT * FROM phrases WHERE category = ? ORDER BY id", (category,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM phrases ORDER BY id").fetchall()
        return [dict(r) for r in rows]


# --- Settings ---

def get_theme(client_id: str) -> str:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT theme FROM settings WHERE client_id = ?", (client_id,)
        ).fetchone()
        return row["theme"] if row else "light"


def set_theme(client_id: str, theme: str) -> str:
    if theme not in ("light", "dark"):
        raise ValueError("theme must be 'light' or 'dark'")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings (client_id, theme) VALUES (?, ?) "
            "ON CONFLICT(client_id) DO UPDATE SET theme = excluded.theme",
            (client_id, theme),
        )
    return theme


init_db()
