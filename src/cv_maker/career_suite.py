"""Career Suite: Story Bank Provenance, Interview Suite, Follow-ups, Reply Watch, Offer Prep, Analytics & Profile Enrichment."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime

from .llm.client import LLMClient
from .llm.pipeline import corpus_numbers, profile_for_prompt
from .models import (
    ApplicationRecord,
    CANONICAL_STATES,
    EvaluationReport,
    Profile,
    StarStory,
)

# --------------------------------------------------- Story Bank & Provenance


def verify_story_provenance(story: StarStory, profile: Profile) -> StarStory:
    """Tag numeric claims as 'profile_verified' vs 'story_only' so unverified numbers never enter CV claims."""
    pjson = profile_for_prompt(profile)
    proof = [pp.model_dump(mode="json") for pp in profile.proof_points]
    allowed = corpus_numbers(json.dumps(pjson, ensure_ascii=False), json.dumps(proof, ensure_ascii=False))
    blob = " ".join([story.situation, story.task, story.action, story.result, story.reflection])
    nums = corpus_numbers(blob)
    unverified = sorted(n for n in nums if n not in allowed)
    story.unverified_numbers = unverified
    story.provenance = "story_only" if unverified else "profile_verified"
    return story


# ----------------------------------------------------------- Interview Suite


def generate_interview_prep(client: LLMClient, profile: Profile, rec: ApplicationRecord, lang: str = "en") -> str:
    pjson = profile_for_prompt(profile)
    system = "Generate a crisp, actionable Markdown interview preparation brief. Reply with JSON: {\"markdown\": \"...\"}."
    user = f"""Role: {rec.role} at {rec.company} | Language: {'German' if lang == 'de' else 'English'}
PROFILE: {json.dumps(pjson, ensure_ascii=False)[:5000]}
JD ARCHIVE: {rec.archived_jd[:5000]}
Include: 1) Company & role focus, 2) Likely technical/system rounds, 3) 5 targeted questions to ask them."""
    return str(client.chat_json(system, user).get("markdown") or "")


def generate_study_plan(client: LLMClient, rec: ApplicationRecord, days: int = 5, lang: str = "en") -> str:
    system = "Create a time-blocked interview preparation plan in Markdown. Reply with JSON: {\"markdown\": \"...\"}."
    user = f"""Role: {rec.role} at {rec.company} | Days available: {days} | Language: {'German' if lang == 'de' else 'English'}
JD EXCERPT: {rec.archived_jd[:4000]}
Return a day-by-day checklist with concrete 45-minute study blocks."""
    return str(client.chat_json(system, user).get("markdown") or "")


def practice_interview_turn(
    client: LLMClient,
    profile: Profile,
    rec: ApplicationRecord,
    history: list[dict[str, str]],
    candidate_answer: str = "",
    lang: str = "en",
) -> dict[str, str]:
    """One-question-at-a-time mock interview with feedback + next question."""
    pjson = profile_for_prompt(profile)
    system = "You are a calibrated interviewer running a 1-on-1 practice interview. Ask ONE focused question at a time. Reply with JSON only."
    user = f"""Role: {rec.role} at {rec.company} | Language: {'German' if lang == 'de' else 'English'}
PROFILE SUMMARY: {pjson.get('summary', '')}
CONVERSATION SO FAR: {json.dumps(history[-8:], ensure_ascii=False)}
CANDIDATE'S LATEST ANSWER: {candidate_answer}
Return JSON: {{"feedback": "concise critique of latest answer (empty on turn 1)", "next_question": "..."}}"""
    raw = client.chat_json(system, user)
    return {"feedback": str(raw.get("feedback") or ""), "next_question": str(raw.get("next_question") or "")}


def debrief_interview(
    client: LLMClient,
    rec: ApplicationRecord,
    round_name: str,
    notes: str,
    lang: str = "en",
) -> dict:
    system = "Analyze a post-interview debrief: identify gaps, strong signals, and predict next round topics. Reply with JSON only."
    user = f"""Role: {rec.role} at {rec.company} | Round: {round_name} | Language: {'German' if lang == 'de' else 'English'}
