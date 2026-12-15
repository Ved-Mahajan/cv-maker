import threading

from cv_maker.llm.pipeline import (
    Pipeline,
    check_cv_facts,
    corpus_numbers,
    profile_for_prompt,
    sanitize_cv,
    sanitize_letter,
)
from cv_maker.models import ParsedAd
from cv_maker.render import placeholder_letter

AD = {"company": "ACME GmbH", "role": "Data Analyst (m/w/d)", "language": "de", "contact_person": "Eva Muster",
      "recipient_lines": ["ACME GmbH", "z. Hd. Frau Eva Muster"], "address_lines": ["Weg 1", "10115 Berlin"],
      "requirements": ["Python"], "keywords": ["SQL"]}


def cv_answer(skill="Python", number="6"):
    return {"headline": "Data Analyst", "summary": "Analyst.",
            "experience": [{"id": "exp1", "bullets": [f"Saved {number} hours per week with Airflow."]}],
            "projects": [], "education": [{"id": "edu1", "bullets": []}], "volunteering": [],
            "skills": [{"category": "Tools", "items": [skill, "SQL"]}],
            "languages": [{"name": "Deutsch", "level": "Native"}], "certifications": [], "conferences": [],
            "publications": [], "awards": [], "interests": []}


LETTER = {"company": "ACME GmbH", "recipient_lines": ["ACME GmbH"], "address_lines": ["Weg 1", "10115 Berlin"],
          "title": "Bewerbung als Data Analyst (m/w/d)", "opening": "Sehr geehrte Frau Muster,",
          "sections": [{"heading": "Über mich", "paragraphs": ["Ich möchte bei ACME arbeiten."]},
                       {"heading": "Warum ACME GmbH", "paragraphs": ["Ich automatisiere Berichte."]},
                       {"heading": "Warum ich", "paragraphs": ["Ich arbeite strukturiert."]}],
          "closing_paragraph": "Ich freue mich auf ein Gespräch.", "closing": "Mit freundlichen Grüßen,",
          "enclosures": "Lebenslauf"}


def test_profile_for_prompt_has_no_contact_details(sample):
    d = profile_for_prompt(sample)
    text = str(d)
    assert sample.personal.email not in text and sample.personal.phone not in text
    assert "letter" not in d and "links" not in d


def test_invented_skill_and_number_detected(sample):
    allowed = corpus_numbers(str(profile_for_prompt(sample)))
    c, problems = sanitize_cv(cv_answer(skill="Kafka", number="99"), sample)
    problems += check_cv_facts(c, sample, allowed)
    assert any("Kafka" in p for p in problems)
    assert any("'99'" in p for p in problems)


def test_unknown_ids_dropped(sample):
    raw = cv_answer()
    raw["experience"].append({"id": "made-up", "bullets": ["x"]})
    c, problems = sanitize_cv(raw, sample)
    assert [t.id for t in c.experience] == ["exp1"]
    assert any("made-up" in p for p in problems)


def test_full_run_with_retry_and_fit(renderer, sample, fake_client):
    client = fake_client([AD, cv_answer(skill="Kafka"), cv_answer(), LETTER])
    pl = Pipeline(client, sample, renderer, "de", cancel=threading.Event())
    res = pl.run("A long job advert text " * 10, {"salary": ""}, "1. Mai 2026")
    assert res.cv_report.ok and res.letter_report.ok
    assert all("Kafka" not in i for s in res.cv.skills for i in s.items)
    assert "FIX THESE PROBLEMS" in client.calls[2][1]  # retry carried the fact-check feedback
    assert res.letter.opening == "Sehr geehrte Frau Muster,"


def test_invented_tool_removed_after_second_failure(renderer, sample, fake_client):
    client = fake_client([AD, cv_answer(skill="Kafka"), cv_answer(skill="Kafka"), LETTER])
    res = Pipeline(client, sample, renderer, "en").run("advert " * 30, {}, "1 May 2026")
    assert all("Kafka" not in i for s in res.cv.skills for i in s.items)
    assert any("Kafka" in n for n in res.notes)


def test_cover_letter_default_three_sections(sample):
    letter_en = placeholder_letter(sample, "en")
    assert len(letter_en.sections) == 3
    assert [s.heading for s in letter_en.sections] == ["About Me", "Why Company", "Why Me"]

    letter_de = placeholder_letter(sample, "de")
    assert len(letter_de.sections) == 3
    assert [s.heading for s in letter_de.sections] == ["Über mich", "Warum Firma", "Warum ich"]

    # Test sanitize_letter fallback headings
    raw = {
        "company": "TechCorp",
        "sections": [{"paragraphs": ["P1"]}, {"paragraphs": ["P2"]}, {"paragraphs": ["P3"]}],
    }
    sanitized_en = sanitize_letter(raw, ParsedAd(company="TechCorp"), "en")
    assert [s.heading for s in sanitized_en.sections] == ["About Me", "Why TechCorp", "Why Me"]

    sanitized_de = sanitize_letter(raw, ParsedAd(company="TechCorp"), "de")
    assert [s.heading for s in sanitized_de.sections] == ["Über mich", "Warum TechCorp", "Warum ich"]

