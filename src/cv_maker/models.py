"""Data models: the master profile (facts) and the AI-tailored content."""

from __future__ import annotations

import re
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Lang = Literal["en", "de"]

_YM = re.compile(r"^(\d{4})(-(0[1-9]|1[0-2]))?$")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def _check_ym(v: str) -> str:
    v = (v or "").strip()
    if v and not _YM.match(v):
        raise ValueError(f"date must be YYYY-MM or YYYY, got {v!r}")
    return v


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore", validate_assignment=True)


# ---------------------------------------------------------------- profile


class Bullet(_Base):
    text: str
    priority: int = Field(2, ge=1, le=3, description="1 = most important, 3 = least")


class Link(_Base):
    label: str
    url: str


class Personal(_Base):
    first_name: str = ""
    last_name: str = ""
    headline: str = ""
    email: str = ""
    phone: str = ""
    street: str = ""
    postal_code: str = ""
    city: str = ""
    country: str = ""
    date_of_birth: str = ""
    nationality: str = ""
    work_permit: str = ""
    driving_licence: str = ""
    photo: str = ""  # file name inside the user's data dir (or absolute path)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class _Dated(_Base):
    start: str = ""
    end: str = ""
    current: bool = False

    @field_validator("start", "end")
    @classmethod
    def _v_dates(cls, v: str) -> str:
        return _check_ym(v)


class Experience(_Dated):
    id: str = Field(default_factory=new_id)
    title: str = ""
    employer: str = ""
    city: str = ""
    country: str = ""
    employment_type: str = ""
    description: str = ""
    bullets: list[Bullet] = []
    technologies: list[str] = []
    priority: int = Field(2, ge=1, le=3)


class Education(_Dated):
    id: str = Field(default_factory=new_id)
    degree: str = ""
    institution: str = ""
    city: str = ""
    country: str = ""
    expected: bool = False
    grade: str = ""
    thesis: str = ""
    supervisor: str = ""
    bullets: list[Bullet] = []
    priority: int = Field(2, ge=1, le=3)


class Project(_Dated):
    id: str = Field(default_factory=new_id)
    name: str = ""
    organisation: str = ""
    description: str = ""
    bullets: list[Bullet] = []
    url: str = ""
    technologies: list[str] = []
    priority: int = Field(2, ge=1, le=3)


class Volunteering(_Dated):
    id: str = Field(default_factory=new_id)
    role: str = ""
    organisation: str = ""
    city: str = ""
    country: str = ""
    bullets: list[Bullet] = []
    priority: int = Field(3, ge=1, le=3)


class SkillCategory(_Base):
    name: str
    skills: list[str] = []


class Language(_Base):
    name: str
    level: str = ""  # Native, C2..A1, or free text


class Certification(_Base):
    id: str = Field(default_factory=new_id)
    name: str = ""
    issuer: str = ""
    date: str = ""
    url: str = ""
    priority: int = Field(2, ge=1, le=3)
    @field_validator("date")
    @classmethod
    def _v_date(cls, v: str) -> str:
        return _check_ym(v)


class Publication(_Base):
    id: str = Field(default_factory=new_id)
    title: str = ""
    venue: str = ""
    date: str = ""
    url: str = ""
    role: str = ""
    priority: int = Field(2, ge=1, le=3)
    @field_validator("date")
    @classmethod
    def _v_date(cls, v: str) -> str:
        return _check_ym(v)


class Conference(_Base):
    id: str = Field(default_factory=new_id)
    event: str = ""
    location: str = ""
    date: str = ""
    kind: str = ""  # Poster, Talk, ...
    title: str = ""
    priority: int = Field(2, ge=1, le=3)
    @field_validator("date")
    @classmethod
    def _v_date(cls, v: str) -> str:
        return _check_ym(v)


class Award(_Base):
    id: str = Field(default_factory=new_id)
    title: str = ""
    issuer: str = ""
    date: str = ""
    description: str = ""
    priority: int = Field(2, ge=1, le=3)
    @field_validator("date")
    @classmethod
    def _v_date(cls, v: str) -> str:
        return _check_ym(v)


class LetterDefaults(_Base):
    signature: str = ""  # file name inside the user's data dir (or absolute path)
    salary: str = ""
    start_date: str = ""
    relocation: str = ""
    samples: list[str] = []