CANDIDATE NOTES:\n{notes}
Return JSON: {{
  "strengths": ["..."],
  "gaps_to_close": ["..."],
  "next_round_prediction": "...",
  "thank_you_note": "brief follow-up thank-you draft"
}}"""
    return client.chat_json(system, user)


def analyze_employer_redflags(client: LLMClient, rec: ApplicationRecord, observations: str) -> dict:
    system = "Assess employer warning signs observed during interviews objectively. Reply with JSON only."
    user = f"""Company: {rec.company} | Role: {rec.role}
OBSERVATIONS:\n{observations}
Return JSON: {{
  "warning_level": "Low | Moderate | High",
  "signals": [{{"signal": "...", "severity": "low | medium | high", "question_to_probe": "..."}}],
  "summary": "..."
}}"""
    return client.chat_json(system, user)


# ---------------------------------------------- Tracker Automation & Offers


def compute_due_followups(
    records: list[ApplicationRecord],
    cadence_days: list[int] | None = None,
    today: date | None = None,
) -> list[dict]:
    """Deterministic follow-up cadence checker."""
    cadence = sorted(cadence_days or [7, 14])
    now = today or date.today()
    due: list[dict] = []
    for r in records:
        if r.followup_disabled or r.status not in ("applied", "responded", "assessment", "interview"):
            continue
        ref_str = r.last_followup_date or r.applied_date or r.date
        if not ref_str:
            continue
        try:
            ref = datetime.strptime(ref_str[:10], "%Y-%m-%d").date()
        except ValueError:
            continue
        days_since = (now - ref).days
        target_day = cadence[min(r.followup_count, len(cadence) - 1)]
        if days_since >= target_day:
            due.append({
                "id": r.id,
                "company": r.company,
                "role": r.role,
                "status": r.status,
                "daysSince": days_since,
                "followupNumber": r.followup_count + 1,
            })
    return due


def draft_followup(client: LLMClient, profile: Profile, rec: ApplicationRecord, lang: str = "en") -> str:
    system = "Draft a polite, concise job application follow-up message (max 120 words). Reply with JSON: {\"message\": \"...\"}."
    user = f"""Candidate: {profile.personal.full_name}
Role: {rec.role} at {rec.company} | Status: {rec.status} | Applied: {rec.applied_date or rec.date}
Language: {'German' if lang == 'de' else 'English'}"""
    return str(client.chat_json(system, user).get("message") or "")


def classify_employer_reply(client: LLMClient, email_text: str) -> dict:
    """Classify an employer email reply into canonical tracker state updates (reply-watch)."""
    system = "Classify this employer email reply into a canonical application status. Reply with JSON only."
    user = f"""Valid statuses: {list(CANONICAL_STATES)}
EMAIL TEXT:\n{email_text[:4000]}
Return JSON: {{
  "suggested_status": "responded | assessment | interview | offer | rejected",
  "summary": "1-sentence summary of the email",
  "next_action": "recommended next step for the candidate"
}}"""
    raw = client.chat_json(system, user)
    st = str(raw.get("suggested_status") or "responded").lower()
    if st not in CANONICAL_STATES:
        st = "responded"
    raw["suggested_status"] = st
    return raw


def analyze_salary_gap(rec: ApplicationRecord, target_salary_str: str = "") -> dict:
    """Deterministic desired / advertised / offered salary-gap comparison."""
    obs = {o.kind: o for o in rec.salary_observations}
    desired = obs.get("desired")
    advertised = obs.get("advertised")
    offered = obs.get("offered")
    desired_amt = desired.amount if desired else _first_number(target_salary_str)
    adv_amt = advertised.amount if advertised else None
    off_amt = offered.amount if offered else None
    gap_vs_desired = round(off_amt - desired_amt, 2) if (off_amt is not None and desired_amt) else None
    return {
        "desired": desired_amt,
        "advertised": adv_amt,
        "offered": off_amt,
        "currency": (offered or advertised or desired).currency if (offered or advertised or desired) else "EUR",
        "gapVsDesired": gap_vs_desired,
    }


def _first_number(s: str) -> float | None:
    m = re.search(r"(\d[\d,.\s]{2,})", s or "")
    if not m:
        return None
    raw = re.sub(r"[^\d.]", "", m.group(1).replace(",", ""))
    try:
        return float(raw)
    except ValueError:
        return None


def analyze_offer_contract(client: LLMClient, contract_text: str, rec: ApplicationRecord, lang: str = "en") -> dict:
    system = (
        "You are an offer & employment-contract reading companion (NOT legal advice). "
        "Walk through clauses, highlight ambiguity, suggest questions for an employment lawyer, and draft negotiation scripts. "
        "Reply with JSON only."
    )
    user = f"""Role: {rec.role} at {rec.company} | Language: {'German' if lang == 'de' else 'English'}
