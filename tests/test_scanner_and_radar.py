from cv_maker import radar, scanner


def test_liveness_classification():
    closed = scanner.classify_liveness("https://ex.com/jobs/1", "https://ex.com/jobs/1", 404, "Not found")
    assert closed.status == "closed"

    redir = scanner.classify_liveness("https://ex.com/jobs/123", "https://ex.com/careers", 200, "<p>Careers</p>")
    assert redir.status == "closed"

    iframe = scanner.classify_liveness(
        "https://ex.com/jobs/123", "https://ex.com/jobs/123", 200,
        '<iframe src="https://jobs.ashbyhq.com/acme/123"></iframe>',
    )
    assert iframe.status == "inconclusive"

    body = "<p>" + ("We are hiring a Senior Python Engineer with distributed systems experience. " * 6) + "</p>"
    active = scanner.classify_liveness("https://ex.com/jobs/123", "https://ex.com/jobs/123", 200, body)
    assert active.status == "active"


def test_ats_adapters_and_linkedin_alert():
    gh = scanner.parse_greenhouse_jobs("Acme", {
        "jobs": [{"title": "ML Engineer", "location": {"name": "Remote"},
                  "absolute_url": "https://boards.greenhouse.io/acme/1", "content": "<p>Python</p>"}]
    })
    assert len(gh) == 1 and gh[0].source == "greenhouse" and gh[0].jd_text == "Python"

    lv = scanner.parse_lever_jobs("Mistral", [
        {"text": "Backend Eng", "categories": {"location": "Paris"}, "hostedUrl": "https://jobs.lever.co/m/1",
         "description": "<p>Go</p>"}
    ])
    assert len(lv) == 1 and lv[0].location == "Paris"

    ab = scanner.parse_ashby_jobs("Linear", {
        "jobs": [{"title": "Product Eng", "location": "Remote", "jobUrl": "https://jobs.ashbyhq.com/linear/1",
                  "descriptionPlain": "TypeScript"}]
    })
    assert len(ab) == 1 and ab[0].role == "Product Eng"

    alert = "Staff Python Engineer\nAcme Corp · Berlin\nhttps://www.linkedin.com/jobs/view/987654321?trk=foo"
    li = scanner.parse_linkedin_alert(alert)
    assert len(li) == 1 and li[0].company == "Acme Corp" and li[0].location == "Berlin"


def test_role_change_radar_diff_and_dedup():
    base = "Role: Senior Engineer\nLocation: Fully Remote\nSalary: 90,000 EUR"
    updated = "Role: Senior Engineer\nLocation: Hybrid 3 days per week in Berlin\nSalary: 85,000 EUR"
    snap1 = radar.diff_job_descriptions(base, updated, "https://ex.com/job")
    assert snap1 is not None
    cats = {c.category for c in snap1.changes}
    assert "location_remote" in cats or "compensation" in cats
    # Dedup on identical hash
    snap2 = radar.diff_job_descriptions(base, updated, "https://ex.com/job", existing_history=[snap1])
    assert snap2 is None


def test_jsonld_extraction_and_heuristic_summary():
    raw_html = """
    <html><head>
      <title>Senior ML Engineer | Acme AI</title>
      <script type="application/ld+json">
      {
        "@context": "https://schema.org/",
        "@type": "JobPosting",
        "title": "Senior ML Engineer",
        "hiringOrganization": {"@type": "Organization", "name": "Acme AI"},
        "jobLocation": {"@type": "Place", "address": {"addressLocality": "Berlin", "addressCountry": "DE"}},
        "jobLocationType": "TELECOMMUTE",
        "datePosted": "2026-12-10",
        "baseSalary": {"@type": "MonetaryAmount", "currency": "EUR", "value": {"minValue": 90000, "maxValue": 115000}},
        "description": "<p>Build scalable LLM evaluation pipelines in Python and Kubernetes for our core platform team. You will collaborate across ML research and infrastructure.</p><ul><li>5+ years Python experience</li><li>Production Docker and AWS</li></ul>"
      }
      </script>
    </head><body></body></html>
    """
    res = scanner.classify_liveness("https://acme.ai/jobs/1", "https://acme.ai/jobs/1", 200, raw_html)
    assert res.meta["company"] == "Acme AI"
    assert res.meta["work_mode"] == "Remote"
    assert "90000–115000 EUR" in res.meta["salary_hint"]

    summary = scanner.summarize_job_heuristic(res.jd_text, res.title, res.meta)
    assert summary.role == "Senior ML Engineer"
    assert summary.company == "Acme AI"
    assert summary.work_mode == "Remote"
    assert "Python" in summary.keywords
    assert "Kubernetes" in summary.keywords
