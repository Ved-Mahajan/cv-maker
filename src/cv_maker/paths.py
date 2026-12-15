"""File-system locations (works from source and inside a PyInstaller/AppImage bundle)."""

from __future__ import annotations

from pathlib import Path

from platformdirs import user_config_dir, user_data_dir

APP_NAME = "cv-maker"

PACKAGE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = PACKAGE_DIR / "templates"
ASSETS_DIR = PACKAGE_DIR / "assets"
BUNDLED_DATA_DIR = PACKAGE_DIR / "data"
QML_DIR = PACKAGE_DIR / "qml"


def data_dir() -> Path:
    p = Path(user_data_dir(APP_NAME, appauthor=False))
    p.mkdir(parents=True, exist_ok=True)
    return p


def config_dir() -> Path:
    p = Path(user_config_dir(APP_NAME, appauthor=False))
    p.mkdir(parents=True, exist_ok=True)
    return p


def profile_path() -> Path:
    return data_dir() / "profile.yaml"


def resolve_user_file(name: str) -> Path | None:
    """Image names in the profile are relative to the data dir, or absolute paths."""
    if not name:
        return None
    p = Path(name).expanduser()
    if p.is_absolute():
        return p
    for base in (data_dir(), BUNDLED_DATA_DIR):
        if (base / p).exists():
            return base / p
    return data_dir() / p