class TargetArchetype(_Base):
    id: str = Field(default_factory=new_id)
    name: str = ""
    keywords: list[str] = []
    framing_notes: str = ""


class CareerTargets(_Base):
    archetypes: list[TargetArchetype] = []
    authorized_in: list[str] = []
    needs_sponsorship: bool = False
    remote_preference: str = ""  # "remote" | "hybrid" | "onsite" | ""
    culture_require: list[str] = []
    dealbreakers: list[str] = []
    company_blacklist: list[str] = []
    target_salary: str = ""


class ProofPoint(_Base):
    id: str = Field(default_factory=new_id)
    title: str = ""
    url: str = ""
    metrics_and_facts: str = ""


class VoiceProfile(_Base):
    tone_notes: str = ""
    banned_phrases: list[str] = []
    house_rules: list[str] = []


class Profile(_Base):
    personal: Personal = Personal()
    links: list[Link] = []
    summary: str = ""
    experience: list[Experience] = []
    education: list[Education] = []
    projects: list[Project] = []
    skills: list[SkillCategory] = []
    languages: list[Language] = []
    certifications: list[Certification] = []
    publications: list[Publication] = []
    conferences: list[Conference] = []
    awards: list[Award] = []
    volunteering: list[Volunteering] = []
    interests: list[str] = []
    letter: LetterDefaults = LetterDefaults()
    targets: CareerTargets = CareerTargets()
    proof_points: list[ProofPoint] = []
    voice_dna: VoiceProfile = VoiceProfile()

    def missing_required(self) -> list[str]:
        """Human-readable list of required fields that are empty."""
        p = self.personal
        out = []
        for attr, label in [
            ("first_name", "First name"),
            ("last_name", "Last name"),
            ("headline", "Professional title"),
            ("email", "Email"),
            ("city", "City"),
        ]:
            if not getattr(p, attr).strip():
                out.append(f"Personal → {label}")
        for i, e in enumerate(self.experience, 1):
            for attr, label in [("title", "job title"), ("employer", "employer"), ("start", "start date")]:
                if not getattr(e, attr).strip():
                    out.append(f"Experience #{i} → {label}")
        for i, e in enumerate(self.education, 1):
            for attr, label in [("degree", "degree"), ("institution", "institution"), ("start", "start date")]:
                if not getattr(e, attr).strip():
                    out.append(f"Education #{i} → {label}")
        for i, lang in enumerate(self.languages, 1):
            if not lang.level.strip():
                out.append(f"Languages #{i} → level")
        return out

    def all_ids(self) -> dict[str, str]:
        out = {}
        for sec in ("experience", "education", "projects", "volunteering", "certifications",
                    "publications", "conferences", "awards"):
            for item in getattr(self, sec):
                out[item.id] = sec
        return out


# ------------------------------------------------------- AI-tailored content


class TEntry(_Base):
    """A selected profile entry (by id) with tailored wording."""

    id: str
    title: str | None = None
    subtitle: str | None = None
    location: str | None = None
    bullets: list[str] = []


class TItem(_Base):
    """A selected small item (award, conference, ...) with optional translated text."""

    id: str
    title: str | None = None
    subtitle: str | None = None
    text: str | None = None


class TSkill(_Base):
    category: str
    items: list[str] = []


class TLanguage(_Base):
    name: str
    level: str


class CvContent(_Base):
    name_override: str = ""
    headline: str = ""
    summary_title: str = ""
    summary: str = ""
    contact_lines: list[str] | None = None
    experience: list[TEntry] = []
    projects_title: str = ""
    projects: list[TEntry] = []
    education: list[TEntry] = []
    publications_title: str = ""
    volunteering: list[TEntry] = []
    skills: list[TSkill] = []
    languages: list[TLanguage] = []
    certifications: list[TItem] = []
    conferences: list[TItem] = []
    publications: list[TItem] = []
    awards: list[TItem] = []
    interests: list[str] = []
    hidden_sections: list[str] = []


class LetterSection(_Base):
    heading: str = ""
    paragraphs: list[str] = []


class LetterContent(_Base):
    company: str = ""
    recipient_lines: list[str] = []
    address_lines: list[str] = []
    title: str = ""
    opening: str = ""
    sections: list[LetterSection] = []
    closing_paragraph: str = ""
    closing: str = ""
    enclosures: str = ""


