"""Pydantic models for all pipeline data structures."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


def _gen_id() -> str:
    return uuid.uuid4().hex[:12]


# --- Enums ---

class Niche(str, Enum):
    SCARY_FACTS = "scary_facts"
    MOTIVATION = "motivation"
    SPACE = "space_facts"
    HISTORY = "history"
    PSYCHOLOGY = "psychology"
    CUSTOM = "custom"


class Language(str, Enum):
    RU = "ru"
    EN = "en"


class VisualMode(str, Enum):
    AI_VIDEO = "ai_video"
    STOCK = "stock"


class SubtitleStyle(str, Enum):
    WORD_BY_WORD = "word_by_word"
    KARAOKE = "karaoke"
    TIKTOK = "tiktok"


class NarrationStyle(str, Enum):
    DOCUMENTARY = "documentary"
    STORYTELLING = "storytelling"
    LISTICLE = "listicle"
    SHOCKING_FACT = "shocking_fact"
    MOTIVATIONAL = "motivational"


class VideoStatus(str, Enum):
    TOPIC_GENERATED = "topic_generated"
    SCRIPTED = "scripted"
    VOICED = "voiced"
    VISUALS_READY = "visuals_ready"
    ASSEMBLED = "assembled"
    PUBLISHED = "published"
    FAILED = "failed"


class PublishStatus(str, Enum):
    PUBLISHED = "published"
    FAILED = "failed"
    PENDING = "pending"


class TopicSource(str, Enum):
    TREND = "trend"
    EVERGREEN = "evergreen"
    MANUAL = "manual"


class Emotion(str, Enum):
    SURPRISE = "surprise"
    FEAR = "fear"
    CURIOSITY = "curiosity"
    INSPIRATION = "inspiration"
    AWE = "awe"


class Engagement(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Transition(str, Enum):
    CUT = "cut"
    FADE = "fade"
    ZOOM = "zoom"


class Platform(str, Enum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"


# --- Topic ---

class Topic(BaseModel):
    id: str = Field(default_factory=_gen_id)
    title: str
    hook_angle: str = ""
    emotion: str = ""
    estimated_engagement: str = "medium"
    niche: str = ""
    source: TopicSource = TopicSource.EVERGREEN
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Script ---

class Scene(BaseModel):
    text_segment: str
    visual_prompt_ai: str = ""
    visual_prompt_stock: str = ""
    duration_hint: float = 5.0
    transition: Transition = Transition.CUT


class PlatformMetadata(BaseModel):
    title: str = ""
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    caption: str = ""
    hashtags: list[str] = Field(default_factory=list)


class ScriptMetadata(BaseModel):
    youtube: PlatformMetadata = Field(default_factory=PlatformMetadata)
    instagram: PlatformMetadata = Field(default_factory=PlatformMetadata)
    tiktok: PlatformMetadata = Field(default_factory=PlatformMetadata)


class Script(BaseModel):
    id: str = Field(default_factory=_gen_id)
    topic_id: str = ""
    hook: str
    body: str
    cta: str
    full_text: str
    scenes: list[Scene] = Field(default_factory=list)
    metadata: ScriptMetadata = Field(default_factory=ScriptMetadata)
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Voice ---

class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float


class SentenceTimestamp(BaseModel):
    text: str
    start: float
    end: float


class VoiceResult(BaseModel):
    audio_path: str
    duration: float
    word_timestamps: list[WordTimestamp] = Field(default_factory=list)
    sentence_timestamps: list[SentenceTimestamp] = Field(default_factory=list)


# --- Visual ---

class VisualClip(BaseModel):
    scene_index: int
    video_path: str
    actual_duration: float
    source: str = "stock"  # "ai" | "stock"
    needs_crop: bool = False


# --- Final Video ---

class FinalVideo(BaseModel):
    path: str
    duration: float
    resolution: str = "1080x1920"
    file_size_mb: float = 0.0


# --- Publishing ---

class PlatformPublishResult(BaseModel):
    status: PublishStatus = PublishStatus.PENDING
    platform_video_id: str = ""
    url: str = ""
    error: str = ""


class PublishResult(BaseModel):
    youtube: Optional[PlatformPublishResult] = None
    instagram: Optional[PlatformPublishResult] = None
    tiktok: Optional[PlatformPublishResult] = None


# --- Expenses ---

class Expense(BaseModel):
    service: str
    operation: str
    cost_usd: float
    video_id: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


# --- Config models ---

class VoiceSettings(BaseModel):
    stability: float = 0.5
    similarity_boost: float = 0.75
    style: float = 0.3
    use_speaker_boost: bool = True


class VoiceConfig(BaseModel):
    voice_id: str
    model_id: str = "eleven_multilingual_v2"
    settings: VoiceSettings = Field(default_factory=VoiceSettings)


class BudgetConfig(BaseModel):
    daily_limit_usd: float = 20.0
    alert_threshold_pct: int = 80


class LoggingConfig(BaseModel):
    level: str = "INFO"
    file: str = "./logs/pipeline.log"
    max_size_mb: int = 50
    backup_count: int = 5


class DatabaseConfig(BaseModel):
    path: str = "./data/content_farm.db"


class AppSettings(BaseModel):
    project_name: str = "ContentFarm"
    language: Language = Language.RU
    niche: str = "space_facts"
    audience_description: str = ""
    narration_style: NarrationStyle = NarrationStyle.DOCUMENTARY
    target_duration: int = 45
    videos_per_run: int = 3
    schedule_cron: str = "0 */6 * * *"
    moderation_enabled: bool = False
    moderation_telegram_chat_id: str = ""
    visual_mode: VisualMode = VisualMode.STOCK
    subtitle_style: SubtitleStyle = SubtitleStyle.TIKTOK
    background_music_dir: str = "./assets/music/"
    background_music_volume: float = 0.12
    platforms: list[Platform] = Field(default_factory=lambda: [Platform.YOUTUBE, Platform.INSTAGRAM, Platform.TIKTOK])
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
