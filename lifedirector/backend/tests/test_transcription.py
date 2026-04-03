"""Test Suite 3 — Whisper Transcription Service (Phase 3)."""
from __future__ import annotations

import asyncio
import io
import os
import struct
import tempfile
import wave
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.models import AudioTranscript, JournalEntry, User
from lifedirector.services.transcription import (
    FFmpegError,
    TranscriptionService,
    UnsupportedFormatError,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_wav_bytes(duration_seconds: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a minimal valid WAV file (silence)."""
    n_samples = int(sample_rate * duration_seconds)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{n_samples}h", *([0] * n_samples)))
    return buf.getvalue()


SAMPLE_WHISPER_RESPONSE = {
    "text": "Today was a good day.",
    "segments": [
        {
            "id": 0,
            "start": 0.0,
            "end": 2.5,
            "text": "Today was a good day.",
            "no_speech_prob": 0.05,
            "words": [
                {"word": "Today", "start": 0.0, "end": 0.4},
                {"word": "was", "start": 0.5, "end": 0.7},
                {"word": "a", "start": 0.8, "end": 0.9},
                {"word": "good", "start": 1.0, "end": 1.3},
                {"word": "day.", "start": 1.4, "end": 2.0},
            ],
        }
    ],
    "language": "en",
}

SILENCE_WHISPER_RESPONSE = {
    "text": "",
    "segments": [],
    "language": "en",
}


# ── Unit tests for TranscriptionService._parse_response ───────────────────────

def test_parse_response_extracts_text() -> None:
    svc = TranscriptionService()
    result = svc._parse_response(SAMPLE_WHISPER_RESPONSE)
    assert result["text"] == "Today was a good day."
    assert result["is_silent"] is False


def test_parse_response_extracts_word_timestamps() -> None:
    svc = TranscriptionService()
    result = svc._parse_response(SAMPLE_WHISPER_RESPONSE)
    assert len(result["word_timestamps"]) == 5
    assert result["word_timestamps"][0] == {"word": "Today", "start": 0.0, "end": 0.4}


def test_parse_response_computes_confidence() -> None:
    svc = TranscriptionService()
    result = svc._parse_response(SAMPLE_WHISPER_RESPONSE)
    # confidence = 1 - no_speech_prob = 1 - 0.05 = 0.95
    assert result["confidence"] == pytest.approx(0.95, abs=0.01)


def test_parse_response_silence_sets_confidence_zero() -> None:
    svc = TranscriptionService()
    result = svc._parse_response(SILENCE_WHISPER_RESPONSE)
    assert result["is_silent"] is True
    assert result["confidence"] == 0.0
    assert result["text"] == ""
    assert result["word_timestamps"] == []


def test_parse_response_duration_from_last_segment() -> None:
    svc = TranscriptionService()
    result = svc._parse_response(SAMPLE_WHISPER_RESPONSE)
    assert result["duration_seconds"] == 2.5


# ── FFmpeg conversion ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_ffmpeg_converts_wav_successfully(tmp_path) -> None:
    """Write a real WAV file and verify ffmpeg converts it without error."""
    input_wav = tmp_path / "input.wav"
    input_wav.write_bytes(make_wav_bytes())

    svc = TranscriptionService()
    output_path = await svc._convert_to_wav(str(input_wav))

    try:
        assert os.path.exists(output_path)
        assert output_path.endswith(".wav")
    finally:
        if os.path.exists(output_path):
            os.unlink(output_path)


@pytest.mark.asyncio
async def test_ffmpeg_failure_raises_ffmpeg_error(tmp_path) -> None:
    """Pass a corrupt file to ffmpeg and expect FFmpegError."""
    bad_file = tmp_path / "corrupt.mp3"
    bad_file.write_bytes(b"this is not audio data at all 12345")

    svc = TranscriptionService()
    with pytest.raises(FFmpegError):
        await svc._convert_to_wav(str(bad_file))


def test_unsupported_format_raises_error(tmp_path) -> None:
    """Non-audio extensions should raise UnsupportedFormatError before ffmpeg runs."""
    svc = TranscriptionService()

    # _run checks extension synchronously before spawning ffmpeg
    import asyncio

    async def _run():
        bad = tmp_path / "clip.pdf"
        bad.write_bytes(b"PDF content")
        await svc._run(str(bad), entry_id=1)

    with pytest.raises(UnsupportedFormatError):
        asyncio.get_event_loop().run_until_complete(_run())


# ── Temp file cleanup ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_temp_files_cleaned_up_after_transcription(tmp_path) -> None:
    """Even when Whisper call fails, the temp WAV must be deleted."""
    input_wav = tmp_path / "input.wav"
    input_wav.write_bytes(make_wav_bytes())

    svc = TranscriptionService()
    created_tmp: list[str] = []

    original_convert = svc._convert_to_wav

    async def spy_convert(path: str) -> str:
        result = await original_convert(path)
        created_tmp.append(result)
        return result

    svc._convert_to_wav = spy_convert  # type: ignore[method-assign]

    # Make Whisper call fail
    with patch.object(svc, "_call_whisper", side_effect=Exception("Whisper down")):
        with pytest.raises(Exception, match="Whisper down"):
            await svc._run(str(input_wav), entry_id=1)

    # Temp file must be gone
    for p in created_tmp:
        assert not os.path.exists(p), f"Temp file not cleaned up: {p}"


# ── Full pipeline (Whisper mocked) ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_transcribe_short_wav_returns_text(
    db_session: AsyncSession, tmp_path
) -> None:
    # Seed a user and entry with audio
    from lifedirector.models import User

    user = User(id=1, name="T", email="t@t.com", hashed_password="h", preferences={})
    db_session.add(user)
    await db_session.flush()

    entry = JournalEntry(user_id=1, raw_text=None, tags=[], audio_path="1/test.wav")
    db_session.add(entry)
    await db_session.flush()

    # Write a real WAV to the expected audio_dir path
    from lifedirector.config import get_settings
    settings = get_settings()
    audio_abs = os.path.join(settings.audio_dir, "1/test.wav")
    os.makedirs(os.path.dirname(audio_abs), exist_ok=True)
    with open(audio_abs, "wb") as f:
        f.write(make_wav_bytes())

    svc = TranscriptionService()
    with patch.object(svc, "_call_whisper", return_value=SAMPLE_WHISPER_RESPONSE):
        await svc.transcribe_entry(entry.id, db_session)

    from sqlalchemy import select as sa_select
    result = await db_session.execute(
        sa_select(AudioTranscript).where(AudioTranscript.entry_id == entry.id)
    )
    transcript = result.scalar_one()
    assert transcript.transcript == "Today was a good day."
    assert transcript.is_silent is False
    assert transcript.confidence > 0.0


@pytest.mark.asyncio
async def test_transcription_stored_in_db(db_session: AsyncSession, tmp_path) -> None:
    from lifedirector.models import User

    user = User(id=2, name="U", email="u@u.com", hashed_password="h", preferences={})
    db_session.add(user)
    await db_session.flush()

    entry = JournalEntry(user_id=2, raw_text=None, tags=[], audio_path="2/stored.wav")
    db_session.add(entry)
    await db_session.flush()

    from lifedirector.config import get_settings
    settings = get_settings()
    audio_abs = os.path.join(settings.audio_dir, "2/stored.wav")
    os.makedirs(os.path.dirname(audio_abs), exist_ok=True)
    with open(audio_abs, "wb") as f:
        f.write(make_wav_bytes())

    svc = TranscriptionService()
    with patch.object(svc, "_call_whisper", return_value=SAMPLE_WHISPER_RESPONSE):
        await svc.transcribe_entry(entry.id, db_session)

    from sqlalchemy import select as sa_select
    r = await db_session.execute(
        sa_select(AudioTranscript).where(AudioTranscript.entry_id == entry.id)
    )
    t = r.scalar_one()
    assert t is not None
    assert len(t.word_timestamps) == 5


@pytest.mark.asyncio
async def test_transcribe_silence_sets_confidence_zero(
    db_session: AsyncSession,
) -> None:
    from lifedirector.models import User

    user = User(id=3, name="S", email="s@s.com", hashed_password="h", preferences={})
    db_session.add(user)
    await db_session.flush()

    entry = JournalEntry(user_id=3, raw_text=None, tags=[], audio_path="3/silence.wav")
    db_session.add(entry)
    await db_session.flush()

    from lifedirector.config import get_settings
    settings = get_settings()
    audio_abs = os.path.join(settings.audio_dir, "3/silence.wav")
    os.makedirs(os.path.dirname(audio_abs), exist_ok=True)
    with open(audio_abs, "wb") as f:
        f.write(make_wav_bytes())

    svc = TranscriptionService()
    with patch.object(svc, "_call_whisper", return_value=SILENCE_WHISPER_RESPONSE):
        await svc.transcribe_entry(entry.id, db_session)

    from sqlalchemy import select as sa_select
    r = await db_session.execute(
        sa_select(AudioTranscript).where(AudioTranscript.entry_id == entry.id)
    )
    t = r.scalar_one()
    assert t.is_silent is True
    assert t.confidence == 0.0
    assert t.transcript == ""


# ── SSE event emitted ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_sse_event_emitted_on_completion(db_session: AsyncSession) -> None:
    from lifedirector.models import User
    from lifedirector.services.sse import sse_manager

    user = User(id=4, name="E", email="e@e.com", hashed_password="h", preferences={})
    db_session.add(user)
    await db_session.flush()

    entry = JournalEntry(user_id=4, raw_text=None, tags=[], audio_path="4/event.wav")
    db_session.add(entry)
    await db_session.flush()

    from lifedirector.config import get_settings
    settings = get_settings()
    audio_abs = os.path.join(settings.audio_dir, "4/event.wav")
    os.makedirs(os.path.dirname(audio_abs), exist_ok=True)
    with open(audio_abs, "wb") as f:
        f.write(make_wav_bytes())

    # Subscribe a queue before running transcription
    q = sse_manager.subscribe(user_id=4)

    svc = TranscriptionService()
    with patch.object(svc, "_call_whisper", return_value=SAMPLE_WHISPER_RESPONSE):
        await svc.transcribe_entry(entry.id, db_session)

    # SSE event should have been queued
    assert not q.empty(), "Expected SSE event in queue after transcription"
    import json
    event = json.loads(q.get_nowait())
    assert event["event"] == "transcription.complete"
    assert event["data"]["entry_id"] == entry.id

    sse_manager.unsubscribe(4, q)
