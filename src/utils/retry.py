"""Retry utilities with exponential backoff using tenacity."""

from __future__ import annotations

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from loguru import logger


def with_retry(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 30.0,
    retry_on: tuple = (Exception,),
):
    """Decorator: retry with exponential backoff."""
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception_type(retry_on),
        before_sleep=lambda state: logger.warning(
            f"Retry {state.attempt_number}/{max_attempts} for {state.fn.__name__}: {state.outcome.exception()}"
        ),
        reraise=True,
    )
