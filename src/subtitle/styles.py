"""Subtitle style definitions for ASS format."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SubtitleStyleConfig:
    font_name: str = "Montserrat"
    font_size: int = 60
    primary_color: str = "&H00FFFFFF"    # White (AABBGGRR)
    highlight_color: str = "&H0000FFFF"  # Yellow
    outline_color: str = "&H00000000"    # Black
    back_color: str = "&H80000000"       # Semi-transparent black
    outline_width: float = 3.0
    shadow_depth: float = 1.5
    alignment: int = 8  # Top-center (numpad position)
    margin_v: int = 350  # ~70% from top on 1920h
    bold: bool = True
    words_per_group: int = 3
    max_chars_per_line: int = 20


# Predefined styles
WORD_BY_WORD = SubtitleStyleConfig(
    font_size=60,
    primary_color="&H00FFFFFF",
    highlight_color="&H0000FFFF",
    outline_width=3.0,
    words_per_group=3,
    alignment=8,
    margin_v=350,
)

KARAOKE = SubtitleStyleConfig(
    font_size=52,
    primary_color="&H00FFFFFF",
    highlight_color="&H000000FF",  # Red
    outline_width=2.5,
    words_per_group=5,
    alignment=8,
    margin_v=350,
)

TIKTOK_STYLE = SubtitleStyleConfig(
    font_name="Montserrat",
    font_size=65,
    primary_color="&H00FFFFFF",
    highlight_color="&H0000FFFF",
    outline_color="&H00000000",
    outline_width=4.0,
    shadow_depth=2.0,
    bold=True,
    words_per_group=2,
    alignment=8,
    margin_v=350,
    max_chars_per_line=18,
)

STYLES = {
    "word_by_word": WORD_BY_WORD,
    "karaoke": KARAOKE,
    "tiktok": TIKTOK_STYLE,
}
