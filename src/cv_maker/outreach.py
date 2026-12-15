"""Draft-only Outreach & Apply Kit generators, LinkedIn Connections matcher, Sparkle Rewrite & HM Audit."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .llm.client import LLMClient
from .llm.pipeline import profile_for_prompt
from .models import CvContent, OutreachDrafts, Profile


def match_linkedin_connections_csv(csv_path: Path, company: str) -> list[dict[str, str]]:
    """Cross-reference a local LinkedIn Connections.csv export against a target company (zero network)."""
    c_low = (company or "").strip().lower()
    if not c_low or not csv_path.is_file():
        return []
    matches: list[dict[str, str]] = []
    with open(csv_path, encoding="utf-8-sig", errors="replace") as fh:
        # LinkedIn exports sometimes include 2-3 header note lines before the CSV header
        lines = fh.readlines()
    start = 0
    for idx, ln in enumerate(lines[:10]):
        if "First Name" in ln and "Company" in ln:
            start = idx
            break
    reader = csv.DictReader(lines[start:])
    for row in reader:
        comp = (row.get("Company") or "").strip()
        if comp and (c_low in comp.lower() or comp.lower() in c_low):
            name = f"{row.get('First Name', '').strip()} {row.get('Last Name', '').strip()}".strip()
            matches.append({
                "name": name,
                "position": (row.get("Position") or "").strip(),
                "company": comp,
                "url": (row.get("URL") or "").strip(),
            })
    return matches[:25]


def draft_outreach_kit(
    client: LLMClient,
    profile: Profile,
    company: str,
    role: str,
    ad_text: str,
    lang: str = "en",
) -> OutreachDrafts:
    pjson = profile_for_prompt(profile)
    voice = profile.voice_dna.model_dump(mode="json")
    system = (
        "You draft job-application outreach messages strictly from verified profile facts. "
        "Draft-only: never fabricate experience or metrics. Reply with JSON only."
    )
    user = f"""Draft a complete Outreach Kit in {'German' if lang == 'de' else 'English'} for {role} at {company}.

PROFILE: {json.dumps(pjson, ensure_ascii=False)}
VOICE DNA: {json.dumps(voice, ensure_ascii=False)}
JD EXCERPT: {ad_text[:6000]}

Return JSON:
{{
  "email_subject": "concise formal application subject line",
  "email_body": "3-paragraph formal recruiter/referral email citing real profile fit points",
  "email_checklist": ["CV PDF", "Cover Letter PDF"],
  "linkedin_notes": [
    {{"persona": "Hiring Manager", "note": "max 280 chars personalized connection note"}},
    {{"persona": "Recruiter", "note": "max 280 chars personalized connection note"}},
    {{"persona": "Team Peer", "note": "max 280 chars peer outreach note"}}
  ],
  "proposal_markdown": "short freelance/consulting proposal if applicable",
  "gambit_pitch": "speculative create-a-role pitch grounded in company needs"
}}"""
    raw = client.chat_json(system, user)
    notes = []
    for n in raw.get("linkedin_notes") or []:
        if isinstance(n, dict):
            txt = str(n.get("note") or "")[:300]
            notes.append({"persona": str(n.get("persona") or "Contact"), "note": txt, "chars": str(len(txt))})
    return OutreachDrafts(
        email_subject=str(raw.get("email_subject") or ""),
        email_body=str(raw.get("email_body") or ""),
        email_checklist=[str(x) for x in (raw.get("email_checklist") or [])],
        linkedin_notes=notes,
        proposal_markdown=str(raw.get("proposal_markdown") or ""),
        gambit_pitch=str(raw.get("gambit_pitch") or ""),
    )


def draft_form_answers(
    client: LLMClient,
    profile: Profile,
    company: str,
    role: str,
    ad_text: str,
    questions: list[str],
    lang: str = "en",
) -> list[dict[str, str]]:
    pjson = profile_for_prompt(profile)
    system = "Answer ATS application form questions concisely using ONLY verified profile facts. Reply with JSON only."
    user = f"""Role: {role} at {company} | Language: {'German' if lang == 'de' else 'English'}
