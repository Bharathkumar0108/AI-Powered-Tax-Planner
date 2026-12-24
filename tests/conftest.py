"""Shared pytest fixtures to isolate in-memory rate limiters between test functions."""

import pytest

from app.ai.routes import rate_limiter as ai_rate_limiter
from app.auth.routes import auth_rate_limiter


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    auth_rate_limiter.reset()
    ai_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()
    ai_rate_limiter.reset()
