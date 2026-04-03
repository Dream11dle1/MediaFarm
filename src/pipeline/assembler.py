"""Video assembly: combine clips, voice, subtitles, and music."""

from __future__ import annotations

import os
import random
from pathlib import Path

from loguru import logger

from src.models.schemas import FinalVideo, Scene, VisualClip, VoiceResult
from src.utils.ffmpeg_utils import (
    adjust_clip_duration,
    assemble_final,
    concat_videos,
    concat_videos_with_transitions,
    get_duration,
    resize_to_vertical,
)
from src.utils.file_manager import file_size_mb, temp_path, video_output_path


class VideoAssembler:
    """Assemble final video from clips, audio, subtitles, and music."""

    def __init__(
        self,
        music_dir: str = "./assets/music/",
        music_volume: float = 0.12,
    ) -> None:
        self.music_dir = music_dir
        self.music_volume = music_volume

    def assemble(
        self,
        video_id: str,
        visual_clips: list[VisualClip],
        voice_result: VoiceResult,
        subtitle_path: str | None,
        scenes: list[Scene],
    ) -> FinalVideo:
        """Assemble all components into the final video."""
        if not visual_clips:
            raise ValueError("No visual clips provided")

        # Step 1: Prepare clips — match durations to voice segments
        prepared_clips = self._prepare_clips(visual_clips, scenes, voice_result)

        # Step 2: Concatenate video clips
        transitions = [s.transition.value for s in scenes[:-1]] if len(scenes) > 1 else []
        if transitions and len(prepared_clips) > 1:
            try:
                concat_path = concat_videos_with_transitions(prepared_clips, transitions)
            except RuntimeError:
                logger.warning("Transitions failed, falling back to simple concat")
                concat_path = concat_videos(prepared_clips)
        else:
            concat_path = concat_videos(prepared_clips) if len(prepared_clips) > 1 else prepared_clips[0]

        # Step 3: Select background music
        music_path = self._select_music()

        # Step 4: Final assembly
        output_path = video_output_path(video_id)
        assemble_final(
            video_path=concat_path,
            voice_path=voice_result.audio_path,
            music_path=music_path,
            subtitle_path=subtitle_path,
            output_path=output_path,
            music_volume=self.music_volume,
            max_duration=60.0,
        )

        duration = get_duration(output_path)
        size = file_size_mb(output_path)

        logger.info(f"Final video assembled: {duration:.1f}s, {size:.1f}MB -> {output_path}")

        return FinalVideo(
            path=output_path,
            duration=duration,
            resolution="1080x1920",
            file_size_mb=size,
        )

    def _prepare_clips(
        self,
        clips: list[VisualClip],
        scenes: list[Scene],
        voice: VoiceResult,
    ) -> list[str]:
        """Adjust each clip duration to match its scene timing."""
        prepared: list[str] = []

        # Map scene durations from voice timestamps if available
        scene_durations = self._calculate_scene_durations(scenes, voice)

        for clip in clips:
            idx = clip.scene_index
            target_dur = scene_durations[idx] if idx < len(scene_durations) else clip.actual_duration

            # Resize to vertical if needed
            path = clip.video_path
            if clip.needs_crop:
                path = resize_to_vertical(path)

            # Adjust duration
            path = adjust_clip_duration(path, target_dur)
            prepared.append(path)

        return prepared

    @staticmethod
    def _calculate_scene_durations(scenes: list[Scene], voice: VoiceResult) -> list[float]:
        """Calculate actual scene durations from voice sentence timestamps."""
        if not voice.sentence_timestamps:
            return [s.duration_hint for s in scenes]

        durations: list[float] = []
        sentences = voice.sentence_timestamps

        # Distribute sentences across scenes proportionally
        total_scene_hints = sum(s.duration_hint for s in scenes)
        if total_scene_hints <= 0:
            total_scene_hints = len(scenes) * 5.0

        for scene in scenes:
            ratio = scene.duration_hint / total_scene_hints
            dur = voice.duration * ratio
            durations.append(max(2.0, dur))

        return durations

    def _select_music(self) -> str | None:
        """Select a random background music file."""
        music_dir = Path(self.music_dir)
        if not music_dir.exists():
            return None

        music_files = list(music_dir.glob("*.mp3")) + list(music_dir.glob("*.wav"))
        if not music_files:
            return None

        selected = random.choice(music_files)
        logger.info(f"Selected background music: {selected.name}")
        return str(selected)
