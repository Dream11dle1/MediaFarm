"""Script generation using Claude API."""

from __future__ import annotations

from loguru import logger

from src.models.schemas import (
    PlatformMetadata,
    Scene,
    Script,
    ScriptMetadata,
    Topic,
    Transition,
)
from src.services.anthropic_client import AnthropicClient

SYSTEM_PROMPT = """Ты — профессиональный сценарист коротких вертикальных видео для TikTok/YouTube Shorts/Reels.
Ты создаёшь сценарии, которые удерживают внимание с первой секунды.
Отвечай строго в формате JSON без пояснений."""

USER_PROMPT_TEMPLATE = """ТЕМА: {topic_title}
НИША: {niche}
ЯЗЫК: {language}
ЦЕЛЕВАЯ ДЛИТЕЛЬНОСТЬ: {target_duration} секунд
СТИЛЬ ПОВЕСТВОВАНИЯ: {narration_style}

ЗАДАЧА: Напиши полный сценарий. Структура:

1. HOOK (первые 2-3 секунды):
   - Начни с шокирующего факта, вопроса или провокации
   - Цель — остановить скролл
   - НЕ начинай с "Привет" или "Вы знали что..."

2. BODY (основная часть):
   - Развивай тему с нарастающим интересом
   - Каждое предложение должно тянуть к следующему
   - Используй короткие рубленые предложения
   - Всего 150-250 слов (для {target_duration} секунд при скорости ~3 слова/сек)

3. CTA (призыв к действию, последние 3-5 секунд):
   - Провоцируй комментарий ("А ты знал об этом?")
   - Или подписку ("Подписывайся, чтобы узнать больше")

4. SCENES (визуальное описание):
   - Разбей текст на 4-8 сцен по 3-8 секунд
   - Для каждой сцены опиши:
     a) Какой текст озвучки звучит
     b) Что показывать на экране (промпт для AI-генерации видео ИЛИ ключевые слова для стокового видео)
     c) Тип перехода между сценами

5. METADATA:
   - YouTube: title (до 100 символов, с эмодзи), description (до 500 символов), 10 тегов
   - Instagram: caption (до 2200 символов, с эмодзи и хэштегами), 20 хэштегов
   - TikTok: caption (до 300 символов), 5 хэштегов

ФОРМАТ ОТВЕТА — строго JSON:
{{
  "hook": "...",
  "body": "...",
  "cta": "...",
  "full_text": "...",
  "scenes": [
    {{
      "text_segment": "...",
      "visual_prompt_ai": "cinematic shot of ..., 4K, dramatic lighting",
      "visual_prompt_stock": "space nebula timelapse",
      "duration_hint": 5.0,
      "transition": "cut"
    }}
  ],
  "metadata": {{
    "youtube": {{"title": "...", "description": "...", "tags": [...]}},
    "instagram": {{"caption": "...", "hashtags": [...]}},
    "tiktok": {{"caption": "...", "hashtags": [...]}}
  }}
}}"""


class ScriptWriter:
    """Generate full video scripts from topics using Claude."""

    def __init__(self, llm: AnthropicClient) -> None:
        self.llm = llm

    def write(
        self,
        topic: Topic,
        niche: str,
        language: str,
        target_duration: int = 45,
        narration_style: str = "documentary",
    ) -> Script:
        """Generate a complete script for the given topic."""
        prompt = USER_PROMPT_TEMPLATE.format(
            topic_title=topic.title,
            niche=niche,
            language=language,
            target_duration=target_duration,
            narration_style=narration_style,
        )

        data = self.llm.generate_json(SYSTEM_PROMPT, prompt)

        # Parse scenes
        scenes = []
        for s in data.get("scenes", []):
            transition_val = s.get("transition", "cut").lower()
            try:
                transition = Transition(transition_val)
            except ValueError:
                transition = Transition.CUT
            scenes.append(Scene(
                text_segment=s.get("text_segment", ""),
                visual_prompt_ai=s.get("visual_prompt_ai", ""),
                visual_prompt_stock=s.get("visual_prompt_stock", ""),
                duration_hint=float(s.get("duration_hint", 5.0)),
                transition=transition,
            ))

        # Parse metadata
        meta_raw = data.get("metadata", {})
        yt = meta_raw.get("youtube", {})
        ig = meta_raw.get("instagram", {})
        tt = meta_raw.get("tiktok", {})

        metadata = ScriptMetadata(
            youtube=PlatformMetadata(
                title=yt.get("title", topic.title),
                description=yt.get("description", ""),
                tags=yt.get("tags", []),
            ),
            instagram=PlatformMetadata(
                caption=ig.get("caption", ""),
                hashtags=ig.get("hashtags", []),
            ),
            tiktok=PlatformMetadata(
                caption=tt.get("caption", ""),
                hashtags=tt.get("hashtags", []),
            ),
        )

        script = Script(
            topic_id=topic.id,
            hook=data.get("hook", ""),
            body=data.get("body", ""),
            cta=data.get("cta", ""),
            full_text=data.get("full_text", ""),
            scenes=scenes,
            metadata=metadata,
        )

        logger.info(
            f"Script generated: {len(script.full_text)} chars, "
            f"{len(scenes)} scenes, ~{sum(s.duration_hint for s in scenes):.0f}s"
        )
        return script
