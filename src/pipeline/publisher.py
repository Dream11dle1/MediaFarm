"""Multi-platform video publisher."""

from __future__ import annotations

import uuid
from pathlib import Path

from loguru import logger

from src.models.database import Database
from src.models.schemas import (
    FinalVideo,
    Platform,
    PlatformPublishResult,
    PublishResult,
    PublishStatus,
    ScriptMetadata,
)


class Publisher:
    """Publish videos to multiple platforms."""

    def __init__(
        self,
        db: Database,
        platforms: list[Platform],
        notifier=None,
    ) -> None:
        self.db = db
        self.platforms = platforms
        self.notifier = notifier
        self._clients: dict[str, object] = {}

    def _get_youtube(self):
        if "youtube" not in self._clients:
            from src.services.youtube_client import YouTubeClient
            self._clients["youtube"] = YouTubeClient()
        return self._clients["youtube"]

    def _get_instagram(self):
        if "instagram" not in self._clients:
            from src.services.instagram_client import InstagramClient
            self._clients["instagram"] = InstagramClient()
        return self._clients["instagram"]

    def _get_tiktok(self):
        if "tiktok" not in self._clients:
            from src.services.tiktok_client import TikTokClient
            self._clients["tiktok"] = TikTokClient()
        return self._clients["tiktok"]

    def publish(
        self,
        video: FinalVideo,
        metadata: ScriptMetadata,
        video_id: str,
    ) -> PublishResult:
        """Publish video to all configured platforms."""
        result = PublishResult()

        for platform in self.platforms:
            try:
                pub_result = self._publish_to_platform(platform, video, metadata)
                setattr(result, platform.value, pub_result)

                # Save to DB
                self.db.save_publication(
                    pub_id=uuid.uuid4().hex[:12],
                    video_id=video_id,
                    platform=platform.value,
                    platform_video_id=pub_result.platform_video_id,
                    url=pub_result.url,
                    status=pub_result.status.value,
                )
                logger.info(f"Published to {platform.value}: {pub_result.url}")
            except Exception as e:
                error_msg = str(e)[:200]
                logger.error(f"Failed to publish to {platform.value}: {error_msg}")
                failed = PlatformPublishResult(status=PublishStatus.FAILED, error=error_msg)
                setattr(result, platform.value, failed)
                self.db.save_publication(
                    pub_id=uuid.uuid4().hex[:12],
                    video_id=video_id,
                    platform=platform.value,
                    status="failed",
                )

        return result

    def _publish_to_platform(
        self, platform: Platform, video: FinalVideo, metadata: ScriptMetadata
    ) -> PlatformPublishResult:
        """Publish to a single platform."""
        if platform == Platform.YOUTUBE:
            return self._get_youtube().upload(video.path, metadata.youtube)

        if platform == Platform.INSTAGRAM:
            # Instagram requires a public URL — upload to S3 first
            video_url = self._upload_to_s3(video.path)
            return self._get_instagram().upload(video_url, metadata.instagram)

        if platform == Platform.TIKTOK:
            return self._get_tiktok().upload(video.path, metadata.tiktok)

        raise ValueError(f"Unknown platform: {platform}")

    @staticmethod
    def _upload_to_s3(file_path: str) -> str:
        """Upload video to S3 and return a presigned URL."""
        import os
        bucket = os.environ.get("AWS_S3_BUCKET", "")
        region = os.environ.get("AWS_REGION", "us-east-1")

        if not bucket:
            raise ValueError("AWS_S3_BUCKET not configured (needed for Instagram)")

        import boto3
        s3 = boto3.client("s3", region_name=region)
        key = f"content-farm/{Path(file_path).name}"

        s3.upload_file(file_path, bucket, key, ExtraArgs={"ContentType": "video/mp4"})

        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=3600,
        )
        logger.info(f"Uploaded to S3: {key}")
        return url
