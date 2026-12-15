"""Export tailored CVs, cover letters, and evaluation reports to clean Markdown."""

from __future__ import annotations

from .i18n import plain
from .models import CvContent, EvaluationReport, LetterContent, Profile
from .render import build_cv_data


def cv_to_markdown(profile: Profile, cv: CvContent, lang: str = "en") -> str:
    data = build_cv_data(profile, cv, lang, photo=None)
    hidden = set(cv.hidden_sections or [])
    lines: list[str] = [f"# {data['name']}"]
    if data["headline"]:
        lines.append(f"**{data['headline']}**")
    contact_strs = ["".join(s.get("b") or s.get("t") or "" for s in c) for c in data["contact"]]
    if contact_strs:
        lines.append(" · ".join(contact_strs))
    lines.append("")

    if cv.summary.strip() and "summary" not in hidden:
        lines.append(f"## {data['labels']['profile']}")
        lines.append(plain(cv.summary))
        lines.append("")

    for sec in data["main"]:
        lines.append(f"## {sec['title']}")
        if sec["kind"] == "entries":
            for e in sec["entries"]:
                meta = " · ".join(x for x in (e["subtitle"], e["location"], e["dates"]) if x)
                lines.append(f"### {e['title']}" + (f" — {meta}" if meta else ""))
                for b in e["bullets"]:
                    txt = "".join(s.get("b") or s.get("t") or "" for s in b)
                    lines.append(f"- {txt}")
                lines.append("")
        elif sec["kind"] == "pubs":
            for p in sec["entries"]:
                meta = " · ".join(x for x in (p["venue"], p["date"], p["url"], p["role"]) if x)
                lines.append(f"- **{p['title']}**" + (f" ({meta})" if meta else ""))
            lines.append("")
        elif sec["kind"] == "awards":
            for a in sec["entries"]:
                txt = "".join(s.get("b") or s.get("t") or "" for s in a["text"])
                lines.append(f"- **{a['title']}** {txt}".strip())
            lines.append("")

    if cv.skills and "skills" not in hidden:
        lines.append(f"## {data['labels']['skills']}")
        for s in cv.skills:
            lines.append(f"- **{s.category}:** {', '.join(s.items)}")
        lines.append("")

    for sec in data["side_sections"]:
        lines.append(f"## {sec['title']}")
        for e in sec["entries"]:
            extra = "".join(s.get("b") or s.get("t") or "" for s in (e["extra"] or []))
            parts = [p for p in (e["title"], e["subtitle"], extra) if p]
            lines.append("- " + " — ".join(parts))
        lines.append("")

    if cv.languages and "languages" not in hidden:
        lines.append(f"## {data['labels']['languages']}")
        lines.append(", ".join(f"{l.name} ({l.level})" for l in cv.languages))
        lines.append("")

    if cv.interests and "interests" not in hidden:
        lines.append(f"## {data['labels']['interests']}")
        lines.append(", ".join(cv.interests))
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def letter_to_markdown(profile: Profile, letter: LetterContent, date_str: str = "") -> str:
    p = profile.personal
    lines: list[str] = [f"# {p.full_name}"]
    if p.headline:
        lines.append(f"**{p.headline}**")
    lines.append(" · ".join(x for x in (p.email, p.phone, p.city) if x))
    lines.append("")
    if letter.recipient_lines or letter.address_lines:
        lines.extend(letter.recipient_lines + letter.address_lines)
        lines.append("")
    if date_str:
        lines.append(date_str)
        lines.append("")
    if letter.title:
        lines.append(f"## {letter.title}")
        lines.append("")
    if letter.opening:
        lines.append(letter.opening)
        lines.append("")
    for sec in letter.sections:
        if sec.heading:
            lines.append(f"### {sec.heading}")
        for para in sec.paragraphs:
            lines.append(para)
            lines.append("")
    if letter.closing_paragraph:
        lines.append(letter.closing_paragraph)
        lines.append("")
    if letter.closing:
        lines.append(letter.closing)
    lines.append(p.full_name)
    if letter.enclosures:
        lines.append(f"\n*Enclosures: {letter.enclosures}*")
    return "\n".join(lines).strip() + "\n"


def evaluation_to_markdown(rep: EvaluationReport) -> str:
    lines: list[str] = [
        f"# Evaluation: {rep.company or 'Unknown'} — {rep.role or 'Role'}",
        "",
        f"**Date:** {rep.date}",
        f"**URL:** {rep.url}",
    ]
    if rep.official_url:
        lines.append(f"**Official employer posting:** {rep.official_url}")
    if rep.via_agency:
        lines.append(f"**Via:** {rep.via_agency}")
    lines += [
        f"**Archetype:** {rep.archetype or 'Not a target'}",
        f"**Score:** {rep.global_score:.1f}/5",
        f"**Decision:** {rep.decision}",
        f"**Legitimacy:** {rep.legitimacy_tier}",
        f"**Work Auth:** {rep.work_auth_status}",
        "",
        f"## Verdict (lead)\n\n{rep.verdict_lead}",
        "",
        "## A) Role Summary",
        f"- **Domain:** {rep.domain} | **Function:** {rep.function} | **Seniority:** {rep.seniority} | **Remote:** {rep.remote}",
        f"- **Culture screen:** {rep.culture_screen}",
        f"- **TL;DR:** {rep.tldr}",
    ]
    if rep.geo_mismatch_warning:
        lines.append(f"\n> ⚠️ **Geo-mismatch:** {rep.geo_mismatch_warning}")
    if rep.work_auth_status == "no_sponsorship" and rep.work_auth_quote:
        lines.append(f"\n> ⛔ **No sponsorship:** {rep.work_auth_quote}")

    if rep.requirements:
        lines += ["", "## B) Match with CV", "", "| Requirement | Importance | Match | JD signal | Evidence / gap |",
                  "|---|---|---|---|---|"]
        for r in rep.requirements:
            lines.append(
                f"| {r.requirement} | {r.importance} ({r.evidence_tier}) | {r.match} | {r.jd_signal or '—'} | {r.evidence_or_gap} |"
            )

    if rep.comp.company_type or rep.comp.advertised_range:
        lines += [
            "",
            "## D) Comp and Demand",
            f"- **Company type:** {rep.comp.company_type} ({rep.comp.company_type_confidence})",
            f"- **Advertised:** {rep.comp.advertised_range or 'not stated'} (Reliability: {rep.comp.reliability})",
        ]

    if rep.risk_summary:
        lines += ["", "## Risk Summary", "", "| Signal | Status | Detail |", "|---|---|---|"]
        for row in rep.risk_summary:
            lines.append(f"| {row.signal} | {row.status} | {row.detail} |")

    if rep.archived_jd:
        lines += ["", "## Job Description (archived verbatim)", "", rep.archived_jd]

    return "\n".join(lines).strip() + "\n"
