"""Prompt texts for each LLM step."""

from __future__ import annotations

import json

LANG_NAME = {"en": "English", "de": "German"}

# Length budgets that keep both documents on one page (measured on the reference design).
CV_BUDGET = {
    "summary_chars": 450,
    "bullet_chars": 165,
    "max_bullets_top": 3,
    "max_bullets_other": 2,
    "skill_categories": 4,
    "skills_per_category": 7,
}
LETTER_BUDGET = {"body_chars": 2100, "closing_chars": 300, "title_chars": 90}

NO_INVENT = """ABSOLUTE RULE — NEVER INVENT FACTS:
- Use only facts that appear in the candidate's PROFILE. Do not add employers, job titles, dates, degrees,
  grades, tools, skills, certificates, numbers, metrics or achievements that are not in the profile.
- You MAY select, reorder, shorten, merge, rephrase and translate profile facts, and emphasise the ones that
  match the job advert. Use the advert's vocabulary only where a profile fact genuinely supports it.
- Every number you write must already appear in the profile (or, for the cover letter, in the advert or the
  candidate's extra notes)."""


def parse_ad(ad_text: str) -> tuple[str, str]:
    system = ("You extract structured information from job adverts. Reply with a single JSON object and "
              "nothing else. Use empty strings or empty lists for anything the advert does not state.")
    user = f"""Extract this information from the job advert below.

JSON format:
{{
  "company": "company name",
  "role": "exact job title as written, including (m/w/d) etc. if present",
  "language": "en or de — the language the advert is written in",
  "work_mode": "Remote, Hybrid, Onsite, or empty",
  "summary": "2-3 concise sentences summarizing what this role does and who they are looking for",
  "contact_person": "full name of the contact person, without title, or empty",
  "contact_gender": "m, f or empty if unknown (derive from Herr/Frau/Mr/Ms only)",
  "recipient_lines": ["company name", "department (if stated)", "contact line e.g. 'z. Hd. Herrn Max Muster' or 'Attn: Jane Doe' (if stated)"],
  "address_lines": ["street and number", "postal code and city"],
  "location": "work location",
  "salary_hint": "salary information or request to state salary expectations, if any",
  "requirements": ["the 6-10 most important requirements / qualifications"],
  "keywords": ["important skills, tools and terms from the advert"],
  "about_company": "one or two sentences about the company, its business and values, from the advert"
}}

JOB ADVERT:
\"\"\"
{ad_text.strip()}
\"\"\""""
    return system, user


def tailor_cv(profile_json: dict, ad: dict, lang: str, feedback: str = "",
              house_rules: list[str] | None = None, market_preset: str = "dach") -> tuple[str, str]:
    b = CV_BUDGET
    rules_txt = ""
    if house_rules:
        rules_txt = "\nUSER HOUSE RULES (procedural preferences only — never invent facts):\n" + "\n".join(
            f"- {r}" for r in house_rules if r.strip()
        )
    market_note = (
        "DACH / European CV conventions (concise, formal, chronological)."
        if market_preset == "dach"
        else "International / US-UK ATS conventions (impact-first, no personal demographics)."
    )
    system = f"""You are an expert CV writer who tailors a candidate's one-page CV to a specific job advert.
Reply with a single JSON object and nothing else.

{NO_INVENT}

STYLE:
- Write everything in {LANG_NAME[lang]}. {market_note} Keep proper names, tool names and publication titles unchanged.
- Achievement-oriented bullets: strong past-tense verb first, concrete, results/numbers from the profile.
- Never claim the candidate authored/built a tool or framework unless explicitly attributed in the profile.
- No first person ("I"), no clichés, no buzzword stuffing.
- You may mark at most one or two key phrases per section as bold with **double asterisks**.
- Keep links written as [label](url) exactly as they appear in the profile.{rules_txt}"""

    feedback_block = f"FIX THESE PROBLEMS FROM YOUR PREVIOUS ANSWER:\n{feedback}" if feedback else ""
    user = f"""Tailor the CV for this job.

STRICT LENGTH BUDGET (the CV must fit on ONE page):
- "headline": max 60 characters, a professional title aimed at the role (not the company name).
- "summary": max {b['summary_chars']} characters, 3-4 sentences.
- Each bullet: max {b['bullet_chars']} characters.
- Most relevant job: max {b['max_bullets_top']} bullets; every other entry: max {b['max_bullets_other']} bullets.
- Max {b['skill_categories']} skill categories, max {b['skills_per_category']} skills each, most relevant first.
  Skill names must come from the profile's skills or technologies (translate only generic method names).
  Write the skill CATEGORY names in {LANG_NAME[lang]}.
- Include only entries that help for this job; always keep the most recent job and the highest degree.
- Max 2 projects, max 2 conferences, max 2 publications, max 2 awards.

JSON format (entries are referenced by their profile "id"; order = order on the CV):
{{
  "headline": "...",
  "summary": "...",
  "experience": [{{"id": "<experience id>", "title": "job title (translated if needed)", "bullets": ["...", "..."]}}],
  "projects_title": "section title, e.g. 'Selected Projects' or a role-specific variant",
  "projects": [{{"id": "<project id>", "bullets": ["..."]}}],
  "education": [{{"id": "<education id>", "title": "degree (translated if needed)", "bullets": ["..."]}}],
  "volunteering": [{{"id": "<volunteering id>", "bullets": ["..."]}}],
  "skills": [{{"category": "category name", "items": ["skill", "skill"]}}],
  "languages": [{{"name": "language name in {LANG_NAME[lang]}", "level": "level as in profile"}}],
  "certifications": [{{"id": "<id>"}}],
  "conferences": [{{"id": "<id>", "text": "optional translated one-line description"}}],
  "publications": [{{"id": "<id>"}}],
  "awards": [{{"id": "<id>", "title": "translated title", "text": "translated one-sentence description"}}],
  "interests": ["...", "..."]
}}
Use empty lists for sections you leave out.
{feedback_block}

JOB ADVERT (parsed):
{json.dumps(ad, ensure_ascii=False, indent=1)}

PROFILE:
{json.dumps(profile_json, ensure_ascii=False, indent=1)}"""
    return system, user