CONTRACT / OFFER TEXT:\n{contract_text[:10000]}
Return JSON: {{
  "disclaimer": "Educational review only — not legal advice.",
  "clauses": [{{"topic": "...", "summary": "...", "flag": "standard | clarify | caution"}}],
  "lawyer_questions": ["...", "..."],
  "negotiation_script": "professional negotiation talking points for base/equity/start date"
}}"""
    return client.chat_json(system, user)


# ---------------------------------------------------- Analytics & Upskilling


def compute_funnel_and_sankey(records: list[ApplicationRecord]) -> dict:
    """Compute lifetime funnel KPIs and Sankey stage transitions."""
    total = len(records)
    counts = Counter(r.status for r in records)
    applied_plus = sum(
        counts[s] for s in ("applied", "responded", "assessment", "interview", "offer", "rejected", "hired")
    )
    responded_plus = sum(counts[s] for s in ("responded", "assessment", "interview", "offer", "hired"))
    interviews = sum(counts[s] for s in ("interview", "offer", "hired"))
    offers = sum(counts[s] for s in ("offer", "hired"))

    avg_score = round(sum(r.score for r in records) / total, 2) if total else 0.0
    stages = [
        {"id": "evaluated", "label": "Evaluated", "count": total},
        {"id": "applied", "label": "Applied", "count": applied_plus},
        {"id": "responded", "label": "Responded", "count": responded_plus},
        {"id": "interview", "label": "Interview", "count": interviews},
        {"id": "offer", "label": "Offer / Hired", "count": offers},
    ]
    return {
        "total": total,
        "applied": applied_plus,
        "responded": responded_plus,
        "interviews": interviews,
        "offers": offers,
        "hired": counts["hired"],
        "rejected": counts["rejected"],
        "skipped": counts["skip"] + counts["discarded"],
        "avgScore": avg_score,
        "responseRate": round((responded_plus / applied_plus * 100), 1) if applied_plus else 0.0,
        "interviewRate": round((interviews / applied_plus * 100), 1) if applied_plus else 0.0,
        "stages": stages,
        "byStatus": {st: counts[st] for st in CANONICAL_STATES},
    }


def analyze_rejection_patterns(records: list[ApplicationRecord]) -> dict:
    """Group advance vs rejection rates by archetype, company type, and ATS channel."""
    def _group(key_fn):
        buckets: dict[str, dict[str, int]] = {}
        for r in records:
            if r.status in ("evaluated", "skip", "discarded"):
                continue
            k = key_fn(r) or "Unknown"
            b = buckets.setdefault(k, {"total": 0, "advanced": 0, "rejected": 0})
            b["total"] += 1
            if r.status in ("responded", "assessment", "interview", "offer", "hired"):
                b["advanced"] += 1
            elif r.status == "rejected":
                b["rejected"] += 1
        return [
            {"name": k, **v, "advanceRate": round(v["advanced"] / v["total"] * 100, 1) if v["total"] else 0.0}
            for k, v in sorted(buckets.items(), key=lambda kv: -kv[1]["total"])
        ]

    return {
        "byArchetype": _group(lambda r: r.archetype),
        "byCompanyType": _group(lambda r: r.company_type),
        "byChannel": _group(lambda r: r.ats_channel),
    }


def calibrate_scores(records: list[ApplicationRecord]) -> list[dict]:
    """Check whether 1-5 fit scores predict real interview callbacks (advisory only)."""
    bands = [("4.0–5.0", 4.0, 5.1), ("3.0–3.9", 3.0, 4.0), ("< 3.0", 0.0, 3.0)]
    out = []
    for label, lo, hi in bands:
        sub = [r for r in records if lo <= r.score < hi and r.status not in ("evaluated", "skip")]
        adv = sum(1 for r in sub if r.status in ("responded", "assessment", "interview", "offer", "hired"))
        out.append({
            "band": label,
            "count": len(sub),
            "advanced": adv,
            "advanceRate": round(adv / len(sub) * 100, 1) if sub else 0.0,
        })
    return out


def aggregate_skill_gaps(reports: list[EvaluationReport]) -> list[dict]:
    """Aggregate recurring missing/partial critical/high requirements across evaluations."""
    counts: Counter[str] = Counter()
    examples: dict[str, str] = {}
    for rep in reports:
        for req in rep.requirements:
            if req.match in ("missing", "partial") and req.importance in ("critical", "high", "meaningful"):
                k = req.requirement.strip()
                if k:
                    counts[k] += 1
                    examples.setdefault(k, req.mitigation or req.evidence_or_gap)
    return [{"skill": k, "count": c, "mitigation": examples[k]} for k, c in counts.most_common(15)]


def suggest_upskill_ideas(client: LLMClient, profile: Profile, top_gaps: list[dict], lang: str = "en") -> dict:
    system = "Suggest practical portfolio projects and certifications to close recurring JD skill gaps. Reply with JSON only."
    user = f"""Candidate headline: {profile.personal.headline}
