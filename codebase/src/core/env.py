from __future__ import annotations

from pathlib import Path


def load_dotenv_if_available(path: str | Path = ".env") -> None:
    """Load a local .env file when python-dotenv is installed.

    The app still works without python-dotenv; users can set environment
    variables directly in the shell.
    """

    try:
        from dotenv import load_dotenv  # type: ignore[import-not-found]
    except Exception:
        return
    load_dotenv(Path(path))

