"""Deterministic, zero-LLM ATS-friendliness verifier, payload lints, title-change check, and keyword coverage."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

from pypdf import PdfReader

from .i18n import plain
from .models import CvContent, Profile

_DATE_RANGE_RE = re.compile(r"\b(?:19|20)\d{2}\s*[–\-—]\s*(?:(?:19|20)\d{2}|present|heute|now)\b", re.I)
_PARENTHETICAL_RE = re.compile(r"\([^)]{2,}\)")
_ROLE_SPLIT_RE = re.compile(r"\s*(?:,|/|\band\b|\bund\b)\s*", re.I)

STANDARD_HEADINGS = {
    "en": {
        "experience": ("professional experience", "experience", "work experience"),
        "education": ("education",),
        "skills": ("technical skills", "skills"),
    },
    "de": {
        "experience": ("berufserfahrung", "erfahrung"),
        "education": ("ausbildung", "studium", "bildung"),
        "skills": ("fachkenntnisse", "kenntnisse", "fähigkeiten", "kompetenzen"),
    },
}


@dataclass
class AtsLint:
    code: str  # "employer-in-role" | "parenthetical-in-company" | "multiple-date-ranges"
    entry_label: str
    message: str


@dataclass
class TitleChange:
    entry_id: str
    employer: str
    profile_title: str
    tailored_title: str


@dataclass
class AtsIssue:
    severity: str  # "critical" | "warning" | "info"
    code: str
    message: str
    deduction: int = 0


@dataclass
class KeywordCoverage:
    coverage_pct: float
    present: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


@dataclass
class AtsReport:
    score: int
    grade: str
    char_count: int
    issues: list[AtsIssue] = field(default_factory=list)
    lints: list[AtsLint] = field(default_factory=list)
    title_changes: list[TitleChange] = field(default_factory=list)
    keyword_coverage: KeywordCoverage | None = None

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "grade": self.grade,
            "charCount": self.char_count,
            "issues": [{"severity": i.severity, "code": i.code, "message": i.message, "deduction": i.deduction}
                       for i in self.issues],
            "lints": [{"code": l.code, "entryLabel": l.entry_label, "message": l.message} for l in self.lints],
            "titleChanges": [{"id": t.entry_id, "employer": t.employer, "profileTitle": t.profile_title,
                              "tailoredTitle": t.tailored_title} for t in self.title_changes],
            "keywordCoverage": None if self.keyword_coverage is None else {
                "coveragePct": self.keyword_coverage.coverage_pct,
                "present": self.keyword_coverage.present,
                "missing": self.keyword_coverage.missing,
            },
        }


def lint_payload(profile: Profile, cv: CvContent) -> list[AtsLint]:
    """Three deterministic advisory lints from career-ops ats-payload. Never auto-rewrites."""
    lints: list[AtsLint] = []
    by_id = {e.id: e for e in profile.experience}
    for t in cv.experience:
        src = by_id.get(t.id)
        if src is None:
            continue
        role = (t.title or src.title or "").strip()
        employer = (src.employer or "").strip()
        bare_employer = _PARENTHETICAL_RE.sub("", employer).strip()
        if bare_employer and len(bare_employer) >= 3 and bare_employer.lower() in role.lower():
            lints.append(AtsLint(
                code="employer-in-role",
                entry_label=f"{role} — {employer}",
                message=f"Job title '{role}' contains employer name '{bare_employer}'. "
                        "ATS parsers may misread the employer field.",
            ))
        if _PARENTHETICAL_RE.search(employer):
            lints.append(AtsLint(
                code="parenthetical-in-company",
                entry_label=employer,
                message=f"Employer '{employer}' has a parenthetical qualifier; "
                        "some ATS search filters only match the bare company name.",
            ))
        joined = " ".join([src.description] + [b.text for b in src.bullets])
        if len(_DATE_RANGE_RE.findall(joined)) >= 1 and (src.start or src.end):
            lints.append(AtsLint(
                code="multiple-date-ranges",
                entry_label=f"{role} — {employer}",
                message="Entry text appears to contain an additional date range; "
                        "consider splitting separate stints at the same employer.",
            ))
    return lints


def check_title_changes(profile: Profile, cv: CvContent) -> list[TitleChange]:
    """Compare tailored job titles against the master profile (career-ops cv-title-check)."""
    by_id = {e.id: e for e in profile.experience}
    changes: list[TitleChange] = []
    for t in cv.experience:
        src = by_id.get(t.id)
        if src is None or not t.title:
            continue
        if t.title.strip().lower() != src.title.strip().lower():
            changes.append(TitleChange(
                entry_id=t.id,
                employer=src.employer,
                profile_title=src.title,
                tailored_title=t.title.strip(),
            ))
    return changes


def extract_pdf_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def compute_keyword_coverage(cv_text: str, keywords: list[str], role: str = "") -> KeywordCoverage:
    haystack = re.sub(r"\s+", " ", cv_text.lower())
    targets: list[str] = []
    seen: set[str] = set()
    for kw in keywords:
        k = kw.strip()
        if k and k.lower() not in seen:
            seen.add(k.lower())
            targets.append(k)
    if role.strip():
        for part in _ROLE_SPLIT_RE.split(role.strip()):
            p = part.strip()
            if len(p) >= 2 and p.lower() not in seen:
                seen.add(p.lower())
                targets.append(p)
    present, missing = [], []
    for t in targets:
        if t.lower() in haystack:
            present.append(t)
        else:
            missing.append(t)
    pct = round((len(present) / len(targets) * 100.0), 1) if targets else 100.0
    return KeywordCoverage(coverage_pct=pct, present=present, missing=missing)


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def verify_ats_pdf(
    pdf_bytes: bytes,
    profile: Profile,
    cv: CvContent,
    lang: str = "en",
    template: str = "cv",
    keywords: list[str] | None = None,
    role: str = "",
) -> AtsReport:
    """Run deterministic structural ATS checks on the compiled PDF + payload."""
    text = extract_pdf_text(pdf_bytes)
    low = text.lower()
    score = 100
    issues: list[AtsIssue] = []

    # 1. Selectable text layer (>= 300 chars) — 15 pts
    char_count = len(text.strip())
    if char_count < 300:
        score -= 15
        issues.append(AtsIssue("critical", "low-text", f"Only {char_count} selectable characters extracted.", 15))

    # 2. Standard localized section headings — 20 pts
    headings = STANDARD_HEADINGS.get(lang, STANDARD_HEADINGS["en"])
    missing_h = [key for key, variants in headings.items() if not any(v in low for v in variants)]
    if missing_h:
        ded = min(20, 7 * len(missing_h))
        score -= ded
        issues.append(AtsIssue("warning", "missing-headings",
                               f"Standard section heading(s) not detected: {', '.join(missing_h)}.", ded))

    # 3. Contact email reachable in extracted body text — 15 pts
    email = profile.personal.email.strip().lower()
    if email and email not in low:
        score -= 15
        issues.append(AtsIssue("critical", "missing-email", "Candidate email not found in extracted PDF text.", 15))

    # 4. Linear single-column reading order — 20 pts
    if template in ("cv", "two_column"):
        score -= 12
        issues.append(AtsIssue(
            "info", "two-column-layout",
            "Two-column layout may interleave sidebar and main text in older ATS parsers. "
            "Switch to Single-Column ATS for strict parsers.", 12,
        ))

    # 5. Skill delimiter separation (avoid merged tag tokens) — 10 pts
    if cv.skills and not any("," in text or "•" in text or ":" in text for _ in [0]):
        score -= 10
        issues.append(AtsIssue("warning", "skill-delimiters", "Skills lack explicit text delimiters.", 10))

    # 6. Clean font/UTF-8 glyph extraction — 15 pts
    if "\ufffd" in text:
        score -= 15
        issues.append(AtsIssue("critical", "garbled-glyphs", "Replacement characters () found in PDF text.", 15))

    # 7. No excessive keyword stuffing — 5 pts
    words = re.findall(r"\b[a-z]{4,}\b", low)
    if words:
        top_freq = max(words.count(w) for w in set(words))
        if top_freq > 18:
            score -= 5
            issues.append(AtsIssue("info", "repetition", f"A single term repeats {top_freq} times.", 5))

    score = max(0, min(100, score))
    lints = lint_payload(profile, cv)
    title_changes = check_title_changes(profile, cv)
    cov = None
    if keywords or role.strip():
        cov = compute_keyword_coverage(text + "\n" + plain(cv.summary), keywords or [], role)

    return AtsReport(
        score=score,
        grade=_grade(score),
        char_count=char_count,
        issues=issues,
        lints=lints,
        title_changes=title_changes,
        keyword_coverage=cov,
    )
