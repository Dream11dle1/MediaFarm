"""Main pipeline orchestrator — coordinates all stages end-to-end."""

from __future__ import annotations

import sys
import uuid
from datetime import datetime

from dotenv import load_dotenv
from loguru import logger

from src.config_loader import load_settings
from src.models.database import Database
from src.models.schemas import AppSettings, VisualMode
from src.pipeline.assembler import VideoAssembler
from src.pipeline.metadata_generator import MetadataGenerator
from src.pipeline.publisher import Publisher
from src.pipeline.script_writer import ScriptWriter
from src.pipeline.topic_generator import TopicGenerator
from src.pipeline.visual_generator import VisualGenerator
from src.pipeline.voice_generator import VoiceGenerator
from src.services.anthropic_client import AnthropicClient
from src.services.elevenlabs_client import ElevenLabsClient
from src.services.telegram_notifier import TelegramNotifier
from src.subtitle.generator import SubtitleGenerator
from src.utils.file_manager import cleanup_temp, ensure_dirs


class ContentFarmOrchestrator:
    """Main pipeline: topic -> script -> voice -> visuals -> subtitles -> assemble -> publish."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        load_dotenv()
        self.settings = settings or load_settings()
        self._setup_logging()
        ensure_dirs()

        self.db = Database(self.settings.database.path)
        self.notifier = TelegramNotifier()

        # Initialize service clients
        self.llm = AnthropicClient()
        self.elevenlabs = ElevenLabsClient()

        # Initialize pipeline components
        self.topic_gen = TopicGenerator(self.db, self.llm)
        self.script_writer = ScriptWriter(self.llm)
        self.voice_gen = VoiceGenerator(self.elevenlabs)
        self.visual_gen = VisualGenerator(mode=self.settings.visual_mode)
        self.subtitle_gen = SubtitleGenerator(style_name=self.settings.subtitle_style.value)
        self.assembler = VideoAssembler(
            music_dir=self.settings.background_music_dir,
            music_volume=self.settings.background_music_volume,
        )
        self.publisher = Publisher(
            db=self.db,
            platforms=self.settings.platforms,
            notifier=self.notifier,
        )

    def _setup_logging(self) -> None:
        """Configure loguru logging."""
        logger.remove()
        logger.add(sys.stderr, level=self.settings.logging.level)
        logger.add(
            self.settings.logging.file,
            level=self.settings.logging.level,
            rotation=f"{self.settings.logging.max_size_mb}MB",
            retention=self.settings.logging.backup_count,
        )

    def run(self) -> None:
        """Run the full pipeline for configured number of videos."""
        logger.info(
            f"Starting pipeline: {self.settings.videos_per_run} videos, "
            f"niche={self.settings.niche}, lang={self.settings.language}"
        )

        for i in range(self.settings.videos_per_run):
            logger.info(f"--- Video {i+1}/{self.settings.videos_per_run} ---")
            try:
                self._process_single_video()
            except Exception as e:
                logger.error(f"Video {i+1} failed: {e}")
                self.notifier.send_alert("Pipeline Error", f"Video {i+1} failed: {e}")
            finally:
                cleanup_temp()

        logger.info("Pipeline run complete")

    def _check_budget(self) -> bool:
        """Check if daily budget allows more spending."""
        spent = self.db.get_daily_spend()
        limit = self.settings.budget.daily_limit_usd
        threshold_pct = self.settings.budget.alert_threshold_pct

        if spent >= limit:
            logger.warning(f"Budget exceeded: ${spent:.2f} >= ${limit:.2f}")
            self.notifier.send_budget_warning(spent, limit)
            return False

        if spent >= limit * threshold_pct / 100:
            self.notifier.send_budget_warning(spent, limit)

        return True

    def _process_single_video(self) -> None:
        """Process a single video through all pipeline stages."""
        video_id = uuid.uuid4().hex[:12]

        # Budget check
        if not self._check_budget():
            logger.warning("Budget limit reached, skipping video")
            return

        # Stage 1: Generate topic
        logger.info("Stage 1: Generating topic...")
        topics = self.topic_gen.generate(
            niche=self.settings.niche,
            language=self.settings.language.value,
            audience_description=self.settings.audience_description,
            count=1,
        )
        if not topics:
            raise RuntimeError("No topics generated")
        topic = topics[0]
        self.db.mark_topic_used(topic.id)
        self.db.save_video(video_id, topic.id, "topic_generated")

        # Track expense (LLM call)
        self.db.record_expense("anthropic", "topic_generation", 0.01, video_id)

        # Stage 2: Generate script
        logger.info("Stage 2: Generating script...")
        script = self.script_writer.write(
            topic=topic,
            niche=self.settings.niche,
            language=self.settings.language.value,
            target_duration=self.settings.target_duration,
            narration_style=self.settings.narration_style.value,
        )
        self.db.update_video_status(video_id, "scripted", script_json=script.model_dump_json())
        self.db.record_expense("anthropic", "script_generation", 0.03, video_id)

        # Stage 3: Generate voice
        logger.info("Stage 3: Generating voice...")
        voice_result = self.voice_gen.generate(
            text=script.full_text,
            language=self.settings.language.value,
        )
        self.db.update_video_status(video_id, "voiced", voice_path=voice_result.audio_path)
        char_count = len(script.full_text)
        self.db.record_expense(
            "elevenlabs", "tts", ElevenLabsClient.estimate_cost(char_count), video_id
        )

        # Stage 4: Generate visuals
        logger.info("Stage 4: Generating visuals...")
        visual_clips = self.visual_gen.generate(script.scenes)
        if not visual_clips:
            raise RuntimeError("No visual clips generated")
        self.db.update_video_status(video_id, "visuals_ready")

        if self.settings.visual_mode == VisualMode.AI_VIDEO:
            total_dur = sum(c.actual_duration for c in visual_clips)
            self.db.record_expense("video_ai", "generation", total_dur * 0.10, video_id)

        # Stage 5: Generate subtitles
        logger.info("Stage 5: Generating subtitles...")
        subtitle_path = self.subtitle_gen.generate(voice_result.word_timestamps)

        # Stage 6: Assemble final video
        logger.info("Stage 6: Assembling video...")
        final_video = self.assembler.assemble(
            video_id=video_id,
            visual_clips=visual_clips,
            voice_result=voice_result,
            subtitle_path=subtitle_path,
            scenes=script.scenes,
        )
        self.db.update_video_status(
            video_id, "assembled",
            video_path=final_video.path,
            final_path=final_video.path,
            duration=final_video.duration,
        )

        # Stage 7: Finalize metadata
        logger.info("Stage 7: Finalizing metadata...")
        metadata = MetadataGenerator.finalize(script)

        # Stage 8: Publish or queue for moderation
        if self.settings.moderation_enabled:
            logger.info("Moderation enabled — skipping auto-publish")
            self.notifier.send_message(
                f"<b>Video ready for review</b>\n"
                f"Topic: {topic.title}\nID: <code>{video_id}</code>\n"
                f"Path: {final_video.path}"
            )
            return

        logger.info("Stage 8: Publishing...")
        result = self.publisher.publish(final_video, metadata, video_id)
        self.db.update_video_status(video_id, "published", published_at=datetime.utcnow())

        # Notify
        publish_dict = {}
        for platform in ["youtube", "instagram", "tiktok"]:
            pr = getattr(result, platform, None)
            if pr:
                publish_dict[platform] = {"status": pr.status.value, "url": pr.url}
        self.notifier.send_video_report(topic.title, video_id, publish_dict)

        logger.info(f"Video {video_id} complete!")


def main() -> None:
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Content Farm Pipeline")
    parser.add_argument("--config", default="config/settings.yaml", help="Path to settings.yaml")
    parser.add_argument("--count", type=int, help="Override videos_per_run")
    parser.add_argument("--niche", help="Override niche")
    parser.add_argument("--lang", help="Override language")
    parser.add_argument("--dry-run", action="store_true", help="Generate but don't publish")
    parser.add_argument("--moderation", action="store_true", help="Enable moderation mode")
    args = parser.parse_args()

    settings = load_settings(args.config)

    if args.count:
        settings.videos_per_run = args.count
    if args.niche:
        settings.niche = args.niche
    if args.lang:
        from src.models.schemas import Language
        settings.language = Language(args.lang)
    if args.dry_run or args.moderation:
        settings.moderation_enabled = True

    orchestrator = ContentFarmOrchestrator(settings)
    orchestrator.run()


if __name__ == "__main__":
    main()
