"""Topic generation: trending + evergreen topics via LLM."""

from __future__ import annotations

from loguru import logger

from src.models.database import Database
from src.models.schemas import Topic, TopicSource
from src.services.anthropic_client import AnthropicClient

SYSTEM_PROMPT = """Ты — контент-стратег для вертикальных коротких видео.
Ты генерируешь темы, которые максимизируют просмотры и вовлечённость.
Отвечай строго в формате JSON без пояснений."""

USER_PROMPT_TEMPLATE = """Ниша: {niche}.
Язык: {language}.
Целевая аудитория: {audience_description}.

Сгенерируй {count} уникальных тем для коротких видео (30-60 секунд).

Требования к темам:
- Каждая тема должна вызывать эмоцию: удивление, страх, любопытство, вдохновение
- Тема должна быть раскрываема за 30-60 секунд
- Тема должна провоцировать досмотр и комментарии
- Не повторяй эти уже использованные темы: {used_topics_list}

Формат ответа — строго JSON:
[
  {{"title": "...", "hook_angle": "...", "emotion": "...", "estimated_engagement": "high/medium"}}
]"""


class TopicGenerator:
    """Generate topics for video content using LLM."""

    def __init__(self, db: Database, llm: AnthropicClient) -> None:
        self.db = db
        self.llm = llm

    def generate(
        self,
        niche: str,
        language: str,
        audience_description: str = "",
        count: int = 3,
    ) -> list[Topic]:
        """Generate unique topics for the given niche."""
        used_titles = self.db.get_used_topic_titles(niche)
        used_str = "\n".join(f"- {t}" for t in used_titles[-50:]) if used_titles else "(нет)"

        prompt = USER_PROMPT_TEMPLATE.format(
            niche=niche,
            language=language,
            audience_description=audience_description or f"Interested in {niche}",
            count=count,
            used_topics_list=used_str,
        )

        raw = self.llm.generate_json(SYSTEM_PROMPT, prompt)
        if not isinstance(raw, list):
            raw = [raw]

        topics: list[Topic] = []
        for item in raw[:count]:
            topic = Topic(
                title=item["title"],
                hook_angle=item.get("hook_angle", ""),
                emotion=item.get("emotion", ""),
                estimated_engagement=item.get("estimated_engagement", "medium"),
                niche=niche,
                source=TopicSource.EVERGREEN,
            )
            # Save to DB
            self.db.save_topic(topic.id, topic.title, niche, topic.source.value)
            topics.append(topic)
            logger.info(f"Generated topic: {topic.title}")

        return topics
