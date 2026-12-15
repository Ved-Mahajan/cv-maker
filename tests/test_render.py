import io
from pathlib import Path

import pytest

from cv_maker import i18n, profile_store, render
from cv_maker.models import LetterContent, LetterSection

REF_DIR = Path.home() / "Documents/for_jobs/data_science"
PRIVATE_PROFILE = Path.home() / ".local/share/cv-maker/profile.yaml"


def test_sample_cv_one_page_en_de(renderer, sample):
    for lang in ("en", "de"):
        data = render.build_cv_data(sample, render.default_cv_content(sample, lang), lang, None)
        rep = renderer.measure("cv", data)
        assert rep.ok, rep
        assert renderer.pdf("cv", data).startswith(b"%PDF")


def test_german_labels_and_dates(sample):
    data = render.build_cv_data(sample, render.default_cv_content(sample, "de"), "de", None)
    titles = [m["title"] for m in data["main"]]
    assert "Berufserfahrung" in titles and "Ausbildung" in titles
    assert data["main"][0]["entries"][0]["dates"].endswith("heute")
    assert i18n.fmt_letter_date("de", __import__("datetime").date(2026, 3, 5)) == "5. März 2026"
    assert i18n.fmt_range("2023-09", "2026-08", False, "en") == "Sept. 2023 – Aug. 2026"


def test_rich_text():
    assert i18n.rich("a **b** [c](https://x.y)") == [{"t": "a "}, {"b": "b"}, {"t": " "}, {"t": "c", "u": "https://x.y"}]
    assert i18n.clean("group's  data") == "group’s data"


def test_letter_without_signature(renderer, sample):
    L = LetterContent(company="ACME", recipient_lines=["ACME"], title="Application", opening="Dear Team,",
                      sections=[LetterSection(heading="Why", paragraphs=["Short."])], closing="Kind regards,")
    data = render.build_letter_data(sample, L, "Analyst", "en", "1 May 2026", None)
    assert renderer.measure("letter", data).ok


def _pixels_equal(a: bytes, b: bytes) -> int:
    from PIL import Image, ImageChops

    ia, ib = Image.open(io.BytesIO(a)).convert("RGB"), Image.open(io.BytesIO(b)).convert("RGB")
    assert ia.size == ib.size
    bbox = ImageChops.difference(ia, ib).getbbox()
    return 0 if bbox is None else (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])


@pytest.mark.skipif(not (REF_DIR / "CV.typ").exists() or not PRIVATE_PROFILE.exists(),
                    reason="private reference CV not available")
def test_fidelity_against_reference_cv(renderer):
    import typst

    p = profile_store.load(PRIVATE_PROFILE)
    if p.personal.photo and not Path(p.personal.photo).is_absolute():
        p.personal.photo = str(PRIVATE_PROFILE.parent / p.personal.photo)
    c = render.default_cv_content(p)
    c.projects_title = "Selected Data Science Project"
    c.publications = []
    data = render.build_cv_data(p, c, "en", renderer.stage_image(p.personal.photo, "photo"))
    new = renderer.png("cv", data, ppi=60)[0]
    ref = typst.compile(str(REF_DIR / "CV.typ"), format="png", ppi=60, ignore_system_fonts=True)
    # The only intended difference is the address format ("64289 Darmstadt" without the extra comma).
    assert _pixels_equal(new, ref) < 60 * 15
