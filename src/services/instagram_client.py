"""Instagram Graph API client for Reels publishing."""

from __future__ import annotations

import os
import time

import httpx
from loguru import logger

from src.models.schemas import PlatformMetadata, PlatformPublishResult, PublishStatus
from src.utils.retry import with_retry

GRAPH_API_BASE = "https://graph.facebook.com"


class InstagramClient:
    """Publish Reels to Instagram via Graph API."""

    def __init__(self) -> None:
        self.access_token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
        self.user_id = os.environ.get("INSTAGRAM_USER_ID", "")
        self.api_version = "v18.0"

        if not self.access_token or not self.user_id:
            raise ValueError("Instagram credentials not configured")

    @with_retry(max_attempts=3, min_wait=5.0)
    def upload(
        self, video_url: str, metadata: PlatformMetadata
    ) -> PlatformPublishResult:
        """Upload a Reel to Instagram.

        Args:
            video_url: Public URL of the video (e.g., S3 presigned URL).
            metadata: Instagram metadata with caption and hashtags.
        """
        caption = metadata.caption
        if metadata.hashtags:
            hashtag_str = " ".join(f"#{h.lstrip('#')}" for h in metadata.hashtags)
            if hashtag_str not in caption:
                caption += f"\n\n{hashtag_str}"

        with httpx.Client(timeout=120.0) as client:
            # Step 1: Create media container
            resp = client.post(
                f"{GRAPH_API_BASE}/{self.api_version}/{self.user_id}/media",
                params={
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption[:2200],
                    "access_token": self.access_token,
                },
            )
            resp.raise_for_status()
            container_id = resp.json()["id"]
            logger.info(f"Instagram container created: {container_id}")

            # Step 2: Wait for processing
            self._wait_for_container(client, container_id)

            # Step 3: Publish
            resp = client.post(
                f"{GRAPH_API_BASE}/{self.api_version}/{self.user_id}/media_publish",
                params={
                    "creation_id": container_id,
                    "access_token": self.access_token,
                },
            )
            resp.raise_for_status()
            media_id = resp.json()["id"]

        url = f"https://www.instagram.com/reel/{media_id}/"
        logger.info(f"Instagram Reel published: {url}")

        return PlatformPublishResult(
            status=PublishStatus.PUBLISHED,
            platform_video_id=media_id,
            url=url,
        )

    def _wait_for_container(
        self, client: httpx.Client, container_id: str, max_wait: int = 300
    ) -> None:
        """Poll container status until FINISHED."""
        start = time.time()
        while time.time() - start < max_wait:
            resp = client.get(
                f"{GRAPH_API_BASE}/{self.api_version}/{container_id}",
                params={
                    "fields": "status_code",
                    "access_token": self.access_token,
                },
            )
            status = resp.json().get("status_code", "")
            if status == "FINISHED":
                return
            if status == "ERROR":
                raise RuntimeError(f"Instagram container processing failed: {resp.json()}")
            logger.debug(f"Instagram container {container_id}: {status}")
            time.sleep(10)
        raise TimeoutError("Instagram container processing timed out")
