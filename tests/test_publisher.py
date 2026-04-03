"""Tests for publisher."""

from unittest.mock import MagicMock, patch

import pytest

from src.models.schemas import (
    FinalVideo,
    Platform,
    PlatformMetadata,
    PlatformPublishResult,
    PublishStatus,
    ScriptMetadata,
)
from src.pipeline.publisher import Publisher


@pytest.fixture
def mock_db():
    db = MagicMock()
    return db


@pytest.fixture
def metadata():
    return ScriptMetadata(
        youtube=PlatformMetadata(
            title="Test Video Title",
            description="Test description #Shorts",
            tags=["test", "shorts"],
        ),
        instagram=PlatformMetadata(
            caption="Test Instagram caption",
            hashtags=["test", "reels"],
        ),
        tiktok=PlatformMetadata(
            caption="Test TikTok caption",
            hashtags=["test", "fyp"],
        ),
    )


@pytest.fixture
def video():
    return FinalVideo(
        path="/tmp/test_video.mp4",
        duration=30.0,
        resolution="1080x1920",
        file_size_mb=15.0,
    )


def test_publisher_handles_platform_failure(mock_db, video, metadata):
    publisher = Publisher(db=mock_db, platforms=[Platform.YOUTUBE])

    with patch.object(publisher, "_get_youtube") as mock_yt:
        mock_yt.return_value.upload.side_effect = Exception("Auth failed")
        result = publisher.publish(video, metadata, video_id="test123")

    assert result.youtube is not None
    assert result.youtube.status == PublishStatus.FAILED


def test_publisher_saves_publication(mock_db, video, metadata):
    publisher = Publisher(db=mock_db, platforms=[Platform.YOUTUBE])

    with patch.object(publisher, "_get_youtube") as mock_yt:
        mock_yt.return_value.upload.return_value = PlatformPublishResult(
            status=PublishStatus.PUBLISHED,
            platform_video_id="yt_123",
            url="https://youtube.com/shorts/yt_123",
        )
        publisher.publish(video, metadata, video_id="test123")

    mock_db.save_publication.assert_called_once()
