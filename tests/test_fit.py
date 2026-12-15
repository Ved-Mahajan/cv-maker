from cv_maker.fit import Workbench, problem_text, trim_cv, trim_letter
from cv_maker.models import LetterContent, LetterSection, TEntry
from cv_maker.render import default_cv_content

LONG = ("Delivered a measurable improvement to an important process by coordinating several teams and "
        "documenting every step carefully for future reuse.")


def overfull_cv(sample):
    c = default_cv_content(sample)
    c.summary = " ".join([sample.summary] * 4)
    for t in c.experience + c.education + c.projects:
        t.bullets = [LONG] * 6
    c.skills = [{"category": f"Cat {i}", "items": [s for cat in sample.skills for s in cat.skills]}
                for i in range(4)]
    return c


def test_overflow_detected_and_trimmed(renderer, sample):
    wb = Workbench(renderer, sample, "en")
    c = overfull_cv(sample)
    rep = wb.measure_cv(c)
    assert not rep.ok
    assert rep.sidebar_free_pt < 0
    assert "too long" in problem_text("cv", rep)
    fixed, removed, rep2 = trim_cv(wb, c)
    assert rep2.ok, rep2
    assert rep2.pages == 1 and rep2.sidebar_free_pt >= -0.5
    assert removed
    assert fixed.experience and fixed.experience[0].bullets  # most recent job always kept


def test_letter_trimmed_to_one_page(renderer, sample):
    wb = Workbench(renderer, sample, "de")
    para = " ".join([LONG] * 10)
    L = LetterContent(company="ACME", recipient_lines=["ACME GmbH"], address_lines=["Str. 1", "12345 Ort"],
                      title="Bewerbung als Analyst", opening="Sehr geehrte Damen und Herren,",
                      sections=[LetterSection(heading=f"Teil {i}", paragraphs=[para]) for i in range(3)],
                      closing_paragraph=LONG + " " + LONG, closing="Mit freundlichen Grüßen,",
                      enclosures="Lebenslauf")
    assert not wb.measure_letter(L, "Analyst", "1. Mai 2026").ok
    fixed, removed, rep = trim_letter(wb, L, "Analyst", "1. Mai 2026")
    assert rep.ok and rep.pages == 1
    assert len(fixed.sections) == 3  # sentences go first, sections stay
