"""Smoke tests for the Settings class."""

from pathlib import Path

from pydantic import SecretStr

from wiki_rag.config import Settings, settings


def test_settings_loaded_from_env() -> None:
    """The singleton `settings` is built without raising and has typed fields."""
    assert isinstance(settings, Settings)
    assert isinstance(settings.openai_api_key, SecretStr)
    assert isinstance(settings.vault_corpus_path, Path)
    assert isinstance(settings.chunk_size, int) and settings.chunk_size > 0