class ParsedAd(_Base):
    company: str = ""
    role: str = ""
    language: str = ""
    work_mode: str = ""  # "Remote" | "Hybrid" | "Onsite" | ""
    summary: str = ""    # 2-3 sentence plain-language summary of the role
    contact_person: str = ""
    contact_gender: str = ""  # "m", "f" or "" if unknown
    recipient_lines: list[str] = []
    address_lines: list[str] = []
    location: str = ""
    salary_hint: str = ""
    requirements: list[str] = []
    keywords: list[str] = []
    about_company: str = ""


# ------------------------------------------------ career-ops evaluation & suite


ImportanceBand = Literal["critical", "high", "meaningful", "preferred", "low_signal"]
EvidenceTier = Literal["stated", "structural", "inferred"]
MatchStatus = Literal["strong", "partial", "missing", "na"]
DecisionCall = Literal["Apply", "Consider", "Research first", "Skip"]
LegitimacyTier = Literal["High Confidence", "Proceed with Caution", "Suspicious"]
WorkAuthStatus = Literal["sponsors", "not_needed", "unstated", "no_sponsorship"]
PositioningBand = Literal["challenge", "target", "safety_net", "out_of_scope", "unknown"]

StatusId = Literal[
    "evaluated",
    "speculative",
    "applied",
    "responded",
    "assessment",
    "interview",
    "offer",
    "rejected",
    "discarded",
    "skip",
    "hired",
]

CANONICAL_STATES: tuple[StatusId, ...] = (
    "evaluated",
    "speculative",
    "applied",
    "responded",
    "assessment",
    "interview",
    "offer",
    "rejected",
    "discarded",
    "skip",
    "hired",
)

TERMINAL_STATES: frozenset[str] = frozenset({"offer", "rejected", "discarded", "skip", "hired"})

STATUS_LABELS: dict[str, str] = {
    "evaluated": "Evaluated",
    "speculative": "Speculative",
    "applied": "Applied",
    "responded": "Responded",
    "assessment": "Assessment",
    "interview": "Interview",
    "offer": "Offer",
    "rejected": "Rejected",
    "discarded": "Discarded",
    "skip": "SKIP",
    "hired": "Hired",
}


class RequirementMatch(_Base):
    requirement: str
    importance: ImportanceBand = "meaningful"
    evidence_tier: EvidenceTier = "stated"
    match: MatchStatus = "partial"
    jd_signal: str = ""
    evidence_or_gap: str = ""
    mitigation: str = ""

    @model_validator(mode="after")
    def _cap_inferred_importance(self) -> "RequirementMatch":
        # Mandatory gate: inferred market-weight guesses can never be critical or high.
        if self.evidence_tier == "inferred" and self.importance in ("critical", "high"):
            self.importance = "meaningful"
        return self


class LegitimacySignal(_Base):
    name: str
    finding: str
    weight: Literal["positive", "neutral", "concerning"] = "neutral"


class RiskRow(_Base):
    signal: str
    status: Literal["clear", "warning", "info", "not_evaluated"] = "not_evaluated"
    detail: str = ""


class CompAssessment(_Base):
    company_type: str = "Unknown"
    company_type_confidence: str = "Low"
    advertised_range: str = ""
    guaranteed_base: str = ""
    variable_components: str = ""
    non_cash_benefits: str = ""
    reliability: Literal["High", "Medium", "Low", "Unknown"] = "Unknown"
    demand_trend: str = ""
    hr_questions: list[str] = []


class StarStory(_Base):
    id: str = Field(default_factory=new_id)
    theme: str = ""
    title: str = ""
    source_job: str = ""
    situation: str = ""
    task: str = ""
    action: str = ""
    result: str = ""
    reflection: str = ""
    best_for: list[str] = []
    provenance: Literal["profile_verified", "story_only"] = "story_only"
    unverified_numbers: list[str] = []


