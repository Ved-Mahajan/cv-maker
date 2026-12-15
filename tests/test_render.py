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


def test_hidden_sections_summary_title_and_contact_lines(sample, renderer):
    from cv_maker import markdown_export
    from cv_maker.models import Publication

    p = sample.model_copy(deep=True)
    p.publications = [Publication(id="pub1", title="Fast Systems", venue="SysConf", date="2024-05")]
    c = render.default_cv_content(p, "en")
    c.summary_title = "About Me"
    c.contact_lines = ["custom@example.com", "+49 30 123456"]

    d_full = render.build_cv_data(p, c, "en", None)
    assert d_full["labels"]["profile"] == "About Me"
    assert [seg[0]["t"] for seg in d_full["contact"]] == ["custom@example.com", "+49 30 123456"]
    assert any(sec["kind"] == "pubs" for sec in d_full["main"])

    # Turn off publications, summary (About Me), and contact non-destructively
    c.hidden_sections = ["publications", "summary", "contact"]
    d_hidden = render.build_cv_data(p, c, "en", None)
    assert not any(sec["kind"] == "pubs" for sec in d_hidden["main"])
    assert d_hidden["summary"] == []
    assert d_hidden["contact"] == []
    md = markdown_export.cv_to_markdown(p, c, "en")
    assert "## About Me" not in md
    assert "Fast Systems" not in md

    # Underlying content stays intact when re-enabled
    assert len(c.publications) == 1
    assert c.summary != ""
    assert renderer.measure("cv", d_hidden).ok
