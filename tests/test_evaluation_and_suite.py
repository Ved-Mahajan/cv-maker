from datetime import date

from cv_maker import career_suite, evaluation, outreach
from cv_maker.models import ApplicationRecord, EvaluationReport, RequirementMatch, SalaryObservation, StarStory


def test_two_pass_evaluator_and_provenance(sample, fake_client):
    pass1 = {
        "company": "Acme AI",
        "role": "Senior ML Engineer",
        "domain": "LLMOps",
        "function": "build",
        "seniority": "Senior",
        "remote": "full",
        "tldr": "Build evals and pipelines.",
        "geo_mismatch_warning": "",
        "sponsorship_quote": "",
        "sponsorship_stance": "unstated",
        "posted_label": "2 days ago",
        "requirements": [
            {"requirement": "Python", "importance": "critical", "evidence_tier": "stated", "jd_signal": "Must have Python"},
            {"requirement": "Rust", "importance": "high", "evidence_tier": "inferred", "jd_signal": ""},
        ],
        "comp": {"company_type": "Growth-stage startup", "advertised_range": "95k EUR", "reliability": "Medium"},
        "legitimacy_tier": "High Confidence",
        "legitimacy_signals": [{"name": "Freshness", "finding": "2 days ago", "weight": "positive"}],
        "keywords": ["Python", "ML"],
    }
    pass2 = {
        "archetype": "LLMOps",
        "culture_screen": "pass",
        "work_auth_status": "not_needed",
        "hard_stops": [],
        "dimension_scores": {"cv_match": 4.5},
        "global_score": 4.5,
        "evidence_confidence": "High",
        "confidence_gaps": [],
        "positioning_band": "target",
        "positioning_reason": "Matches experience.",
        "verdict_lead": "Apply. Strong fit.",
        "matches": [
            {"index": 0, "match": "strong", "evidence_or_gap": "Python in skills", "mitigation": ""},
            {"index": 1, "match": "missing", "evidence_or_gap": "No Rust", "mitigation": "Mention systems work"},
        ],
        "stories": [
            {"theme": "ML", "title": "Scaled pipeline", "situation": "Slow ETL", "task": "Speed up",
             "action": "Refactored", "result": "Cut latency by 999%", "reflection": "Measure first", "best_for": ["Scale"]},
        ],
    }
    client = fake_client([pass1, pass2])
    ev = evaluation.Evaluator(client, sample, "en")
    rep = ev.evaluate("Full JD text", url="https://acme.ai/jobs/1")
    assert rep.decision == "Apply"
    assert rep.requirements[0].importance == "critical"
    # Mandatory gate: inferred tier cannot stay high/critical
    assert rep.requirements[1].importance == "meaningful"
    # Story provenance guard flags 999% as unverified
    assert rep.stories[0].provenance == "story_only"
    assert "999" in rep.stories[0].unverified_numbers


def test_career_suite_followups_analytics_and_salary_gap():
    recs = [
        ApplicationRecord(
            company="A", role="R1", archetype="ML", company_type="Startup", ats_channel="greenhouse",
            score=4.5, status="applied", applied_date="2026-12-01",
            salary_observations=[
                SalaryObservation(kind="desired", amount=90000, currency="EUR"),
                SalaryObservation(kind="offered", amount=95000, currency="EUR"),
            ],
        ),
        ApplicationRecord(
            company="B", role="R2", archetype="ML", company_type="Startup", ats_channel="greenhouse",
            score=4.2, status="interview", applied_date="2026-12-01",
        ),
        ApplicationRecord(
            company="C", role="R3", archetype="PM", company_type="Enterprise", ats_channel="lever",
            score=2.8, status="rejected", applied_date="2026-12-01",
        ),
    ]
    due = career_suite.compute_due_followups(recs, [7, 14], today=date(2026, 12, 15))
    assert len(due) == 2

    gap = career_suite.analyze_salary_gap(recs[0])
    assert gap["gapVsDesired"] == 5000.0

    funnel = career_suite.compute_funnel_and_sankey(recs)
    assert funnel["total"] == 3 and funnel["applied"] == 3 and funnel["interviews"] == 1

    patterns = career_suite.analyze_rejection_patterns(recs)
    assert patterns["byArchetype"][0]["name"] == "ML"

    cal = career_suite.calibrate_scores(recs)
    assert cal[0]["band"] == "4.0–5.0" and cal[0]["advanceRate"] == 50.0

    gaps = career_suite.aggregate_skill_gaps([
        EvaluationReport(requirements=[RequirementMatch(requirement="Rust", importance="high", match="missing")])
    ])
    assert gaps[0]["skill"] == "Rust"


def test_linkedin_connections_csv_matcher(tmp_path):
    csv_file = tmp_path / "Connections.csv"
    csv_file.write_text(
        "Notes:\nFirst Name,Last Name,URL,Email Address,Company,Position,Connected On\n"
        "Jane,Doe,https://linkedin.com/in/janedoe,,Acme AI,Staff Engineer,01 Jan 2026\n",
        encoding="utf-8",
    )
    matches = outreach.match_linkedin_connections_csv(csv_file, "Acme AI")
    assert len(matches) == 1 and matches[0]["name"] == "Jane Doe"
