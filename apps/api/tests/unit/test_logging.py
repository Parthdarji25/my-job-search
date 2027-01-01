import io
import sys

import pytest
import structlog

from app.core.logging import configure_logging


def test_logging_follows_the_current_output_stream(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A stream that was replaced and closed after start-up must not break every later request."""
    first = io.StringIO()
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", first)
        configure_logging(json=True)
    first.close()
    structlog.get_logger().info("still works")
    assert "still works" in capsys.readouterr().out
