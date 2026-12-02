"""Tests for free Voice-to-Text (STT) dictation and smart Task/Project field extraction."""

from datetime import date, timedelta
import io
import math
import struct
import wave

from app.modules.ai import stt
from .helpers import ABC, API, eid


def _make_sine_wav(duration_sec: float = 0.6, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        total = int(duration_sec * sample_rate)
        for i in range(total):
            sample = int(12000 * math.sin(2 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def test_stt_rbac_and_audio_validation(client, as_user):
    wav = _make_sine_wav(0.3)

    # Regular employee without task.create/assign/project.manage cannot call /ai/transcribe
    forbid = client.post(
        f"{API}/ai/transcribe",
        headers=as_user("hr1"),
        files={"file": ("dictation.wav", wav, "audio/wav")},
        data={"mode": "smart", "target_type": "task"},
    )
    assert forbid.status_code == 403

    # Fake non-audio file is rejected with 415
    bad = client.post(
        f"{API}/ai/transcribe",
        headers=as_user("owner"),
        files={"file": ("spoof.webm", b"definitely-not-audio", "audio/webm")},
        data={"mode": "raw", "target_type": "task"},
    )
    assert bad.status_code == 415


def test_transcribe_endpoint_populates_task_fields_and_creates_task(client, as_user, seeded, monkeypatch):
    wav = _make_sine_wav(0.5)
    spoken = (
        "Title Fix HRMS biometric timeout. "
        "Description Resolve API connection reset during morning employee check-in. "
        "Special note Test on staging before rollout. "
        "Priority high due tomorrow."
    )

    # Stub faster-whisper model call and external LLM calls so test is fast & deterministic offline
    monkeypatch.setattr(stt, "_transcribe_faster_whisper", lambda *_args, **_kw: (spoken, "en"))
    monkeypatch.setattr("app.modules.ai.provider.call_gemini_api", lambda *_args, **_kw: None)
    monkeypatch.setattr("app.modules.ai.provider.call_openrouter_api", lambda *_args, **_kw: None)

    for role_user in ("owner", "ceo", "manager"):
        res = client.post(
            f"{API}/ai/transcribe",
            headers=as_user(role_user),
            files={"file": ("voice.wav", wav, "audio/wav")},
            data={"mode": "smart", "target_type": "task"},
        )
        assert res.status_code == 200, f"{role_user} failed: {res.text}"
        body = res.json()
        assert body["text"] == spoken
        assert body["engine"] == "faster-whisper"
        fields = body["fields"]
        assert "Fix HRMS biometric timeout" in (fields["title"] or "")
        assert "Resolve API connection reset" in (fields["description"] or "")
        assert "Test on staging before rollout" in (fields["special_note"] or "")
        assert fields["priority"] == "high"
        assert fields["due_date"] == (date.today() + timedelta(days=1)).isoformat()

    # Founder takes transcribed fields, selects assignee, and creates task via standard workflow
    fields = client.post(
        f"{API}/ai/transcribe",
        headers=as_user("owner"),
        files={"file": ("voice.wav", wav, "audio/wav")},
        data={"mode": "smart", "target_type": "task"},
    ).json()["fields"]

    abc_id = eid(seeded, ABC)
    created = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={
            "title": fields["title"],
            "description": fields["description"],
            "special_note": fields["special_note"],
            "priority": fields["priority"],
            "due_date": fields["due_date"],
            "assignee_id": abc_id,
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()["task"]
    assert task["title"] == fields["title"]
    assert task["special_note"] == fields["special_note"]
    assert task["assignee"]["id"] == abc_id


def test_parse_transcript_project_and_mobile_formats(client, as_user, monkeypatch):
    monkeypatch.setattr("app.modules.ai.provider.call_gemini_api", lambda *_args, **_kw: None)
    monkeypatch.setattr("app.modules.ai.provider.call_openrouter_api", lambda *_args, **_kw: None)

    res = client.post(
        f"{API}/ai/parse-transcript",
        headers=as_user("ceo"),
        json={
            "transcript": (
                "Project name Elala Mobile Revamp. "
                "Description Rebuild checkout flow and offline cart sync. "
                "Expected result Published iOS and Android beta builds. "
                "Special note Coordinate with QA lead. "
                "Priority urgent due next week."
            ),
            "target_type": "project",
        },
    )
    assert res.status_code == 200, res.text
    f = res.json()["fields"]
    assert f["title"] == "Elala Mobile Revamp"
    assert "Rebuild checkout flow" in f["description"]
    assert "Published iOS and Android beta builds" in (f["expected_result"] or "")
    assert "Coordinate with QA lead" in (f["special_note"] or "")
    assert f["priority"] == "critical"
    assert f["due_date"] == (date.today() + timedelta(days=7)).isoformat()

    # Mobile .3gp and .flac formats are accepted by both voice-notes and transcribe
    threegp = b"\x00\x00\x00\x18ftyp3gp5" + b"\x00" * 32
    flac = b"fLaC\x00\x00\x00\x22" + b"\x00" * 40
    assert client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("android.3gp", threegp, "audio/3gpp")},
        data={"purpose": "description"},
    ).status_code == 201
    assert client.post(
        f"{API}/voice-notes",
        headers=as_user("owner"),
        files={"file": ("studio.flac", flac, "audio/flac")},
        data={"purpose": "special_note"},
    ).status_code == 201


def test_faster_whisper_library_importable():
    import faster_whisper
    import av

    assert hasattr(faster_whisper, "WhisperModel")
    assert hasattr(av, "__version__")


def test_pyav_audio_decoder_handles_wav_and_webm_without_metadata_errors():
    import av
    import numpy as np
    from app.modules.ai.stt import _decode_audio_to_pcm16k

    wav_arr = _decode_audio_to_pcm16k(_make_sine_wav(duration_sec=0.25))
    assert wav_arr.dtype == np.float32
    assert wav_arr.ndim == 1
    assert len(wav_arr) == 4000

    # Mux a short Opus WebM container via PyAV (mirrors browser MediaRecorder output)
    buf_webm = io.BytesIO()
    with av.open(buf_webm, mode="w", format="webm") as out:
        stream = out.add_stream("libopus", rate=48000, layout="mono")
        samples = (np.sin(2 * np.pi * 440 * np.arange(9600) / 48000) * 8000).astype(np.int16)
        for start in range(0, len(samples), 960):
            frame = av.AudioFrame.from_ndarray(samples[start : start + 960].reshape(1, -1), format="s16", layout="mono")
            frame.sample_rate = 48000
            for pkt in stream.encode(frame):
                out.mux(pkt)
        for pkt in stream.encode(None):
            out.mux(pkt)

    webm_arr = _decode_audio_to_pcm16k(buf_webm.getvalue())
    assert webm_arr.dtype == np.float32
    assert webm_arr.ndim == 1
    assert 2000 <= len(webm_arr) <= 4000
