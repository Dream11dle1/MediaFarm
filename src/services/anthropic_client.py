"""Wrapper around Anthropic API for text generation."""

from __future__ import annotations

import json
import os

import anthropic
from loguru import logger

from src.utils.retry import with_retry


class AnthropicClient:
    """Anthropic Claude API client for script/topic generation."""

    MODEL = "claude-sonnet-4-20250514"
    MAX_TOKENS = 4096

    def __init__(self) -> None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
        self.client = anthropic.Anthropic(api_key=api_key)

    @with_retry(max_attempts=3, min_wait=2.0)
    def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.8) -> str:
        """Generate text completion and return raw text."""
        message = self.client.messages.create(
            model=self.MODEL,
            max_tokens=self.MAX_TOKENS,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return message.content[0].text

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.7) -> dict | list:
        """Generate text and parse as JSON."""
        raw = self.generate_text(system_prompt, user_prompt, temperature)
        # Strip markdown code fences if present
        text = raw.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse JSON, attempting extraction: {text[:200]}")
            # Try to find JSON in the response
            start = text.find("[") if "[" in text else text.find("{")
            end = text.rfind("]") + 1 if "]" in text else text.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
            raise

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Estimate cost in USD for Claude Sonnet."""
        # Claude Sonnet pricing: $3/1M input, $15/1M output
        return (input_tokens * 3.0 + output_tokens * 15.0) / 1_000_000
