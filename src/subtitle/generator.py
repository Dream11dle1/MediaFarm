"""Subtitle generation in ASS format with TikTok-style animations."""

from __future__ import annotations

import pysubs2
from loguru import logger

from src.models.schemas import WordTimestamp
from src.subtitle.styles import STYLES, SubtitleStyleConfig
from src.utils.file_manager import temp_path


class SubtitleGenerator:
    """Generate animated ASS subtitles from word timestamps."""

    def __init__(self, style_name: str = "tiktok") -> None:
        self.style_config = STYLES.get(style_name, STYLES["tiktok"])
        self.style_name = style_name

    def generate(self, word_timestamps: list[WordTimestamp], output_path: str | None = None) -> str:
        """Generate an ASS subtitle file from word timestamps."""
        out = output_path or temp_path(".ass")
        subs = pysubs2.SSAFile()

        # Set video resolution info
        subs.info["PlayResX"] = "1080"
        subs.info["PlayResY"] = "1920"
        subs.info["ScaledBorderAndShadow"] = "yes"

        # Create the main style
        style = self._create_style()
        subs.styles["Default"] = style

        # Create highlight style
        highlight_style = self._create_style()
        highlight_style.primarycolor = pysubs2.Color(*self._parse_ass_color(self.style_config.highlight_color))
        subs.styles["Highlight"] = highlight_style

        # Generate subtitle events based on style type
        if self.style_name == "karaoke":
            events = self._generate_karaoke(word_timestamps)
        elif self.style_name == "word_by_word":
            events = self._generate_word_by_word(word_timestamps)
        else:  # tiktok
            events = self._generate_tiktok(word_timestamps)

        subs.events = events
        subs.save(out)
        logger.info(f"Subtitles generated: {len(events)} events -> {out}")
        return out

    def _create_style(self) -> pysubs2.SSAStyle:
        """Create an ASS style from config."""
        cfg = self.style_config
        style = pysubs2.SSAStyle()
        style.fontname = cfg.font_name
        style.fontsize = cfg.font_size
        style.primarycolor = pysubs2.Color(*self._parse_ass_color(cfg.primary_color))
        style.outlinecolor = pysubs2.Color(*self._parse_ass_color(cfg.outline_color))
        style.backcolor = pysubs2.Color(*self._parse_ass_color(cfg.back_color))
        style.outline = cfg.outline_width
        style.shadow = cfg.shadow_depth
        style.alignment = cfg.alignment
        style.marginv = cfg.margin_v
        style.bold = cfg.bold
        style.encoding = 1
        return style

    def _generate_tiktok(self, words: list[WordTimestamp]) -> list[pysubs2.SSAEvent]:
        """TikTok-style: groups of words with pop-in animation, current word highlighted."""
        events = []
        cfg = self.style_config
        groups = self._group_words(words, cfg.words_per_group, cfg.max_chars_per_line)

        for group in groups:
            start_ms = int(group[0].start * 1000)
            end_ms = int(group[-1].end * 1000)

            # Build text with highlight on each word sequentially
            for i, word in enumerate(group):
                w_start = int(word.start * 1000)
                w_end = int(word.end * 1000)

                parts = []
                for j, w in enumerate(group):
                    if j == i:
                        # Highlighted word with scale pop effect
                        parts.append(
                            r"{\c" + cfg.highlight_color + r"\fscx110\fscy110}" +
                            w.word +
                            r"{\c" + cfg.primary_color + r"\fscx100\fscy100}"
                        )
                    else:
                        parts.append(w.word)

                text = " ".join(parts)
                event = pysubs2.SSAEvent(
                    start=w_start,
                    end=w_end,
                    text=text,
                    style="Default",
                )
                events.append(event)

        return events

    def _generate_word_by_word(self, words: list[WordTimestamp]) -> list[pysubs2.SSAEvent]:
        """Word-by-word: show small groups, highlight current word."""
        events = []
        cfg = self.style_config
        groups = self._group_words(words, cfg.words_per_group, cfg.max_chars_per_line)

        for group in groups:
            start_ms = int(group[0].start * 1000)
            end_ms = int(group[-1].end * 1000)
            text = " ".join(w.word for w in group)

            event = pysubs2.SSAEvent(
                start=start_ms,
                end=end_ms,
                text=text,
                style="Default",
            )
            events.append(event)

        return events

    def _generate_karaoke(self, words: list[WordTimestamp]) -> list[pysubs2.SSAEvent]:
        """Karaoke: full sentence visible, words highlight sequentially using \\k tags."""
        events = []
        cfg = self.style_config
        groups = self._group_words(words, cfg.words_per_group, cfg.max_chars_per_line)

        for group in groups:
            start_ms = int(group[0].start * 1000)
            end_ms = int(group[-1].end * 1000)

            # Build karaoke text with \k tags
            parts = []
            for w in group:
                duration_cs = int((w.end - w.start) * 100)  # centiseconds
                parts.append(rf"{{\k{duration_cs}}}{w.word}")

            text = " ".join(parts)
            event = pysubs2.SSAEvent(
                start=start_ms,
                end=end_ms,
                text=text,
                style="Default",
            )
            events.append(event)

        return events

    @staticmethod
    def _group_words(
        words: list[WordTimestamp],
        words_per_group: int,
        max_chars: int,
    ) -> list[list[WordTimestamp]]:
        """Group words into display groups respecting char limits."""
        groups: list[list[WordTimestamp]] = []
        current: list[WordTimestamp] = []
        current_len = 0

        for w in words:
            word_len = len(w.word) + (1 if current else 0)
            if current and (len(current) >= words_per_group or current_len + word_len > max_chars):
                groups.append(current)
                current = []
                current_len = 0
            current.append(w)
            current_len += word_len

        if current:
            groups.append(current)

        return groups

    @staticmethod
    def _parse_ass_color(color_str: str) -> tuple[int, int, int, int]:
        """Parse ASS color format &HAABBGGRR to (r, g, b, a)."""
        color_str = color_str.replace("&H", "").replace("&h", "")
        while len(color_str) < 8:
            color_str = "0" + color_str
        a = int(color_str[0:2], 16)
        b = int(color_str[2:4], 16)
        g = int(color_str[4:6], 16)
        r = int(color_str[6:8], 16)
        return (r, g, b, a)
