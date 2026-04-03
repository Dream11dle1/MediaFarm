"""Visual content generation: stock video or AI-generated clips."""

from __future__ import annotations

import asyncio

from loguru import logger

from src.models.schemas import Scene, VisualClip, VisualMode
from src.services.stock_video_client import StockVideoClient
from src.services.video_ai_client import VideoAIClient
from src.utils.ffmpeg_utils import resize_to_vertical, get_resolution


class VisualGenerator:
    """Generate visual clips for each scene in the script."""

    def __init__(self, mode: VisualMode = VisualMode.STOCK) -> None:
        self.mode = mode
        if mode == VisualMode.STOCK:
            self.stock_client = StockVideoClient()
        else:
            self.ai_client = VideoAIClient()

    def generate(self, scenes: list[Scene]) -> list[VisualClip]:
        """Generate visual clips for all scenes."""
        if self.mode == VisualMode.AI_VIDEO:
            return self._generate_ai(scenes)
        return self._generate_stock(scenes)

    def _generate_stock(self, scenes: list[Scene]) -> list[VisualClip]:
        """Download stock videos for each scene."""
        clips: list[VisualClip] = []

        for i, scene in enumerate(scenes):
            query = scene.visual_prompt_stock or scene.text_segment[:50]
            logger.info(f"Scene {i+1}/{len(scenes)}: searching stock '{query}'")

            path = self.stock_client.search_and_download(
                query=query,
                min_duration=max(2, int(scene.duration_hint) - 1),
                prefer_vertical=True,
            )

            if not path:
                # Fallback: try broader search terms
                fallback_query = query.split()[0] if query.split() else "abstract"
                logger.warning(f"Fallback search: '{fallback_query}'")
                path = self.stock_client.search_and_download(
                    query=fallback_query, min_duration=2, prefer_vertical=False
                )

            if not path:
                logger.error(f"No video found for scene {i+1}, skipping")
                continue

            # Check if resize needed
            w, h = get_resolution(path)
            needs_crop = w > 0 and h > 0 and (w >= h)  # landscape needs crop

            if needs_crop:
                path = resize_to_vertical(path)

            from src.utils.ffmpeg_utils import get_duration
            actual_dur = get_duration(path)

            clips.append(VisualClip(
                scene_index=i,
                video_path=path,
                actual_duration=actual_dur,
                source="stock",
                needs_crop=False,  # Already cropped if needed
            ))

        logger.info(f"Generated {len(clips)}/{len(scenes)} visual clips (stock)")
        return clips

    def _generate_ai(self, scenes: list[Scene]) -> list[VisualClip]:
        """Generate AI video clips for each scene."""
        prompts = []
        for scene in scenes:
            prompt = scene.visual_prompt_ai or f"cinematic shot of {scene.text_segment}, 4K, dramatic lighting"
            prompts.append({"prompt": prompt, "duration": min(scene.duration_hint, 10.0)})

        # Run async generation
        loop = asyncio.new_event_loop()
        try:
            results = loop.run_until_complete(self.ai_client.generate_clips_async(prompts))
        finally:
            loop.close()

        clips: list[VisualClip] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"AI generation failed for scene {i+1}: {result}")
                continue

            path = result
            w, h = get_resolution(path)
            if w > 0 and h > 0 and w >= h:
                path = resize_to_vertical(path)

            from src.utils.ffmpeg_utils import get_duration
            clips.append(VisualClip(
                scene_index=i,
                video_path=path,
                actual_duration=get_duration(path),
                source="ai",
                needs_crop=False,
            ))

        logger.info(f"Generated {len(clips)}/{len(scenes)} visual clips (AI)")
        return clips
