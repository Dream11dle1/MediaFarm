"""Tests for script writer."""

from unittest.mock import MagicMock, patch

import pytest

from src.models.schemas import Topic
from src.pipeline.script_writer import ScriptWriter


@pytest.fixture
def mock_llm():
    llm = MagicMock()
    llm.generate_json.return_value = {
        "hook": "Did you know that a teaspoon of a neutron star weighs 6 billion tons?",
        "body": "Neutron stars are the collapsed cores of massive stars. They pack incredible mass into a tiny space.",
        "cta": "Follow for more space facts!",
        "full_text": "Did you know that a teaspoon of a neutron star weighs 6 billion tons? Neutron stars are the collapsed cores of massive stars. They pack incredible mass into a tiny space. Follow for more space facts!",
        "scenes": [
            {
                "text_segment": "Did you know that a teaspoon of a neutron star weighs 6 billion tons?",
                "visual_prompt_ai": "cinematic neutron star in space, 4K, dramatic lighting",
                "visual_prompt_stock": "neutron star space",
                "duration_hint": 5.0,
                "transition": "cut",
            },
            {
                "text_segment": "Neutron stars are the collapsed cores of massive stars.",
                "visual_prompt_ai": "supernova explosion collapsing into neutron star, cinematic",
                "visual_prompt_stock": "supernova explosion",
                "duration_hint": 6.0,
                "transition": "fade",
            },
        ],
        "metadata": {
            "youtube": {
                "title": "A Teaspoon of Neutron Star Weighs 6 BILLION Tons",
                "description": "Mind-blowing neutron star facts",
                "tags": ["space", "neutron star", "science", "shorts"],
            },
            "instagram": {
                "caption": "Mind-blowing neutron star fact!",
                "hashtags": ["space", "science", "neutronstar"],
            },
            "tiktok": {
                "caption": "Neutron star facts that will blow your mind",
                "hashtags": ["space", "science"],
            },
        },
    }
    return llm


@pytest.fixture
def topic():
    return Topic(title="Neutron Star Weight", niche="space_facts")


def test_script_writer_generates_script(mock_llm, topic):
    writer = ScriptWriter(mock_llm)
    script = writer.write(topic, niche="space_facts", language="en")

    assert script.hook
    assert script.body
    assert script.cta
    assert script.full_text
    assert len(script.scenes) == 2
    assert script.metadata.youtube.title


def test_script_writer_parses_scenes(mock_llm, topic):
    writer = ScriptWriter(mock_llm)
    script = writer.write(topic, niche="space_facts", language="en")

    assert script.scenes[0].visual_prompt_stock == "neutron star space"
    assert script.scenes[1].duration_hint == 6.0
    assert script.scenes[1].transition.value == "fade"


def test_script_writer_parses_metadata(mock_llm, topic):
    writer = ScriptWriter(mock_llm)
    script = writer.write(topic, niche="space_facts", language="en")

    assert "neutron" in script.metadata.youtube.title.lower()
    assert len(script.metadata.youtube.tags) >= 3
    assert len(script.metadata.tiktok.hashtags) >= 1