Top recurring gaps: {json.dumps(top_gaps[:8], ensure_ascii=False)}
Language: {'German' if lang == 'de' else 'English'}
Return JSON: {{
  "projects": [{{"title": "...", "closes_gaps": ["..."], "scope": "1-2 week weekend build description"}}],
  "certifications": [{{"name": "...", "provider": "...", "cost_tier": "Free | Paid", "why": "..."}}]
}}"""
    return client.chat_json(system, user)


def generate_weekly_digest(records: list[ApplicationRecord]) -> str:
    funnel = compute_funnel_and_sankey(records)
    due = compute_due_followups(records)
    return (
        f"Tracked: {funnel['total']} · Applied: {funnel['applied']} · "
        f"Response rate: {funnel['responseRate']}% · Interviews: {funnel['interviews']} · "
        f"Follow-ups due: {len(due)}"
    )


# ---------------------------------------------- Profile Intelligence & Retro


def guided_profile_interview_turn(
    client: LLMClient,
    profile: Profile,
    history: list[dict[str, str]],
    user_reply: str = "",
) -> dict:
    """Interactive Q&A that surfaces omitted achievements and proposes structured profile additions."""
    pjson = profile_for_prompt(profile)
    system = (
        "You are conducting a brief profile-discovery interview to uncover real achievements, metrics, "
        "and skills the candidate forgot to list. Never invent facts. Reply with JSON only."
    )
    user = f"""CURRENT PROFILE: {json.dumps(pjson, ensure_ascii=False)[:5000]}
HISTORY: {json.dumps(history[-8:], ensure_ascii=False)}
LATEST REPLY: {user_reply}
Return JSON: {{
  "next_question": "...",
  "proposed_bullets": [{{"experience_id": "...", "bullet": "..."}}],
  "proposed_skills": ["..."]
}}"""
    return client.chat_json(system, user)


def extract_voice_dna(client: LLMClient, samples: list[str]) -> dict:
    """Analyze candidate writing samples into Voice DNA tone notes + banned AI clichés."""
    joined = "\n\n---\n\n".join(s.strip() for s in samples if s.strip())[:8000]
    system = "Extract the author's Voice DNA (sentence cadence, tone, vocabulary) without inventing facts. Reply with JSON only."
    user = f"""SAMPLES:\n{joined}
Return JSON: {{
  "tone_notes": "concise 3-4 sentence style guide",
  "banned_phrases": ["AI clichés to avoid"]
}}"""
    return client.chat_json(system, user)


def propose_house_rule_from_correction(client: LLMClient, correction_note: str) -> str:
    """Convert a user correction into a concise reusable house rule (career-ops retro)."""
    system = "Turn a user's tailoring correction into one short, imperative house rule (max 20 words). Reply with JSON: {\"rule\": \"...\"}."
    user = f"User correction: {correction_note}"
    return str(client.chat_json(system, user).get("rule") or correction_note).strip()
