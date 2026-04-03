"""Wrapper around ElevenLabs API for text-to-speech with timestamps."""

from __future__ import annotations

import os

import httpx
from loguru import logger

from src.models.schemas import VoiceConfig, VoiceResult, WordTimestamp, SentenceTimestamp
from src.utils.file_manager import temp_path
from src.utils.retry import with_retry

ELEVENLABS_BASE_URL = "https://api.elevenlabs.io/v1"


class ElevenLabsClient:
    """ElevenLabs TTS client with word-level timestamp support."""

    def __init__(self) -> None:
        self.api_key = os.environ.get("ELEVENLABS_API_KEY")
        if not self.api_key:
            raise ValueError("ELEVENLABS_API_KEY environment variable not set")
        self.headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
        }

    @with_retry(max_attempts=3, min_wait=2.0)
    def generate_with_timestamps(
        self, text: str, voice_config: VoiceConfig, output_format: str = "mp3_44100_128"
    ) -> VoiceResult:
        """Generate speech with word-level timestamps."""
        url = f"{ELEVENLABS_BASE_URL}/text-to-speech/{voice_config.voice_id}/with-timestamps"
        payload = {
            "text": text,
            "model_id": voice_config.model_id,
            "voice_settings": {
                "stability": voice_config.settings.stability,
                "similarity_boost": voice_config.settings.similarity_boost,
                "style": voice_config.settings.style,
                "use_speaker_boost": voice_config.settings.use_speaker_boost,
            },
            "output_format": output_format,
        }

        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, json=payload, headers=self.headers)
            resp.raise_for_status()
            data = resp.json()

        # Save audio
        audio_path = temp_path(".mp3")
        import base64
        audio_bytes = base64.b64decode(data["audio_base64"])
        with open(audio_path, "wb") as f:
            f.write(audio_bytes)

        # Parse alignment data
        alignment = data.get("alignment", {})
        characters = alignment.get("characters", [])
        char_starts = alignment.get("character_start_times_seconds", [])
        char_ends = alignment.get("character_end_times_seconds", [])

        word_timestamps = self._build_word_timestamps(characters, char_starts, char_ends)
        sentence_timestamps = self._build_sentence_timestamps(text, word_timestamps)

        duration = word_timestamps[-1].end if word_timestamps else 0.0

        logger.info(f"Generated speech: {duration:.1f}s, {len(word_timestamps)} words")

        return VoiceResult(
            audio_path=audio_path,
            duration=duration,
            word_timestamps=word_timestamps,
            sentence_timestamps=sentence_timestamps,
        )

    def generate_long_text(
        self, text: str, voice_config: VoiceConfig, max_chunk_chars: int = 5000
    ) -> VoiceResult:
        """Generate speech for long text by chunking at sentence boundaries."""
        if len(text) <= max_chunk_chars:
            return self.generate_with_timestamps(text, voice_config)

        chunks = self._split_into_chunks(text, max_chunk_chars)
        logger.info(f"Splitting text into {len(chunks)} chunks")

        all_words: list[WordTimestamp] = []
        audio_paths: list[str] = []
        total_offset = 0.0
        pause_between_chunks = 0.3

        for i, chunk in enumerate(chunks):
            result = self.generate_with_timestamps(chunk, voice_config)
            audio_paths.append(result.audio_path)

            for wt in result.word_timestamps:
                all_words.append(WordTimestamp(
                    word=wt.word,
                    start=wt.start + total_offset,
                    end=wt.end + total_offset,
                ))

            total_offset += result.duration + pause_between_chunks

        # Concatenate audio files
        final_audio = self._concat_audio(audio_paths, pause_between_chunks)
        sentence_timestamps = self._build_sentence_timestamps(text, all_words)

        return VoiceResult(
            audio_path=final_audio,
            duration=total_offset - pause_between_chunks,
            word_timestamps=all_words,
            sentence_timestamps=sentence_timestamps,
        )

    @staticmethod
    def _build_word_timestamps(
        characters: list[str], starts: list[float], ends: list[float]
    ) -> list[WordTimestamp]:
        """Build word timestamps from character-level alignment."""
        words: list[WordTimestamp] = []
        current_word = ""
        word_start = 0.0

        for i, char in enumerate(characters):
            if i >= len(starts) or i >= len(ends):
                break
            if char == " " or char in "\n\t":
                if current_word:
                    words.append(WordTimestamp(
                        word=current_word,
                        start=word_start,
                        end=ends[i - 1] if i > 0 else starts[i],
                    ))
                    current_word = ""
            else:
                if not current_word:
                    word_start = starts[i]
                current_word += char

        if current_word:
            words.append(WordTimestamp(
                word=current_word,
                start=word_start,
                end=ends[-1] if ends else word_start,
            ))

        return words

    @staticmethod
    def _build_sentence_timestamps(
        text: str, word_timestamps: list[WordTimestamp]
    ) -> list[SentenceTimestamp]:
        """Group word timestamps into sentences."""
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        result: list[SentenceTimestamp] = []
        word_idx = 0

        for sentence in sentences:
            sentence_words = sentence.split()
            if not sentence_words or word_idx >= len(word_timestamps):
                continue
            start = word_timestamps[word_idx].start
            end_idx = min(word_idx + len(sentence_words) - 1, len(word_timestamps) - 1)
            end = word_timestamps[end_idx].end
            result.append(SentenceTimestamp(text=sentence, start=start, end=end))
            word_idx = end_idx + 1

        return result

    @staticmethod
    def _split_into_chunks(text: str, max_chars: int) -> list[str]:
        """Split text into chunks at sentence boundaries."""
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks: list[str] = []
        current = ""
        for s in sentences:
            if len(current) + len(s) + 1 > max_chars and current:
                chunks.append(current.strip())
                current = ""
            current += " " + s if current else s
        if current:
            chunks.append(current.strip())
        return chunks

    @staticmethod
    def _concat_audio(paths: list[str], pause_seconds: float) -> str:
        """Concatenate audio files with pauses between them using pydub."""
        from pydub import AudioSegment
        combined = AudioSegment.empty()
        pause = AudioSegment.silent(duration=int(pause_seconds * 1000))
        for i, p in enumerate(paths):
            segment = AudioSegment.from_file(p)
            combined += segment
            if i < len(paths) - 1:
                combined += pause
        out = temp_path(".mp3")
        combined.export(out, format="mp3", bitrate="128k")
        return out

    @staticmethod
    def estimate_cost(char_count: int) -> float:
        """Estimate ElevenLabs cost. ~$0.30 per 1K characters."""
        return (char_count / 1000) * 0.30
