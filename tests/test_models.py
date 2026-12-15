import pytest
from pydantic import ValidationError

from cv_maker import profile_store
from cv_maker.models import Experience, Profile


def test_dates_validated():
    assert Experience(start="2023-09").start == "2023-09"
    assert Experience(start="2023").start == "2023"
    with pytest.raises(ValidationError):
        Experience(start="Sept 2023")
    with pytest.raises(ValidationError):
        Experience(start="2023-13")


def test_missing_required():
    p = Profile()
    missing = p.missing_required()
    assert "Personal → First name" in missing
    assert "Personal → Email" in missing


def test_sample_profile_complete(sample):
    assert sample.missing_required() == []


def test_yaml_round_trip(tmp_path, sample):
    path = tmp_path / "p.yaml"
    profile_store.save(sample, path)
    again = profile_store.load(path)
    assert again == sample