PROFILE: {json.dumps(pjson, ensure_ascii=False)}
JD EXCERPT: {ad_text[:4000]}
QUESTIONS: {json.dumps(questions, ensure_ascii=False)}
Return JSON: {{"answers": [{{"question": "...", "answer": "..."}}]}}"""
    raw = client.chat_json(system, user)
    return [
        {"question": str(a.get("question") or ""), "answer": str(a.get("answer") or "")}
        for a in (raw.get("answers") or [])
        if isinstance(a, dict)
    ]


def rewrite_section(
    client: LLMClient,
    profile: Profile,
    section_label: str,
    current_text: str,
    instruction: str,
    lang: str = "en",
) -> str:
    """Per-section Sparkle Rewrite respecting profile facts."""
    pjson = profile_for_prompt(profile)
    system = (
        "You rewrite a single CV or cover-letter section according to the user's instruction. "
        "Never invent facts or numbers not present in the profile or original text. Reply with JSON only."
    )
    user = f"""Language: {'German' if lang == 'de' else 'English'}
Section: {section_label}
Instruction: {instruction or 'Make it sharper, concrete, and achievement-oriented.'}
Current text:\n{current_text}
Profile context:\n{json.dumps(pjson, ensure_ascii=False)[:6000]}
Return JSON: {{"rewritten": "..."}}"""
    raw = client.chat_json(system, user)
    return str(raw.get("rewritten") or current_text).strip()


def rewrite_field(
    client: LLMClient,
    profile: Profile,
    ad_text: str,
    field_label: str,
    current_text: str,
    instruction: str,
    lang: str = "en",
    multiline: bool = True,
) -> str:
    """Rewrite or draft ONLY the target field according to user instruction without inventing facts."""
    pjson = profile_for_prompt(profile)
    shape_rule = (
        "Keep it as a single concise line with no line breaks."
        if not multiline
        else "Return only the updated text for this single field (no headings or surrounding commentary)."
    )
    system = (
        "You edit or draft ONLY a single specific field of a CV, cover letter, profile, or outreach draft "
        "according to the user's instruction. Never invent facts, employers, degrees, or numbers not present "
        f"in the profile or current text. {shape_rule} Reply with JSON only."
    )
    jd_block = f"\nActive job advert excerpt:\n{ad_text[:3000]}" if (ad_text or "").strip() else ""
    user = f"""Language: {'German' if lang == 'de' else 'English'}
Target field: {field_label or 'Text field'}
User instruction: {instruction.strip() or 'Improve clarity, impact, and relevance.'}
Current field text:
{current_text}

Verified profile context:
{json.dumps(pjson, ensure_ascii=False)[:5500]}{jd_block}

Return JSON: {{"rewritten": "..."}}"""
    raw = client.chat_json(system, user)
    out = str(raw.get("rewritten") if raw.get("rewritten") is not None else current_text).strip()
    if not multiline:
        out = " ".join(out.splitlines()).strip()
    return out


def hiring_manager_audit(
    client: LLMClient,
    cv: CvContent,
    ad_text: str,
    lang: str = "en",
) -> dict:
    """6-second Hiring Manager readability critique (career-ops hm-audit)."""
    system = "Simulate a 6-second Hiring Manager scan of this CV against the JD. Reply with JSON only."
    user = f"""Language: {'German' if lang == 'de' else 'English'}
CV:\n{cv.model_dump_json()}
JD:\n{ad_text[:5000]}
Return JSON: {{
  "first_impression": "...",
  "strengths": ["...", "..."],
  "friction_points": ["...", "..."],
  "top_fix": "..."
}}"""
    return client.chat_json(system, user)
