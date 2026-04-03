"""Tests for video assembler."""

from unittest.mock import MagicMock, patch

import pytest

from src.models.schemas import Scene, Transition, VisualClip, VoiceResult, WordTimestamp
from src.pipeline.assembler import VideoAssembler


@pytest.fixture
def scenes():
    return [
        Scene(text_segment="First scene", duration_hint=5.0, transition=Transition.CUT),
        Scene(text_segment="Second scene", duration_hint=5.0, transition=Transition.FADE),
    ]


@pytest.fixture
def visual_clips():
    return [
        VisualClip(scene_index=0, video_path="/tmp/clip1.mp4", actual_duration=5.5, source="stock"),
        VisualClip(scene_index=1, video_path="/tmp/clip2.mp4", actual_duration=6.0, source="stock"),
    ]


@pytest.fixture
def voice_result():
    return VoiceResult(
        audio_path="/tmp/voice.mp3",
        duration=10.0,
        word_timestamps=[
            WordTimestamp(word="First", start=0.0, end=0.5),
            WordTimestamp(word="scene", start=0.6, end=1.0),
            WordTimestamp(word="Second", start=5.0, end=5.5),
            WordTimestamp(word="scene", start=5.6, end=6.0),
        ],
        sentence_timestamps=[],
    )


def test_calculate_scene_durations(scenes, voice_result):
    assembler = VideoAssembler()
    durations = assembler._calculate_scene_durations(scenes, voice_result)

    assert len(durations) == 2
    assert all(d >= 2.0 for d in durations)
    assert abs(sum(durations) - voice_result.duration) < 0.5


def test_select_music_no_dir():
    assembler = VideoAssembler(music_dir="/nonexistent/dir")
    result = assembler._select_music()
    assert result is None