def write_letter(profile_json: dict, ad: dict, ad_text: str, lang: str, extras: dict,
                 samples: list[str], cv_headline: str, feedback: str = "",
                 voice_notes: str = "", banned_phrases: list[str] | None = None,
                 angles: dict[str, str] | None = None) -> tuple[str, str]:
    b = LETTER_BUDGET
    if lang == "de":
        conventions = ("German business letter conventions: opening 'Sehr geehrter Herr <Nachname>,' / "
                       "'Sehr geehrte Frau <Nachname>,' or 'Sehr geehrte Damen und Herren,' if no contact "
                       "person; formal 'Sie'; title starts with 'Bewerbung als …'; closing 'Mit freundlichen "
                       "Grüßen,'; enclosures e.g. 'Lebenslauf, Zeugnisse'. In recipient_lines use "
                       "'z. Hd. Herrn …' / 'z. Hd. Frau …' for the contact person.")
    else:
        conventions = ("English business letter conventions: opening 'Dear Mr <Last name>,' / 'Dear Ms <Last "
                       "name>,' or 'Dear Hiring Team,' if no contact person; title starts with 'Application for "
                       "…'; closing 'Kind regards,'; enclosures e.g. 'CV, certificates'. In recipient_lines use "
                       "'Attn: …' for the contact person.")
    sample_txt = "\n\n---\n\n".join(s.strip() for s in samples if s.strip())[:6000]
    company = str(ad.get("company") or "").strip()
    if lang == "de":
        sec1_name = "Über mich"
        sec2_name = f"Warum {company}" if company else "Warum das Unternehmen"
        sec3_name = "Warum ich"
    else:
        sec1_name = "About Me"
        sec2_name = f"Why {company}" if company else "Why the company"
        sec3_name = "Why Me"

    system = f"""You are an expert cover-letter writer. You write a persuasive, specific, one-page cover
letter for the candidate, tailored to the job advert. Reply with a single JSON object and nothing else.

{NO_INVENT}

STYLE:
- Write in {LANG_NAME[lang]}. {conventions}
- Specific to this company and role: connect concrete profile facts to the advert's requirements.
- Confident and natural, no clichés ("I am writing to apply…"), no repetition of the CV as a list.
- Mark nothing bold, no markdown except [label](url) links if needed.
- Never describe the candidate with gendered nouns that are not in the profile (e.g. "Doktorandin",
  "Absolvent"); prefer neutral phrasing such as "In meiner Promotion an der …".
- The closing formula ("Mit freundlichen Grüßen" / "Kind regards") goes ONLY into "closing", never into
  "closing_paragraph".
- recipient_lines / address_lines are the EMPLOYER's details from the advert — never the candidate's own
  address. Leave them empty if the advert has none."""

    extras_txt = "\n".join(f"- {k}: {v}" for k, v in extras.items() if v) or "- (none)"
    angles_txt = "\n".join(f"- {k}: {v}" for k, v in (angles or {}).items() if v) or "- (none)"
    voice_txt = f"\nVOICE DNA: {voice_notes}" if voice_notes else ""
    banned_txt = f"\nBANNED CLICHÉS: {', '.join(banned_phrases)}" if banned_phrases else ""
    feedback_block = f"FIX THESE PROBLEMS FROM YOUR PREVIOUS ANSWER:\n{feedback}" if feedback else ""
    user = f"""Write the cover letter.

STRUCTURE AND STRICT LENGTH BUDGET (the letter must fit on ONE A4 page):
- "title": max {b['title_chars']} characters, the application subject line with the exact role name.
- Exactly 3 "sections", each with the exact heading specified below and exactly 1 paragraph:
  1. "{sec1_name}": candidate background, current professional focus, and core profile relevant to the role.
  2. "{sec2_name}": motivation for joining this specific company, alignment with the company's mission/products/culture and this role.
  3. "{sec3_name}": why the candidate is the best fit, relevant experience, key achievements, and value delivered.
- "closing_paragraph": max {b['closing_chars']} characters: location/availability/salary (only if given
  below), and a request for an interview.
- TOTAL length of all section paragraphs + closing_paragraph: max {b['body_chars']} characters.

JSON format:
{{
  "company": "company name",
  "recipient_lines": ["company", "department (if known)", "contact line (if known)"],
  "address_lines": ["street", "postal code city"],
  "title": "...",
  "opening": "...",
  "sections": [
    {{"heading": "{sec1_name}", "paragraphs": ["..."]}},
    {{"heading": "{sec2_name}", "paragraphs": ["..."]}},
    {{"heading": "{sec3_name}", "paragraphs": ["..."]}}
  ],
  "closing_paragraph": "...",
  "closing": "...",
  "enclosures": "..."
}}
{feedback_block}

CANDIDATE'S EXTRA NOTES (use if relevant; these are facts too):
{extras_txt}

CANDIDATE'S COVER LETTER ANGLES (why this company / problems to solve / approach / tone):
{angles_txt}{voice_txt}{banned_txt}

CANDIDATE'S HEADLINE: {cv_headline}

JOB ADVERT (parsed):
{json.dumps(ad, ensure_ascii=False, indent=1)}

JOB ADVERT (full text):
\"\"\"
{ad_text.strip()[:12000]}
\"\"\"

PROFILE:
{json.dumps(profile_json, ensure_ascii=False, indent=1)}
{('STYLE EXAMPLES — earlier letters by the candidate (imitate tone, not content):' + chr(10) + sample_txt) if sample_txt else ''}"""
    return system, user


