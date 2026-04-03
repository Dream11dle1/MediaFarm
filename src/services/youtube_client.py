"""YouTube Data API v3 client for Shorts upload."""

from __future__ import annotations

import os
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from loguru import logger

from src.models.schemas import PlatformMetadata, PlatformPublishResult, PublishStatus
from src.utils.retry import with_retry


class YouTubeClient:
    """Upload videos to YouTube as Shorts."""

    SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

    def __init__(self) -> None:
        client_id = os.environ.get("YOUTUBE_CLIENT_ID", "")
        client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "")
        refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "")

        if not all([client_id, client_secret, refresh_token]):
            raise ValueError("YouTube credentials not configured")

        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            client_id=client_id,
            client_secret=client_secret,
            token_uri="https://oauth2.googleapis.com/token",
        )
        self.youtube = build("youtube", "v3", credentials=creds)

    @with_retry(max_attempts=3, min_wait=5.0)
    def upload(
        self, video_path: str, metadata: PlatformMetadata, category_id: str = "22"
    ) -> PlatformPublishResult:
        """Upload a video to YouTube."""
        if not Path(video_path).exists():
            return PlatformPublishResult(
                status=PublishStatus.FAILED, error="Video file not found"
            )

        # Ensure #Shorts in description
        description = metadata.description
        if "#Shorts" not in description:
            description += "\n\n#Shorts"

        body = {
            "snippet": {
                "title": metadata.title[:100],
                "description": description[:5000],
                "tags": metadata.tags[:500] if metadata.tags else [],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
                "madeForKids": False,
            },
        }

        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True,
            chunksize=10 * 1024 * 1024,
        )

        request = self.youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info(f"YouTube upload progress: {int(status.progress() * 100)}%")

        video_id = response["id"]
        url = f"https://youtube.com/shorts/{video_id}"
        logger.info(f"YouTube upload complete: {url}")

        return PlatformPublishResult(
            status=PublishStatus.PUBLISHED,
            platform_video_id=video_id,
            url=url,
        )
