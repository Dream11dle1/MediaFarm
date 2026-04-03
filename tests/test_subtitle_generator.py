"""Tests for subtitle generator."""

import os
import tempfile

import pytest

from src.models.schemas import WordTimestamp
from src.subtitle.generator import SubtitleGenerator


@pytest.fixture
def word_timestamps():
    return [
        WordTimestamp(word="This", start=0.0, end=0.3),
        WordTimestamp(word="is", start=0.35, end=0.5),
        WordTimestamp(word="a", start=0.55, end=0.65),
        WordTimestamp(word="test", start=0.7, end=1.0),
        WordTimestamp(word="of", start=1.1, end=1.3),
        WordTimestamp(word="subtitles", start=1.35, end=1.8),
        WordTimestamp(word="for", start=1.9, end=2.1),
        WordTimestamp(word="TikTok", start=2.15, end=2.5),
    ]


def test_tiktok_style_generates_ass(word_timestamps):
    gen = SubtitleGenerator(style_name="tiktok")
    with tempfile.NamedTemporaryFile(suffix=".ass", delete=False) as f:
        output_path = f.name

    try:
        result = gen.generate(word_timestamps, output_path=output_path)
        assert os.path.exists(result)
        with open(result) as f:
            content = f.read()
        assert "[Script Info]" in content
        assert "PlayResX: 1080" in content
    finally:
        os.unlink(output_path)


def test_karaoke_style(word_timestamps):
    gen = SubtitleGenerator(style_name="karaoke")
    with tempfile.NamedTemporaryFile(suffix=".ass", delete=False) as f:
        output_path = f.name

    try:
        result = gen.generate(word_timestamps, output_path=output_path)
        assert os.path.exists(result)
    finally:
        os.unlink(output_path)


def test_word_by_word_style(word_timestamps):
    gen = SubtitleGenerator(style_name="word_by_word")
    with tempfile.NamedTemporaryFile(suffix=".ass", delete=False) as f:
        output_path = f.name

    try:
        result = gen.generate(word_timestamps, output_path=output_path)
        assert os.path.exists(result)
    finally:
        os.unlink(output_path)


def test_group_words():
    words = [
        WordTimestamp(word="One", start=0.0, end=0.3),
        WordTimestamp(word="two", start=0.4, end=0.6),
        WordTimestamp(word="three", start=0.7, end=1.0),
        WordTimestamp(word="four", start=1.1, end=1.3),
        WordTimestamp(word="five", start=1.4, end=1.7),
    ]
    groups = SubtitleGenerator._group_words(words, words_per_group=2, max_chars=20)
    assert len(groups) == 3  # [One, two], [three, four], [five]
    assert len(groups[0]) == 2
