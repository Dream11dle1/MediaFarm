"""Telegram bot for pipeline notifications and alerts."""

from __future__ import annotations

import os

import httpx
from loguru import logger

from src.utils.retry import with_retry

TELEGRAM_API = "https://api.telegram.org"


class TelegramNotifier:
    """Send notifications via Telegram Bot API."""

    def __init__(self) -> None:
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")

    @property
    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    @with_retry(max_attempts=3, min_wait=1.0)
    def send_message(self, text: str, parse_mode: str = "HTML") -> None:
        """Send a text message."""
        if not self.enabled:
            logger.debug(f"Telegram disabled, skipping: {text[:100]}")
            return

        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{TELEGRAM_API}/bot{self.bot_token}/sendMessage",
                json={
                    "chat_id": self.chat_id,
                    "text": text[:4096],
                    "parse_mode": parse_mode,
                },
            )
            resp.raise_for_status()

    def send_video_report(
        self,
        topic_title: str,
        video_id: str,
        publish_results: dict[str, dict],
    ) -> None:
        """Send a formatted report after video publication."""
        lines = [
            f"<b>Video Published</b>",
            f"<b>Topic:</b> {topic_title}",
            f"<b>ID:</b> <code>{video_id}</code>",
            "",
        ]
        for platform, result in publish_results.items():
            status = result.get("status", "unknown")
            url = result.get("url", "")
            emoji = "OK" if status == "published" else "FAIL"
            lines.append(f"  {emoji} <b>{platform}:</b> {url or status}")

        self.send_message("\n".join(lines))

    def send_alert(self, title: str, message: str) -> None:
        """Send an alert/error notification."""
        text = f"<b>ALERT: {title}</b>\n\n{message}"
        self.send_message(text)

    def send_budget_warning(self, spent: float, limit: float) -> None:
        """Send budget threshold warning."""
        pct = (spent / limit * 100) if limit > 0 else 0
        self.send_alert(
            "Budget Warning",
            f"Daily spend: ${spent:.2f} / ${limit:.2f} ({pct:.0f}%)",
        )