class EvaluationReport(_Base):
    id: str = Field(default_factory=new_id)
    report_num: int = 0
    date: str = ""
    company: str = ""
    role: str = ""
    url: str = ""
    official_url: str = ""
    via_agency: str = ""
    archetype: str = ""
    domain: str = ""
    function: str = ""
    seniority: str = ""
    remote: str = ""
    team_size: str = ""
    culture_screen: str = ""
    tldr: str = ""
    global_score: float = Field(0.0, ge=0.0, le=5.0)
    dimension_scores: dict[str, float] = {}
    evidence_confidence: Literal["High", "Medium", "Low"] = "Medium"
    confidence_gaps: list[str] = []
    positioning_band: PositioningBand = "unknown"
    positioning_reason: str = ""
    decision: DecisionCall = "Consider"
    verdict_lead: str = ""
    hard_stops: list[str] = []
    geo_mismatch_warning: str = ""
    work_auth_status: WorkAuthStatus = "unstated"
    work_auth_quote: str = ""
    legitimacy_tier: LegitimacyTier = "High Confidence"
    legitimacy_signals: list[LegitimacySignal] = []
    risk_summary: list[RiskRow] = []
    requirements: list[RequirementMatch] = []
    level_strategy: dict[str, str] = {}
    comp: CompAssessment = CompAssessment()
    customization_plan: list[dict[str, str]] = []
    stories: list[StarStory] = []
    recommended_case_study: str = ""
    red_flag_questions: list[dict[str, str]] = []
    application_answers: list[dict[str, str]] = []
    keywords: list[str] = []
    archived_jd: str = ""
    posted_label: str = ""
    evaluation_sections: list[str] = []


class OutreachDrafts(_Base):
    email_subject: str = ""
    email_body: str = ""
    email_checklist: list[str] = []
    linkedin_notes: list[dict[str, str]] = []  # [{"persona": "...", "note": "...", "chars": "..."}]
    proposal_markdown: str = ""
    gambit_pitch: str = ""


class SalaryObservation(_Base):
    date: str = ""
    kind: Literal["desired", "advertised", "offered"] = "desired"
    amount: float = 0.0
    currency: str = "EUR"
    note: str = ""


class JdDiffItem(_Base):
    category: Literal["compensation", "location_remote", "requirements", "responsibilities", "other"] = "other"
    before: str = ""
    after: str = ""


class JdSnapshotDiff(_Base):
    id: str = Field(default_factory=new_id)
    checked_at: str = ""
    source_url: str = ""
    content_hash: str = ""
    reviewed: bool = False
    changes: list[JdDiffItem] = []
    captured_text: str = ""


class ApplicationRecord(_Base):
    id: str = Field(default_factory=new_id)
    number: int = 0
    date: str = ""
    company: str = ""
    via_agency: str = ""
    role: str = ""
    archetype: str = ""
    company_type: str = "Unknown"
    ats_channel: str = ""
    url: str = ""
    official_url: str = ""
    score: float = 0.0
    decision: str = "Consider"
    status: StatusId = "evaluated"
    pdf_generated: bool = False
    report_id: str = ""
    report_path: str = ""
    posted_date: str = ""
    notes: str = ""
    applied_date: str = ""
    last_followup_date: str = ""
    followup_count: int = 0
    followup_disabled: bool = False
    archived_jd: str = ""
    radar_history: list[JdSnapshotDiff] = []
    salary_observations: list[SalaryObservation] = []
    outreach: OutreachDrafts = OutreachDrafts()
    form_answers: list[dict[str, str]] = []
    interview_prep_md: str = ""
    study_plan_md: str = ""
    debriefs: list[dict[str, str]] = []
    employer_redflags: list[dict[str, str]] = []
    redflags_verified: bool = False


class PortalSource(_Base):
    id: str = Field(default_factory=new_id)
    company: str
    ats: Literal["greenhouse", "lever", "ashby", "workable", "personio", "recruitee", "rss"] = "greenhouse"
    board_token: str = ""
    url: str = ""
    enabled: bool = True
    last_scanned: str = ""


class InboxItem(_Base):
    id: str = Field(default_factory=new_id)
    company: str = ""
    role: str = ""
    location: str = ""
    url: str = ""
    source: str = "manual"
    posted_at: str = ""
    jd_text: str = ""
    liveness: Literal["unknown", "active", "closed", "inconclusive"] = "unknown"
    triage_score: float | None = None
    triage_reason: str = ""
    added_at: str = ""
    evaluated: bool = False
