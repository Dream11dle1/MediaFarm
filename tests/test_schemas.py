"""Tests for Pydantic models."""

import pytest

from src.models.schemas import (
    AppSettings,
    FinalVideo,
    Language,
    Platform,
    Scene,
    Script,
    ScriptMetadata,
    Topic,
    Transition,
    VisualMode,
    VoiceResult,
    WordTimestamp,
)


def test_topic_creation():
    topic = Topic(title="Test Topic", niche="space_facts")
    assert topic.id
    assert topic.title == "Test Topic"
    assert topic.niche == "space_facts"


def test_scene_defaults():
    scene = Scene(text_segment="Test segment")
    assert scene.duration_hint == 5.0
    assert scene.transition == Transition.CUT


def test_script_full():
    script = Script(
        hook="Hook text",
        body="Body text",
        cta="Subscribe!",
        full_text="Hook text. Body text. Subscribe!",
    )
    assert script.id
    assert script.full_text


def test_voice_result():
    vr = VoiceResult(
        audio_path="/tmp/test.mp3",
        duration=10.0,
        word_timestamps=[
            WordTimestamp(word="hello", start=0.0, end=0.5),
        ],
    )
    assert vr.duration == 10.0
    assert len(vr.word_timestamps) == 1


def test_app_settings_defaults():
    settings = AppSettings()
    assert settings.language == Language.RU
    assert settings.visual_mode == VisualMode.STOCK
    assert Platform.YOUTUBE in settings.platforms


def test_final_video():
    fv = FinalVideo(path="/tmp/out.mp4", duration=30.0)
    assert fv.resolution == "1080x1920"
