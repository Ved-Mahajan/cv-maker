from cv_maker import ats, markdown_export, render, workspace_store
from cv_maker.models import (
    ApplicationRecord,
    Experience,
    RequirementMatch,
    TEntry,
)


def test_inferred_importance_capped_at_meaningful():
    r1 = RequirementMatch(requirement="Kubernetes", importance="critical", evidence_tier="inferred")
    assert r1.importance == "meaningful"
    r2 = RequirementMatch(requirement="Python", importance="critical", evidence_tier="stated")
    assert r2.importance == "critical"


def test_cv_ats_template_one_page_and_photo_toggle(renderer, sample):
    c = render.default_cv_content(sample, "en")
    data_no_photo = render.build_cv_data(sample, c, "en", None)
    rep = renderer.measure("cv_ats", data_no_photo)
    assert rep.ok, rep
    pdf_bytes = renderer.pdf("cv_ats", data_no_photo)
    assert pdf_bytes.startswith(b"%PDF")

    report = ats.verify_ats_pdf(
        pdf_bytes, sample, c, lang="en", template="cv_ats",
        keywords=["Python", "Kubernetes", "NonexistentTool"],
        role="Senior Data Scientist",
    )
    assert report.score >= 90, report.issues
    assert report.grade == "A"
    assert report.keyword_coverage is not None
    assert "Python" in report.keyword_coverage.present
    assert "NonexistentTool" in report.keyword_coverage.missing


def test_ats_payload_lints_and_title_check(sample):
    sample.experience = [
        Experience(id="e1", title="Engineer at Acme", employer="Acme (Cloud Division)",
                   start="2021-01", description="2019-2020 prior stint"),
    ]
    c = render.default_cv_content(sample)
    c.experience = [TEntry(id="e1", title="Senior Engineer at Acme", bullets=["Did work"])]
    lints = ats.lint_payload(sample, c)
    codes = {l.code for l in lints}
    assert {"employer-in-role", "parenthetical-in-company", "multiple-date-ranges"} <= codes

    changes = ats.check_title_changes(sample, c)
    assert len(changes) == 1
    assert changes[0].profile_title == "Engineer at Acme"
    assert changes[0].tailored_title == "Senior Engineer at Acme"


def test_markdown_export_and_workspace_store(tmp_path, sample):
    c = render.default_cv_content(sample, "en")
    md = markdown_export.cv_to_markdown(sample, c, "en")
    assert sample.personal.full_name in md
    assert "## Technical Skills" in md

    rec1 = ApplicationRecord(company="Acme", role="ML Engineer", score=4.5, status="evaluated")
    saved, created = workspace_store.upsert_application(rec1)
    assert created and saved.number == 1

    rec2 = ApplicationRecord(company="Acme", role="ML Engineer", score=4.8, status="applied")
    merged, created2 = workspace_store.upsert_application(rec2)
    assert not created2 and merged.number == 1 and merged.status == "applied"

    zip_path = tmp_path / "backup.zip"
    workspace_store.export_backup_zip(zip_path)
    assert zip_path.exists()
    restored = workspace_store.import_backup_zip(zip_path)
    assert "applications.json" in restored
