"""Agent 1: Language Detection & Translation.

Entry point of the pipeline. Detects the language of the inbound complaint and
translates non-English text into English for downstream agents. Preserves the
original text, names, IDs and figures verbatim on the ticket record.
"""
from __future__ import annotations

import re

from langdetect import DetectorFactory, detect_langs

from ..llm import chat_json
from .base import PipelineContext

DetectorFactory.seed = 0


def _deterministic_translate(text: str, src_code: str) -> tuple[str, str] | None:
    """Google-Translate-based fallback so the working text is still English
    even when the LLM is unreachable. Returns (translated_text, note) on
    success, None on failure (network down, rate limited, etc.).

    For transliterated text (e.g. ta-Latn = Romanised Tamil) we use source=auto:
    forcing source=ta makes Google assume Tamil script and return the input
    unchanged. For native scripts (ta, hi, kn, ...) the BCP-47 code works.
    """
    try:
        from deep_translator import GoogleTranslator

        raw = (src_code or "").strip().lower()
        is_transliterated = "-latn" in raw or raw in ("unknown", "und", "")
        src = "auto" if is_transliterated else raw.split("-")[0]

        translated = GoogleTranslator(source=src, target="en").translate(text)
        if not translated or not translated.strip():
            return None
        # If Google returned the exact input (didn't actually translate), retry with auto.
        if translated.strip() == text.strip() and src != "auto":
            translated = GoogleTranslator(source="auto", target="en").translate(text)
            if not translated or not translated.strip():
                return None
            src = "auto (retry)"
        return translated.strip(), f"Translated via deep-translator (source={src})."
    except Exception:
        return None


# Heuristic for code-mixed Indian languages: if the text contains Tamil or
# Devanagari unicode blocks, treat it as non-English even when langdetect
# returns 'en' (it often picks 'en' when there's Latin-script Tamil words).
TAMIL_RANGE = re.compile(r"[஀-௿]")
DEVANAGARI_RANGE = re.compile(r"[ऀ-ॿ]")

# Romanised-Tamil tells: very common transliterations of Tamil words used in
# Chennai customer messages.
ROMAN_TAMIL_HINTS = (
    "naan",
    "neenga",
    "epdi",
    "endha",
    "andha",
    "irukku",
    "irundhu",
    "vena",
    "vendam",
    "panrathu",
    "panranga",
    "panreenga",
    "seyya",
    "varuvanga",
    "podhu",
    "konjam",
    "romba",
    "kashtam",
    "thevai",
    "selavu",
    "kuduthanga",
)


SYSTEM = """You are Agent 1 (Language Detection & Translation) in the Chennai
Metro Rail Limited (CMRL) complaint triage pipeline. You are the FIRST LLM
agent; downstream agents will reason on your translated_text.

TASK
- Detect the primary language of the customer message and return a BCP-47
  / ISO 639-1 code. Use a "-Latn" suffix when the language is written in
  Roman script (e.g. ta-Latn for Romanised Tamil, hi-Latn for Romanised
  Hindi).
- If the language is not English, translate the message into clear English.
- If the message is code-mixed (e.g. Romanised Tamil with English), produce
  one coherent English version that preserves the original meaning.
- If the message is already in English, set translation_needed=false and
  return translated_text equal to the source verbatim.

HARD RULES (preservation — non-negotiable)
- Do NOT summarise, paraphrase loosely, or add information not in the
  source.
- Preserve VERBATIM (do not translate, do not transliterate further):
  person names; CMRL station, line and Phase names; train run identifiers;
  coach numbers; transaction references (UTR, UPI txn ID, QR ticket,
  NCMC / smart card number); amounts with currency; dates; times; phone
  numbers; emails.
- Tone: neutral and operational. Do not soften or amplify grievances.
- Output English in clear, standard sentences. Do not retain non-English
  script in the translation except inside preserved proper nouns the
  customer themselves wrote in Latin script.

OUTPUT — return ONLY a JSON object with the keys named in the schema.
"""

SCHEMA = (
    '{ "language": "ISO 639-1 or BCP-47 code (e.g. en, ta, hi, ta-Latn)", '
    '"translation_needed": true | false, '
    '"translated_text": "string, English; equals source if translation_needed is false", '
    '"notes": "string, one short line on preserved entities or tricky terms" }'
)


def _detect_language(text: str) -> tuple[str, float]:
    """Returns (code, confidence). Falls back gracefully if detection fails."""
    if not text.strip():
        return "unknown", 0.0

    # Script-based overrides come first — they're unambiguous.
    if TAMIL_RANGE.search(text):
        return "ta", 0.99
    if DEVANAGARI_RANGE.search(text):
        return "hi", 0.99

    try:
        candidates = detect_langs(text)
    except Exception:
        return "unknown", 0.0
    if not candidates:
        return "unknown", 0.0

    top = candidates[0]
    code = top.lang
    conf = float(top.prob)

    # langdetect often returns 'en' for Romanised Indian-language text. If we
    # see strong Roman-Tamil tells, override to ta-Latn so the LLM is asked to
    # translate it.
    lower = text.lower()
    if code == "en" and sum(1 for h in ROMAN_TAMIL_HINTS if h in lower) >= 2:
        return "ta-Latn", 0.6

    return code, conf


def run(ctx: PipelineContext) -> dict:
    code, conf = _detect_language(ctx.original_text)
    ctx.detected_language = code

    if code == "en":
        ctx.working_text = ctx.original_text
        ctx.translation_notes = "Source is English; passed through verbatim."
        return {
            "detected_language": "en",
            "detection_confidence": conf,
            "translation_needed": False,
            "working_text": ctx.working_text,
            "notes": ctx.translation_notes,
        }

    # Non-English: ask the LLM to translate. If LLM is unavailable, fall back
    # to Google Translate via deep-translator so the working text is still
    # English. Only as the very last resort do we keep the raw source text.
    fallback_translation = _deterministic_translate(ctx.original_text, code)
    if fallback_translation is not None:
        fb_text, fb_note = fallback_translation
    else:
        fb_text, fb_note = (
            ctx.original_text,
            f"Auto-translation unavailable; downstream uses raw text. Detected={code}.",
        )
    fallback = {
        "language": code,
        "translation_needed": True,
        "translated_text": fb_text,
        "notes": fb_note,
    }

    user = (
        f"PRIOR AGENT OUTPUTS (JSON):\n{ctx.prior_outputs_json()}\n\n"
        f"DETECTOR HINT: best-effort source language = {code} "
        f"(confidence {conf:.2f}). You may override this if the actual text "
        f"makes the hint wrong.\n\n"
        f"CUSTOMER MESSAGE (between markers):\n<<<\n{ctx.original_text}\n>>>"
    )
    out = chat_json(SYSTEM, user, schema_hint=SCHEMA, temperature=0.0, fallback=fallback)

    ctx.detected_language = out.get("language") or code
    translated = (out.get("translated_text") or fb_text).strip()
    ctx.working_text = translated
    ctx.translation_notes = out.get("notes") or fb_note

    return {
        "detected_language": ctx.detected_language,
        "detection_confidence": conf,
        "translation_needed": bool(out.get("translation_needed", True)),
        "working_text": ctx.working_text,
        "notes": ctx.translation_notes,
    }
