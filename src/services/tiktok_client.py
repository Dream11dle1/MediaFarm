"""TikTok Content Posting API v2 client."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from loguru import logger

from src.models.schemas import PlatformMetadata, PlatformPublishResult, PublishStatus
from src.utils.retry import with_retry

TIKTOK_BASE_URL = "https://open.tiktokapis.com"


class TikTokClient:
    """Publish videos to TikTok via Content Posting API."""

    def __init__(self) -> None:
        self.access_token = os.environ.get("TIKTOK_ACCESS_TOKEN", "")
        if not self.access_token:
            raise ValueError("TIKTOK_ACCESS_TOKEN not configured")

    @with_retry(max_attempts=3, min_wait=5.0)
    def upload(
        self,
        video_path: str,
        metadata: PlatformMetadata,
        privacy_level: str = "PUBLIC_TO_EVERYONE",
        cover_timestamp_ms: int = 1000,
    ) -> PlatformPublishResult:
        """Upload a video to TikTok."""
        if not Path(video_path).exists():
            return PlatformPublishResult(
                status=PublishStatus.FAILED, error="Video file not found"
            )

        file_size = Path(video_path).stat().st_size
        caption = metadata.caption
        if metadata.hashtags:
            hashtag_str = " ".join(f"#{h.lstrip('#')}" for h in metadata.hashtags[:5])
            if hashtag_str not in caption:
                caption += f" {hashtag_str}"

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        }

        with httpx.Client(timeout=300.0) as client:
            # Step 1: Initialize upload
            init_resp = client.post(
                f"{TIKTOK_BASE_URL}/v2/post/publish/inbox/video/init/",
                headers=headers,
                json={
                    "post_info": {
                        "title": caption[:300],
                        "privacy_level": privacy_level,
                        "disable_duet": False,
                        "disable_stitch": False,
                        "disable_comment": False,
                        "video_cover_timestamp_ms": cover_timestamp_ms,
                    },
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": file_size,
                        "chunk_size": min(file_size, 10 * 1024 * 1024),
                        "total_chunk_count": max(1, file_size // (10 * 1024 * 1024) + 1),
                    },
                },
            )
            init_resp.raise_for_status()
            init_data = init_resp.json().get("data", {})
            publish_id = init_data.get("publish_id", "")
            upload_url = init_data.get("upload_url", "")

            if not upload_url:
                raise RuntimeError(f"TikTok init failed: {init_resp.json()}")

            # Step 2: Upload video chunks
            chunk_size = 10 * 1024 * 1024
            with open(video_path, "rb") as f:
                chunk_idx = 0
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    offset = chunk_idx * chunk_size
                    upload_headers = {
                        "Content-Range": f"bytes {offset}-{offset + len(chunk) - 1}/{file_size}",
                        "Content-Type": "video/mp4",
                    }
                    upload_resp = client.put(upload_url, content=chunk, headers=upload_headers)
                    upload_resp.raise_for_status()
                    chunk_idx += 1
                    logger.debug(f"TikTok chunk {chunk_idx} uploaded")

        logger.info(f"TikTok upload complete: publish_id={publish_id}")

        return PlatformPublishResult(
            status=PublishStatus.PUBLISHED,
            platform_video_id=publish_id,
            url=f"https://www.tiktok.com/@me/video/{publish_id}",
        )
