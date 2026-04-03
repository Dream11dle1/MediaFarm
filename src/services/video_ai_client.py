"""AI video generation client (Runway ML / Kling / Minimax)."""

from __future__ import annotations

import asyncio
import os
import time

import httpx
from loguru import logger

from src.utils.file_manager import temp_path
from src.utils.retry import with_retry


class VideoAIClient:
    """Generate short video clips from text prompts using AI APIs."""

    def __init__(self) -> None:
        self.runway_key = os.environ.get("RUNWAY_API_KEY", "")
        self.kling_key = os.environ.get("KLING_API_KEY", "")
        self.minimax_key = os.environ.get("MINIMAX_API_KEY", "")

    def _get_provider(self) -> str:
        if self.runway_key:
            return "runway"
        if self.kling_key:
            return "kling"
        if self.minimax_key:
            return "minimax"
        raise ValueError("No AI video API key configured (RUNWAY/KLING/MINIMAX)")

    @with_retry(max_attempts=3, min_wait=5.0)
    def generate_clip(self, prompt: str, duration: float = 5.0, aspect_ratio: str = "9:16") -> str:
        """Generate a video clip from a text prompt. Returns path to downloaded video."""
        provider = self._get_provider()
        if provider == "runway":
            return self._generate_runway(prompt, duration, aspect_ratio)
        if provider == "kling":
            return self._generate_kling(prompt, duration, aspect_ratio)
        return self._generate_minimax(prompt, duration, aspect_ratio)

    def _generate_runway(self, prompt: str, duration: float, aspect_ratio: str) -> str:
        """Generate via Runway Gen-3 API."""
        with httpx.Client(timeout=300.0) as client:
            # Initiate generation
            resp = client.post(
                "https://api.dev.runwayml.com/v1/image_to_video",
                headers={
                    "Authorization": f"Bearer {self.runway_key}",
                    "X-Runway-Version": "2024-11-06",
                },
                json={
                    "promptText": prompt,
                    "model": "gen3a_turbo",
                    "duration": min(int(duration), 10),
                    "ratio": aspect_ratio.replace(":", ":"),
                },
            )
            resp.raise_for_status()
            task_id = resp.json()["id"]

            # Poll for completion
            return self._poll_runway(client, task_id)

    def _poll_runway(self, client: httpx.Client, task_id: str, max_wait: int = 300) -> str:
        """Poll Runway task until completion."""
        start = time.time()
        while time.time() - start < max_wait:
            resp = client.get(
                f"https://api.dev.runwayml.com/v1/tasks/{task_id}",
                headers={
                    "Authorization": f"Bearer {self.runway_key}",
                    "X-Runway-Version": "2024-11-06",
                },
            )
            resp.raise_for_status()
            data = resp.json()

            status = data.get("status", "")
            if status == "SUCCEEDED":
                output_url = data["output"][0]
                return self._download(client, output_url)
            if status == "FAILED":
                raise RuntimeError(f"Runway generation failed: {data.get('failure', 'unknown')}")

            logger.debug(f"Runway task {task_id}: {status}, waiting...")
            time.sleep(10)

        raise TimeoutError(f"Runway task {task_id} timed out after {max_wait}s")

    def _generate_kling(self, prompt: str, duration: float, aspect_ratio: str) -> str:
        """Generate via Kling AI API."""
        with httpx.Client(timeout=300.0) as client:
            resp = client.post(
                "https://api.klingai.com/v1/videos/text2video",
                headers={"Authorization": f"Bearer {self.kling_key}"},
                json={
                    "prompt": prompt,
                    "duration": str(min(int(duration), 10)),
                    "aspect_ratio": aspect_ratio,
                    "model": "kling-v1",
                },
            )
            resp.raise_for_status()
            task_id = resp.json()["data"]["task_id"]

            # Poll
            start = time.time()
            while time.time() - start < 300:
                resp = client.get(
                    f"https://api.klingai.com/v1/videos/text2video/{task_id}",
                    headers={"Authorization": f"Bearer {self.kling_key}"},
                )
                data = resp.json().get("data", {})
                if data.get("task_status") == "succeed":
                    video_url = data["task_result"]["videos"][0]["url"]
                    return self._download(client, video_url)
                if data.get("task_status") == "failed":
                    raise RuntimeError(f"Kling generation failed: {data}")
                time.sleep(10)

            raise TimeoutError("Kling task timed out")

    def _generate_minimax(self, prompt: str, duration: float, aspect_ratio: str) -> str:
        """Generate via Minimax Video API."""
        with httpx.Client(timeout=300.0) as client:
            resp = client.post(
                "https://api.minimax.chat/v1/video_generation",
                headers={"Authorization": f"Bearer {self.minimax_key}"},
                json={
                    "prompt": prompt,
                    "model": "video-01",
                },
            )
            resp.raise_for_status()
            task_id = resp.json()["task_id"]

            start = time.time()
            while time.time() - start < 300:
                resp = client.get(
                    f"https://api.minimax.chat/v1/query/video_generation?task_id={task_id}",
                    headers={"Authorization": f"Bearer {self.minimax_key}"},
                )
                data = resp.json()
                if data.get("status") == "Success":
                    video_url = data["file_id"]
                    return self._download(client, video_url)
                if data.get("status") == "Failed":
                    raise RuntimeError(f"Minimax generation failed: {data}")
                time.sleep(10)

            raise TimeoutError("Minimax task timed out")

    @staticmethod
    def _download(client: httpx.Client, url: str) -> str:
        out = temp_path(".mp4")
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with open(out, "wb") as f:
                for chunk in resp.iter_bytes(8192):
                    f.write(chunk)
        return out

    async def generate_clips_async(
        self, prompts: list[dict], aspect_ratio: str = "9:16"
    ) -> list[str]:
        """Generate multiple clips concurrently."""
        loop = asyncio.get_event_loop()
        tasks = [
            loop.run_in_executor(
                None, self.generate_clip, p["prompt"], p.get("duration", 5.0), aspect_ratio
            )
            for p in prompts
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)

    @staticmethod
    def estimate_cost(provider: str, duration: float) -> float:
        """Estimate cost per clip."""
        costs = {
            "runway": 0.50,    # ~$0.50 per 5s clip
            "kling": 0.20,
            "minimax": 0.15,
        }
        return costs.get(provider, 0.50) * (duration / 5.0)
