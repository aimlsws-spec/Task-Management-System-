"""Free speech-to-text transcription and structured task/project field extraction.

Primary engine: local `faster-whisper` (MIT, zero API costs, decodes mobile & web audio formats via bundled PyAV).
Fallback engine: Google Gemini Free Multimodal API (`inline_data` audio) when configured.
"""

from __future__ import annotations

import base64
import io
import logging
import re
import threading
from datetime import date, timedelta
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError
from app.modules.ai import provider
from app.modules.ai.models import CompanyKnowledge

log = logging.getLogger("tms.ai.stt")

_model_lock = threading.Lock()
_cached_model: Any = None
_cached_model_name: str | None = None


def _get_whisper_model(model_name: str):
    """Lazily load and cache the CTranslate2 Whisper model on CPU."""
    global _cached_model, _cached_model_name
    with _model_lock:
        if _cached_model is not None and _cached_model_name == model_name:
            return _cached_model
        from faster_whisper import WhisperModel

        _cached_model = WhisperModel(model_name, device="cpu", compute_type="int8")
        _cached_model_name = model_name
        return _cached_model


def _decode_audio_to_pcm16k(data: bytes) -> Any:
    """Decode any browser/mobile audio container (.webm, .m4a, .mp3, .ogg, .wav, .3gp, .flac) to 16 kHz mono float32.
    Decodes directly via PyAV without passing removed kwargs like metadata_errors (PyAV 19+ compatibility)."""
    import av
    import numpy as np

    chunks: list[np.ndarray] = []
    with av.open(io.BytesIO(data), mode="r") as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            return np.zeros(0, dtype=np.float32)
        resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in container.decode(audio_streams[0]):
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray().reshape(-1))
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def _transcribe_faster_whisper(data: bytes, ext: str, model_name: str, language: str | None) -> tuple[str, str]:
    audio_arr = _decode_audio_to_pcm16k(data)
    if audio_arr.size == 0:
        return "", (language.strip() if language and language.strip() else "en")
    model = _get_whisper_model(model_name)
    lang_arg = language.strip() if language and language.strip() else None
    segments, info = model.transcribe(audio_arr, language=lang_arg, vad_filter=True)
    text = " ".join((seg.text or "").strip() for seg in segments if (seg.text or "").strip()).strip()
    detected_lang = getattr(info, "language", None) or (lang_arg or "en")
    return text, detected_lang


def _transcribe_gemini(data: bytes, mime_type: str, api_key: str, model: str) -> tuple[str, str] | None:
    if not api_key:
        return None
    models_to_try = [m for m in (model, "gemini-3-flash-preview", "gemini-2.0-flash") if m]
    models_to_try = list(dict.fromkeys(models_to_try))

    b64 = base64.b64encode(data).decode("ascii")
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            "Transcribe this audio recording accurately into clean written text. "
                            "Preserve product names, technical terms, dates, and numbers verbatim. "
                            "Return JSON: {\"text\": \"...\", \"language\": \"en\"}"
                        )
                    },
                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                ],
            }
        ],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1, "maxOutputTokens": 2048},
    }

    for m in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, json=payload)
                if resp.status_code == 200:
                    body = resp.json()
                    cands = body.get("candidates", [])
                    parts = cands[0].get("content", {}).get("parts", []) if cands else []
                    raw = parts[0].get("text", "") if parts else ""
                    parsed = provider._parse_llm_json(raw)
                    if parsed and "text" in parsed:
                        return str(parsed.get("text") or "").strip(), str(parsed.get("language") or "en")
                else:
                    log.warning("Gemini STT (%s) returned %s: %s", m, resp.status_code, resp.text[:150])
        except Exception as exc:
            log.warning("Gemini STT (%s) failed: %s", m, exc)
    return None


