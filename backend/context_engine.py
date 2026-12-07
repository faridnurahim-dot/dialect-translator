"""
context_engine.py - Cultural & pronoun tone context for translations.

Rule-based (no AI call, no latency): scans Kelantanese text for pronouns
and softening particles, then returns a register note explaining the social
tone so non-native speakers avoid accidental rudeness. Returns None when
nothing notable is present.
"""

import re
from dataclasses import dataclass

# tone_level values mirror the frontend contract (TranslateResponse.context_note)
POLITE = "Sopan / Umum"
CASUAL = "Kawan Rapat / Santai"
RESPECT = "Hormat / Orang Tua"


@dataclass(frozen=True)
class _Rule:
    pattern: str          # regex, matched case-insensitively on word boundaries
    tone_level: str
    explanation: str
    tip: str


# Ordered by specificity: the most notable register wins.
_RULES: list[_Rule] = [
    # Humble / respectful register — safest with elders and respected figures
    _Rule(
        r"\b(ambo|amboh|ambok)\b",
        RESPECT,
        '"Ambo" ialah kata ganti nama diri merendah diri khas Kelate. '
        "Ia bunyi lebih lembut dan sopan berbanding \"kawe\".",
        "Lebih sopan & merendah diri; sangat sesuai apabila bercakap dengan "
        "orang lebih tua atau dihormati. \"Tuan/Pokcik/Mokcik\" boleh digunakan "
        "untuk sapaan hormat.",
    ),
    _Rule(
        r"\b(tuan|pokcik|mokcik|tok\s?bali)\b",
        RESPECT,
        "Sapaan hormat Kelate: \"Tuan\" untuk lelaki dewasa, \"Pokcik\" untuk "
        "pakcik, \"Mokcik\" untuk makcik.",
        "Guna sapaan ini dengan orang lebih tua - ia menunjukkan budi bahasa "
        "dan dihargai dalam budaya Kelantan.",
    ),
    # Casual / intimate register — risky with strangers or elders
    _Rule(
        r"\b(aku)\b",
        CASUAL,
        '"Aku" ialah kata ganti nama santai. Dalam Kelate ia hanya sesuai '
        "dalam kalangan kenalan rapat.",
        "Guna hanya dengan kawan rapat atau sebaya; elakkan guna dengan orang "
        "lebih tua, orang baru dikenali, atau di kaunter rasmi.",
    ),
    _Rule(
        r"\b(mu|mung)\b",
        CASUAL,
        '"Mu/Mung" bermaksud "awak" tetapi sangat kasual - sebahagian besarnya '
        "digunakan antara rakan sebaya atau kepada orang lebih muda.",
        "Elakkan guna dengan orang lebih tua atau peniaga; gantikan dengan "
        "\"demo\" yang lebih neutral.",
    ),
    # Polite / neutral everyday register
    _Rule(
        r"\b(kawe|kaway|ambo\s?kawe)\b",
        POLITE,
        '"Kawe" ialah "saya" dalam Kelate - pilihan neutral untuk semua situasi.',
        "Sesuai untuk perbualan umum & sopan dengan orang baru dikenali atau peniaga.",
    ),
    _Rule(
        r"\b(demo|dimo)\b",
        POLITE,
        '"Demo" ialah "awak" dalam Kelate - neutral dan selamat untuk kebanyakan '
        "perbualan.",
        "Sesuai untuk perbualan umum & sopan dengan orang baru dikenali atau peniaga. "
        "Kepada orang sangat tua, \"Pokcik/Mokcik\" lebih dihormati.",
    ),
    # Softening particles
    _Rule(
        r"\bdeh\b",
        POLITE,
        'Partikel "deh" melembutkan permintaan - sama erti dengan "ya" atau '
        '"please". Contoh: "Kurang manis sikit deh".',
        "Tambah \"deh\" pada permintaan untuk bunyi lebih santai dan tidak menekan.",
    ),
    _Rule(
        r"\bboh\b",
        POLITE,
        'Partikel "boh" (dari "bos") menutup ayat dengan nada mesra/setuju - '
        "seperti \"bos\" atau \"bro\".",
        "Guna antara rakan atau dengan peniaga untuk nada mesra; jangan guna "
        "dalam situasi formal.",
    ),
    _Rule(
        r"\bsokmo\b",
        POLITE,
        '"Sokmo" bermaksud "memang/sangat" - penguat ayat khas Kelate.',
        "Selamat untuk semua situasi santai; menambah rasa autentik Kelate.",
    ),
    _Rule(
        r"\bmolek\b",
        POLITE,
        '"Molek" bermaksud "elok/baik" - juga boleh melembutkan cadangan '
        '("moleh gi..." = "eloknya pergi...").',
        "Guna untuk cadangan yang lembut dan sopan.",
    ),
]


def analyze(text: str) -> dict | None:
    """Return a context note for the most notable register found, or None."""
    if not text:
        return None
    lowered = text.lower()
    for rule in _RULES:
        if re.search(rule.pattern, lowered):
            return {
                "tone_level": rule.tone_level,
                "explanation": rule.explanation,
                "alternative_pronoun_tip": rule.tip,
            }
    return None
