"""App settings (JSON in the config dir) and API-key storage (OS keyring, file fallback)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from pydantic import BaseModel

from .paths import config_dir

KEYRING_SERVICE = "cv-maker"


class LLMSettings(BaseModel):
    mode: str = ""  # "local" | "antigravity" | "cloud" | "" (not configured)
    provider: str = "ollama"  # key in llm.client.PROVIDERS
    model: str = ""
    base_url: str = ""  # for "custom", non-default Ollama host, or custom agy binary path
    use_g1_credits: bool = False  # allow Antigravity AI Pro credit overflow when quota runs out


class Settings(BaseModel):
    llm: LLMSettings = LLMSettings()
    language: str = "en"
    theme: str = "light"  # "light" | "dark" | "system"
    sidebar_collapsed: bool = False
    cv_template: str = "two_column"  # "two_column" | "ats_single"
    include_photo: bool = True
    market_preset: str = "dach"  # "dach" | "international"
    followup_days: list[int] = [7, 14]
    export_dir: str = ""
    export_sources: bool = False
    export_markdown: bool = False
    onboarded: bool = False


def _settings_path() -> Path:
    return config_dir() / "settings.json"


def load_settings() -> Settings:
    p = _settings_path()
    if p.exists():
        try:
            return Settings.model_validate_json(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return Settings()


def save_settings(s: Settings) -> None:
    _settings_path().write_text(s.model_dump_json(indent=2), encoding="utf-8")


# ------------------------------------------------------------------ secrets


def _keyring():
    try:
        import keyring
        from keyring.backends import fail

        kr = keyring.get_keyring()
        if isinstance(kr, fail.Keyring):
            return None
        return keyring
    except Exception:
        return None


def _secrets_file() -> Path:
    return config_dir() / "secrets.json"


def keyring_available() -> bool:
    return _keyring() is not None


def get_api_key(provider: str) -> str:
    env = os.environ.get(f"CV_MAKER_{provider.upper()}_API_KEY")
    if env:
        return env
    kr = _keyring()
    if kr is not None:
        try:
            v = kr.get_password(KEYRING_SERVICE, provider)
            if v:
                return v
        except Exception:
            pass
    f = _secrets_file()
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8")).get(provider, "")
        except Exception:
            return ""
    return ""


def set_api_key(provider: str, key: str) -> str:
    """Store a key. Returns where it went: 'keyring' or 'file'."""
    kr = _keyring()
    if kr is not None:
        try:
            if key:
                kr.set_password(KEYRING_SERVICE, provider, key)
            else:
                try:
                    kr.delete_password(KEYRING_SERVICE, provider)
                except Exception:
                    pass
            return "keyring"
        except Exception:
            pass
    f = _secrets_file()
    data = {}
    if f.exists():
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    if key:
        data[provider] = key
    else:
        data.pop(provider, None)
    f.write_text(json.dumps(data), encoding="utf-8")
    if os.name != "nt":
        os.chmod(f, 0o600)
    return "file"