def transcribe_audio(data: bytes, ext: str, mime_type: str) -> dict[str, str]:
    """Convert recorded audio bytes into text using local faster-whisper with Gemini multimodal fallback."""
    settings = get_settings()
    pref = (settings.stt_provider or "auto").lower().strip()

    last_err: Exception | None = None
    if pref in ("auto", "faster_whisper"):
        try:
            text, lang = _transcribe_faster_whisper(data, ext, settings.whisper_model or "base", settings.whisper_language)
            return {"text": text, "language": lang, "engine": "faster-whisper"}
        except Exception as exc:
            last_err = exc
            log.warning("faster-whisper transcription failed (%s); checking Gemini fallback", exc)

    if pref in ("auto", "gemini") and settings.gemini_api_key:
        gem = _transcribe_gemini(data, mime_type, settings.gemini_api_key, settings.ai_gemini_model)
        if gem is not None:
            return {"text": gem[0], "language": gem[1], "engine": "gemini-audio"}

    if pref == "gemini" and not settings.gemini_api_key:
        raise AppError("STT_UNAVAILABLE", "Gemini STT is selected but TMS_GEMINI_API_KEY is not configured.", 503)

    raise AppError(
        "STT_UNAVAILABLE",
        f"Speech-to-text could not run on the server ({last_err or 'no engine configured'}). "
        "Please check faster-whisper or set TMS_GEMINI_API_KEY.",
        503,
    )


def _infer_due_date(text: str, today: date | None = None) -> str | None:
    ref = today or date.today()
    low = text.lower()
    if m := re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", low):
        return m.group(1)
    if "day after tomorrow" in low:
        return (ref + timedelta(days=2)).isoformat()
    if "tomorrow" in low:
        return (ref + timedelta(days=1)).isoformat()
    if "today" in low:
        return ref.isoformat()
    if "next week" in low:
        return (ref + timedelta(days=7)).isoformat()
    if m := re.search(r"\bin\s+(\d{1,2})\s+days?\b", low):
        return (ref + timedelta(days=int(m.group(1)))).isoformat()
    weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for idx, day_name in enumerate(weekdays):
        if re.search(rf"\b(?:by|on|next)?\s*{day_name}\b", low):
            delta = (idx - ref.weekday()) % 7
            if delta == 0:
                delta = 7
            return (ref + timedelta(days=delta)).isoformat()
    return None


def _infer_priority(text: str) -> str | None:
    low = text.lower()
    for level in ("critical", "urgent", "high", "medium", "low"):
        if re.search(rf"\b{level}\s*(?:priority)?\b|\bpriority\s*(?:is|=|:)?\s*{level}\b", low):
            return "critical" if level == "urgent" else level
    return None


def heuristic_extract_fields(transcript: str, target_type: str = "task") -> dict[str, str | None]:
    """Deterministic zero-dependency extractor converting spoken transcript into structured form fields."""
    clean = re.sub(r"\s+", " ", (transcript or "").strip())
    if not clean:
        return {
            "title": None,
            "description": None,
            "special_note": None,
            "expected_result": None,
            "priority": None,
            "due_date": None,
        }

    priority = _infer_priority(clean)
    due_date = _infer_due_date(clean)

    title: str | None = None
    description: str | None = None
    special_note: str | None = None
    expected_result: str | None = None

    # Detect explicit spoken section labels (case-insensitive)
    label_pat = re.compile(
        r"\b(?P<label>title|project\s+name|task\s+name|description|details|about|special\s+notes?|instructions?|expected\s+result|expected\s+outcome)\b\s*(?:is|:|-)?\s*",
        re.IGNORECASE,
    )
    matches = list(label_pat.finditer(clean))
    if matches:
        sections: dict[str, str] = {}
        preamble = clean[: matches[0].start()].strip(" .,;:-")
        for idx, m in enumerate(matches):
            lbl = re.sub(r"\s+", " ", m.group("label").lower())
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(clean)
            val = clean[m.end() : end].strip(" .,;:-")
            if val:
                sections[lbl] = val
        title = sections.get("title") or sections.get("project name") or sections.get("task name") or (preamble[:120] if preamble else None)
        description = sections.get("description") or sections.get("details") or sections.get("about")
        special_note = sections.get("special note") or sections.get("special notes") or sections.get("instruction") or sections.get("instructions")
        expected_result = sections.get("expected result") or sections.get("expected outcome")

    if title is None and description is None:
        # Free-form dictation: derive a concise title from the first sentence/clause and keep full clean text in description.
        stripped = re.sub(
            r"^(?:create|assign|add|make|start)\s+(?:a|an|new)?\s*(?:(?:critical|urgent|high|medium|low)\s+priority\s+)?(?:task|project)\s*(?:called|named|titled|about|for|to)?\s*",
            "",
            clean,
            flags=re.IGNORECASE,
        ).strip()
        first_sentence = re.split(r"[.!?]+|\band\b(?=\s+(?:special\s+note|note|also|make\s+sure))", stripped, maxsplit=1)[0].strip()
        if len(first_sentence) > 95:
            words = first_sentence.split()
            title = " ".join(words[:10]).rstrip(",.;:")
        else:
            title = first_sentence[:140] or clean[:100]
        description = clean
    elif title and not description:
        description = title if len(clean) == len(title) else clean

    if target_type == "task":
        expected_result = None

    return {
        "title": title,
        "description": description,
        "special_note": special_note,
        "expected_result": expected_result,
        "priority": priority,
        "due_date": due_date,
    }


