"""Voice generation using ElevenLabs TTS."""

from __future__ import annotations

import yaml
from pathlib import Path

from loguru import logger

from src.models.schemas import VoiceConfig, VoiceResult, VoiceSettings
from src.services.elevenlabs_client import ElevenLabsClient


class VoiceGenerator:
    """Generate voiceover audio with word-level timestamps."""

    def __init__(
        self,
        elevenlabs: ElevenLabsClient,
        voices_config_path: str = "config/voices.yaml",
    ) -> None:
        self.elevenlabs = elevenlabs
        self.voices_config = self._load_voices_config(voices_config_path)

    @staticmethod
    def _load_voices_config(path: str) -> dict:
        config_path = Path(path)
        if config_path.exists():
            with open(config_path) as f:
                return yaml.safe_load(f) or {}
        return {}

    def get_voice_config(self, language: str) -> VoiceConfig:
        """Get the voice configuration for a given language."""
        default_map = self.voices_config.get("default_voice_by_language", {})
        voice_name = default_map.get(language, "english_dramatic")

        voices = self.voices_config.get("voices", {})
        voice_data = voices.get(voice_name, {})

        if not voice_data:
            logger.warning(f"Voice '{voice_name}' not found, using defaults")
            return VoiceConfig(voice_id="placeholder", model_id="eleven_multilingual_v2")

        settings_data = voice_data.get("settings", {})
        return VoiceConfig(
            voice_id=voice_data.get("voice_id", "placeholder"),
            model_id=voice_data.get("model_id", "eleven_multilingual_v2"),
            settings=VoiceSettings(**settings_data),
        )

    def generate(self, text: str, language: str) -> VoiceResult:
        """Generate voiceover from text with timestamps."""
        voice_config = self.get_voice_config(language)
        logger.info(f"Generating voice: {len(text)} chars, voice={voice_config.voice_id[:8]}...")

        if len(text) > 5000:
            result = self.elevenlabs.generate_long_text(text, voice_config)
        else:
            result = self.elevenlabs.generate_with_timestamps(text, voice_config)

        logger.info(
            f"Voice generated: {result.duration:.1f}s, "
            f"{len(result.word_timestamps)} words"
        )
        return result
