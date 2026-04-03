"""
TranscriptionService — wraps the Whisper ASR HTTP service (onerahmet/openai-whisper-asr-webservice).

Flow:
  1. Receive relative audio path (stored on disk)
  2. ffmpeg: convert to 16kHz mono WAV in a temp file
  3. POST to Whisper ASR API
  4. Parse transcript + word timestamps + confidence
  5. Handle silence gracefully
  6. Persist AudioTranscript to DB
  7. Emit SSE event `transcription.complete`
  8. Clean up temp WAV
"""
from __future__ import annotations

import asyncio
import os
import tempfile
import uuid
from pathlib import Path

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.config import get_settings
from lifedirector.models.audio_transcript import AudioTranscript
from lifedirector.models.journal_entry import JournalEntry
from lifedirector.services.sse import sse_manager

log = structlog.get_logger()
settings = get_settings()

# Audio formats accepted upstream (before ffmpeg conversion)
SUPPORTED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".webm", ".ogg", ".flac"}


class TranscriptionError(Exception):
    pass


class UnsupportedFormatError(TranscriptionError):
    pass


class FFmpegError(TranscriptionError):
    pass


class TranscriptionService:
    def __init__(self, whisper_url: str | None = None) -> None:
        self._whisper_url = whisper_url or settings.whisper_asr_url

    # ── Public entry point ────────────────────────────────────────────────────

    async def transcribe_entry(self, entry_id: int, db: AsyncSession) -> None:
        """
        Called as a background task after a journal entry with audio is created.
        Fetches the entry, runs transcription, stores result, emits SSE.
        Never raises — all errors are logged and stored gracefully.
        """
        log.info("transcription_start", entry_id=entry_id)
        try:
            result = await db.execute(
                select(JournalEntry).where(JournalEntry.id == entry_id)
            )
            entry = result.scalar_one_or_none()

            if entry is None or entry.audio_path is None:
                log.warning("transcription_skipped_no_audio", entry_id=entry_id)
                return

            abs_audio_path = os.path.join(settings.audio_dir, entry.audio_path)
            transcript = await self._run(abs_audio_path, entry_id)

            # Upsert: replace if a previous attempt exists
            existing = await db.execute(
                select(AudioTranscript).where(AudioTranscript.entry_id == entry_id)
            )
            record = existing.scalar_one_or_none()
            if record is None:
                record = AudioTranscript(entry_id=entry_id)
                db.add(record)

            record.transcript = transcript["text"]
            record.word_timestamps = transcript["word_timestamps"]
            record.confidence = transcript["confidence"]
            record.duration_seconds = transcript["duration_seconds"]
            record.is_silent = transcript["is_silent"]

            await db.commit()
            log.info("transcription_complete", entry_id=entry_id, is_silent=record.is_silent)

            await sse_manager.emit(
                user_id=entry.user_id,
                event="transcription.complete",
                data={
                    "entry_id": entry_id,
                    "transcript": record.transcript,
                    "is_silent": record.is_silent,
                    "confidence": record.confidence,
                },
            )

        except Exception as exc:
            log.error("transcription_failed", entry_id=entry_id, error=str(exc))
            await sse_manager.emit(
                user_id=0,  # best-effort; user_id unknown on hard failure
                event="transcription.error",
                data={"entry_id": entry_id, "error": str(exc)},
            )

    # ── Internal pipeline ─────────────────────────────────────────────────────

    async def _run(self, abs_audio_path: str, entry_id: int) -> dict:
        """Convert → transcribe → parse → return structured result."""
        ext = Path(abs_audio_path).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise UnsupportedFormatError(f"Unsupported audio format: {ext}")

        wav_path: str | None = None
        try:
            wav_path = await self._convert_to_wav(abs_audio_path)
            raw = await self._call_whisper(wav_path)
            return self._parse_response(raw)
        finally:
            # Always clean up temp WAV regardless of success/failure
            if wav_path and os.path.exists(wav_path):
                try:
                    os.unlink(wav_path)
                    log.debug("temp_wav_deleted", path=wav_path)
                except OSError as e:
                    log.warning("temp_wav_delete_failed", path=wav_path, error=str(e))

    async def _convert_to_wav(self, input_path: str) -> str:
        """
        Use ffmpeg to convert any audio to 16kHz mono WAV.
        Raises FFmpegError with captured stderr on non-zero exit.
        """
        tmp_path = os.path.join(tempfile.gettempdir(), f"ld_whisper_{uuid.uuid4().hex}.wav")

        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-y",                    # overwrite without prompt
            "-i", input_path,
            "-ar", "16000",          # 16kHz sample rate
            "-ac", "1",              # mono
            "-f", "wav",
            tmp_path,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )

        _, stderr_bytes = await proc.communicate()

        if proc.returncode != 0:
            stderr_text = stderr_bytes.decode(errors="replace")
            raise FFmpegError(
                f"ffmpeg exited with code {proc.returncode}. stderr: {stderr_text[:500]}"
            )

        log.debug("ffmpeg_converted", input=input_path, output=tmp_path)
        return tmp_path

    async def _call_whisper(self, wav_path: str) -> dict:
        """POST the WAV file to the Whisper ASR service. Returns raw JSON."""
        url = f"{self._whisper_url}/asr"
        params = {
            "task": "transcribe",
            "language": settings.whisper_language,
            "output": "json",
            "word_timestamps": "true",
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            with open(wav_path, "rb") as f:
                response = await client.post(
                    url,
                    params=params,
                    files={"audio_file": ("audio.wav", f, "audio/wav")},
                )

        if response.status_code != 200:
            raise TranscriptionError(
                f"Whisper ASR returned {response.status_code}: {response.text[:300]}"
            )

        return response.json()

    def _parse_response(self, raw: dict) -> dict:
        """
        Parse Whisper ASR response into a normalised dict.
        Handles silence (empty transcript) gracefully.
        """
        text: str = (raw.get("text") or "").strip()
        segments: list = raw.get("segments") or []

        # Silence detection
        is_silent = len(text) == 0

        # Word-level timestamps (available when word_timestamps=true)
        word_timestamps: list[dict] = []
        for seg in segments:
            for word_info in seg.get("words") or []:
                word_timestamps.append({
                    "word": word_info.get("word", "").strip(),
                    "start": round(float(word_info.get("start", 0)), 3),
                    "end": round(float(word_info.get("end", 0)), 3),
                })

        # Confidence: average of segment no_speech_prob inverse, or 0 on silence
        if is_silent or not segments:
            confidence = 0.0
        else:
            no_speech_probs = [
                seg.get("no_speech_prob", 0.0) for seg in segments if "no_speech_prob" in seg
            ]
            if no_speech_probs:
                confidence = round(1.0 - (sum(no_speech_probs) / len(no_speech_probs)), 3)
            else:
                confidence = 0.8  # fallback when no_speech_prob not present

        # Duration from last segment end time
        duration_seconds: float | None = None
        if segments:
            last_seg = segments[-1]
            end = last_seg.get("end")
            if end is not None:
                duration_seconds = float(end)

        return {
            "text": text,
            "word_timestamps": word_timestamps,
            "confidence": confidence,
            "duration_seconds": duration_seconds,
            "is_silent": is_silent,
        }
