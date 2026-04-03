"""Tests for voice generator."""

from unittest.mock import MagicMock, patch

import pytest

from src.models.schemas import VoiceResult, WordTimestamp
from src.pipeline.voice_generator import VoiceGenerator


@pytest.fixture
def mock_elevenlabs():
    client = MagicMock()
    client.generate_with_timestamps.return_value = VoiceResult(
        audio_path="/tmp/test_voice.mp3",
        duration=10.5,
        word_timestamps=[
            WordTimestamp(word="Hello", start=0.0, end=0.3),
            WordTimestamp(word="world", start=0.35, end=0.7),
            WordTimestamp(word="this", start=0.8, end=1.0),
            WordTimestamp(word="is", start=1.05, end=1.2),
            WordTimestamp(word="a", start=1.25, end=1.35),
            WordTimestamp(word="test", start=1.4, end=1.7),
        ],
        sentence_timestamps=[],
    )
    client.generate_long_text.return_value = VoiceResult(
        audio_path="/tmp/test_voice_long.mp3",
        duration=30.0,
        word_timestamps=[],
        sentence_timestamps=[],
    )
    return client


def test_voice_generator_short_text(mock_elevenlabs):
    gen = VoiceGenerator(mock_elevenlabs, voices_config_path="config/voices.yaml")
    result = gen.generate("Hello world this is a test", language="en")

    assert result.audio_path == "/tmp/test_voice.mp3"
    assert result.duration == 10.5
    assert len(result.word_timestamps) == 6
    mock_elevenlabs.generate_with_timestamps.assert_called_once()


def test_voice_generator_long_text(mock_elevenlabs):
    long_text = "Word " * 2000  # >5000 chars
    gen = VoiceGenerator(mock_elevenlabs, voices_config_path="config/voices.yaml")
    result = gen.generate(long_text, language="en")

    assert result.duration == 30.0
    mock_elevenlabs.generate_long_text.assert_called_once()