def extract_fields_from_transcript(
    transcript: str,
    *,
    target_type: str = "task",
    known_entities: list[CompanyKnowledge] | None = None,
) -> dict[str, str | None]:
    """Use free Gemini/OpenRouter (when available) with heuristic fallback to extract clean Task/Project fields."""
    clean = (transcript or "").strip()
    if not clean:
        return heuristic_extract_fields("", target_type)

    known_ctx = ", ".join(f"{e.entity_name} ({e.description})" for e in (known_entities or [])[:12])
    today_iso = date.today().isoformat()
    sys_prompt = (
        "You convert spoken voice dictation into clean structured fields for an enterprise Task Management System. "
        f"Today's date is {today_iso}. Target form type: {target_type}. "
        + (f"Known company products/terms: {known_ctx}. " if known_ctx else "")
        + "Return ONLY JSON with keys: title, description, special_note, expected_result, priority, due_date. "
        "Rules: "
        "- title: crisp actionable title (max 120 chars). "
        "- description: clear, grammatical full description from the speech. "
        "- special_note: constraints, warnings, or instructions if mentioned, else null. "
        "- expected_result: for projects only if mentioned, else null. "
        "- priority: one of 'critical', 'high', 'medium', 'low', or null if unmentioned. "
        "- due_date: YYYY-MM-DD if a date/relative day like tomorrow is mentioned, else null."
    )
    user_prompt = f"Spoken transcript:\n{clean}"

    settings = get_settings()
    parsed = None
    if settings.gemini_api_key:
        parsed = provider.call_gemini_api(sys_prompt, user_prompt, settings.gemini_api_key, settings.ai_gemini_model)
    if not parsed and settings.openrouter_api_key:
        parsed = provider.call_openrouter_api(sys_prompt, user_prompt, settings.openrouter_api_key, settings.ai_openrouter_models)

    base = heuristic_extract_fields(clean, target_type=target_type)
    if isinstance(parsed, dict):
        prio = str(parsed.get("priority") or "").lower().strip()
        valid_prio = prio if prio in ("critical", "high", "medium", "low") else base["priority"]
        due_raw = str(parsed.get("due_date") or "").strip()
        valid_due = due_raw if re.match(r"^20\d{2}-\d{2}-\d{2}$", due_raw) else base["due_date"]
        return {
            "title": (str(parsed.get("title") or "").strip()[:200] or base["title"]),
            "description": (str(parsed.get("description") or "").strip() or base["description"]),
            "special_note": (str(parsed.get("special_note") or "").strip() or base["special_note"]),
            "expected_result": (
                (str(parsed.get("expected_result") or "").strip() or base["expected_result"])
                if target_type == "project"
                else None
            ),
            "priority": valid_prio,
            "due_date": valid_due,
        }
    return base