def shorten(kind: str, content_json: dict, problem: str, lang: str) -> tuple[str, str]:
    what = "CV" if kind == "cv" else "cover letter"
    system = (f"You shorten a {what} so that it fits on exactly one page. Reply with a single JSON object in "
              "exactly the same format as the input and nothing else. Do not add any new facts.")
    user = f"""The {what} below does not fit on one page: {problem}

Shorten it by at least the stated amount: tighten wording, merge or drop the least relevant bullets,
sentences or entries. Keep the language ({LANG_NAME[lang]}), the JSON keys, the ids and all facts that remain.

{json.dumps(content_json, ensure_ascii=False, indent=1)}"""
    return system, user


def import_profile(cv_text: str, schema_example: dict) -> tuple[str, str]:
    system = ("You convert the text of a CV/résumé into structured JSON. Reply with a single JSON object and "
              "nothing else. Copy facts exactly; never invent or embellish anything. Leave fields empty when "
              "the CV doesn't contain them.")
    user = f"""Convert this CV into JSON with exactly this structure (example values show the format):

{json.dumps(schema_example, ensure_ascii=False, indent=1)}

Rules:
- Dates as "YYYY-MM" (or "YYYY" if only the year is known). Ongoing positions: "current": true, "end": "".
- Bullets: copy each achievement/responsibility as written, priority 1 (most important) to 3.
- Skills grouped into the CV's own categories; languages with level "Native" or CEFR (A1-C2) or as written.
- The text may come from a two-column PDF, so sidebar items (contact, skills, languages, interests) can be
  mixed into other sections: put every item where it belongs.
- "uncertain": list of field paths you could not determine confidently (e.g. "experience[1].start").

CV TEXT:
\"\"\"
{cv_text.strip()[:20000]}
\"\"\""""
    return system, user
