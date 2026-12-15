from pathlib import Path

import pytest

from cv_maker import importer
from cv_maker.models import Experience, Profile

REF_PDF = Path.home() / "Documents/for_jobs/data_science/CV.pdf"


@pytest.mark.skipif(not REF_PDF.exists(), reason="reference PDF not available")
def test_pdf_text_two_column():
    text = importer.pdf_text(REF_PDF)
    assert "PROFESSIONAL EXPERIENCE" in text and "TECHNICAL SKILLS" in text
    # sidebar and main column are not interleaved line by line
    assert text.index("INTERESTS") < text.index("PROFESSIONAL EXPERIENCE")


def test_profile_from_text_cleans_dates(fake_client):
    raw = {"personal": {"first_name": "A", "last_name": "B", "headline": "X", "email": "a@b.c", "city": "C"},
           "experience": [{"title": "Dev", "employer": "Co", "start": "09/2021", "end": "present",
                           "bullets": ["Did things"]},
                          {"title": "Old", "employer": "Co2", "start": "Summer 2019", "end": "2020"}],
           "uncertain": ["personal.email"]}
    p, uncertain = importer.profile_from_text(fake_client([raw]), "cv text")
    assert p.experience[0].start == "2021-09" and p.experience[0].current
    assert p.experience[0].bullets[0].text == "Did things"
    assert p.experience[1].start == ""
    assert "experience[1].start" in uncertain and "personal.email" in uncertain


def test_merge_deduplicates(sample):
    new = Profile(experience=[sample.experience[0].model_copy(),
                              Experience(title="New job", employer="NewCo", start="2024-01")])
    merged = importer.merge(sample, new)
    titles = [e.title for e in merged.experience]
    assert titles.count(sample.experience[0].title) == 1
    assert "New job" in titles
