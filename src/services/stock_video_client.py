"""Stock video search and download client (Pexels / Pixabay)."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from loguru import logger

from src.utils.file_manager import temp_path
from src.utils.retry import with_retry

PEXELS_BASE_URL = "https://api.pexels.com"


class StockVideoClient:
    """Search and download royalty-free stock videos."""

    def __init__(self) -> None:
        self.pexels_key = os.environ.get("PEXELS_API_KEY", "")

    @with_retry(max_attempts=3, min_wait=1.0)
    def search_pexels(
        self,
        query: str,
        orientation: str = "portrait",
        min_duration: int = 3,
        per_page: int = 5,
    ) -> list[dict]:
        """Search Pexels for videos matching query."""
        if not self.pexels_key:
            raise ValueError("PEXELS_API_KEY not set")

        with httpx.Client(timeout=30.0) as client:
            resp = client.get(
                f"{PEXELS_BASE_URL}/videos/search",
                params={
                    "query": query,
                    "orientation": orientation,
                    "per_page": per_page,
                    "size": "medium",
                },
                headers={"Authorization": self.pexels_key},
            )
            resp.raise_for_status()
            data = resp.json()

        videos = []
        for v in data.get("videos", []):
            if v.get("duration", 0) >= min_duration:
                # Get best quality video file
                files = sorted(
                    v.get("video_files", []),
                    key=lambda f: f.get("height", 0),
                    reverse=True,
                )
                if files:
                    videos.append({
                        "id": v["id"],
                        "duration": v["duration"],
                        "width": files[0].get("width", 0),
                        "height": files[0].get("height", 0),
                        "url": files[0]["link"],
                        "is_vertical": files[0].get("height", 0) > files[0].get("width", 0),
                    })
        return videos

    @with_retry(max_attempts=3, min_wait=1.0)
    def download_video(self, url: str, output_path: str | None = None) -> str:
        """Download a video file from URL."""
        out = output_path or temp_path(".mp4")
        with httpx.Client(timeout=120.0, follow_redirects=True) as client:
            with client.stream("GET", url) as resp:
                resp.raise_for_status()
                with open(out, "wb") as f:
                    for chunk in resp.iter_bytes(8192):
                        f.write(chunk)
        logger.info(f"Downloaded video: {Path(out).stat().st_size / 1024 / 1024:.1f}MB")
        return out

    def search_and_download(
        self,
        query: str,
        min_duration: int = 3,
        prefer_vertical: bool = True,
    ) -> str | None:
        """Search for a video and download the best match."""
        orientation = "portrait" if prefer_vertical else "landscape"
        results = self.search_pexels(query, orientation=orientation, min_duration=min_duration)

        if not results and prefer_vertical:
            logger.info(f"No vertical results for '{query}', trying landscape")
            results = self.search_pexels(query, orientation="landscape", min_duration=min_duration)

        if not results:
            logger.warning(f"No stock video found for query: {query}")
            return None

        # Prefer vertical videos
        vertical = [v for v in results if v["is_vertical"]]
        best = vertical[0] if vertical else results[0]

        return self.download_video(best["url"])
