"""Load / save the master profile as YAML."""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from .models import Profile
from .paths import BUNDLED_DATA_DIR, data_dir, profile_path

SAMPLE_PROFILE = BUNDLED_DATA_DIR / "sample_profile.yaml"


def load(path: Path | None = None) -> Profile:
    path = path or profile_path()
    with open(path, encoding="utf-8") as fh:
        return Profile.model_validate(yaml.safe_load(fh) or {})


def save(profile: Profile, path: Path | None = None) -> Path:
    path = path or profile_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        yaml.safe_dump(profile.model_dump(mode="json"), fh, allow_unicode=True, sort_keys=False, width=100)
    tmp.replace(path)
    return path


def exists() -> bool:
    return profile_path().exists()


def load_sample() -> Profile:
    return load(SAMPLE_PROFILE)


def import_image(src: str, stem: str) -> str:
    """Copy an image the user picked into the data dir; return the stored file name."""
    p = Path(src).expanduser()
    name = f"{stem}{p.suffix.lower()}"
    shutil.copy(p, data_dir() / name)
    return name
