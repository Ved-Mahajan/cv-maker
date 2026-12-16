import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    """Never touch the real user's config/data during tests."""
    import cv_maker.paths as paths_mod

    data_dir = tmp_path / "data"
    config_dir = tmp_path / "config"
    monkeypatch.setenv("XDG_DATA_HOME", str(data_dir))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_dir))
    monkeypatch.setattr(paths_mod, "user_data_dir", lambda *a, **kw: str(data_dir))
    monkeypatch.setattr(paths_mod, "user_config_dir", lambda *a, **kw: str(config_dir))
    yield


@pytest.fixture(scope="session")
def renderer():
    from cv_maker.render import Renderer

    r = Renderer()
    yield r
    r.cleanup()


@pytest.fixture
def sample():
    from cv_maker import profile_store

    return profile_store.load_sample()


class FakeClient:
    """Stands in for LLMClient: returns queued JSON answers in order."""

    label = "fake"

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def chat_json(self, system, user, cancel=None, max_tokens=8000):
        self.calls.append((system, user))
        if not self.answers:
            raise AssertionError("unexpected extra LLM call")
        a = self.answers.pop(0)
        return a(user) if callable(a) else a


@pytest.fixture
def fake_client():
    return FakeClient
