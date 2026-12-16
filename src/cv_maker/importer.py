"""Import a profile from an existing CV (PDF or text) with the help of the LLM."""

from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader

import cv_maker.llm.prompts as prompts
from .llm.client import LLMClient, LLMError
from .models import Profile, new_id

SCHEMA_EXAMPLE = {
    "personal": {"first_name": "Alex", "last_name": "Example", "headline": "Data Scientist",
                 "email": "alex@example.com", "phone": "+49 151 0000000", "street": "Musterstr. 1",
                 "postal_code": "10115", "city": "Berlin", "country": "Germany", "date_of_birth": "",
                 "nationality": "", "work_permit": "", "driving_licence": ""},
    "links": [{"label": "LinkedIn", "url": "https://linkedin.com/in/alex"}],
    "summary": "2-4 sentence professional summary",
    "experience": [{"title": "Data Analyst", "employer": "Company GmbH", "city": "Berlin", "country": "Germany",
                    "start": "2021-04", "end": "2023-12", "current": False, "employment_type": "full-time",
                    "description": "", "technologies": ["Python", "SQL"],
                    "bullets": [{"text": "Built …", "priority": 1}]}],
    "education": [{"degree": "M.Sc. Physics", "institution": "University", "city": "", "country": "Germany",
                   "start": "2018-10", "end": "2021-03", "expected": False, "grade": "1.3", "thesis": "",
                   "supervisor": "", "bullets": [{"text": "…", "priority": 2}]}],
    "projects": [{"name": "Project", "organisation": "", "start": "2020-01", "end": "2020-06",
                  "description": "", "url": "", "technologies": [], "bullets": [{"text": "…", "priority": 2}]}],
    "skills": [{"name": "Programming Languages", "skills": ["Python", "SQL"]}],
    "languages": [{"name": "English", "level": "C1"}],
    "certifications": [{"name": "", "issuer": "", "date": "2022-05", "url": ""}],
    "publications": [{"title": "", "venue": "", "date": "2023-01", "url": "", "role": "First author"}],
    "conferences": [{"event": "", "location": "", "date": "2024-03", "kind": "Poster", "title": ""}],
    "awards": [{"title": "", "issuer": "", "date": "", "description": ""}],
    "volunteering": [{"role": "", "organisation": "", "city": "", "country": "", "start": "", "end": "",
                      "bullets": [{"text": "…", "priority": 3}]}],
    "interests": ["Hiking"],
    "uncertain": ["experience[0].start"],
}


class NoTextError(LLMError):
    pass


def pdf_text(path: str | Path) -> str:
    reader = PdfReader(str(path))
    pages = [(p.extract_text() or "") for p in reader.pages]
    text = "\n\n".join(pages).strip()
    if len(re.sub(r"\s", "", text)) < 80:
        layout = "\n\n".join((p.extract_text(extraction_mode="layout") or "") for p in reader.pages).strip()
        if len(re.sub(r"\s", "", layout)) > len(re.sub(r"\s", "", text)):
            text = layout
    if len(re.sub(r"\s", "", text)) < 80:
        raise NoTextError("This PDF contains no readable text (it may be a scanned image). "
                          "Please enter your data manually or paste the text instead.")
    return text


_DATE_KEYS = {"start", "end", "date"}


def _clean_dates(obj, path: str, uncertain: list[str]) -> None:
    """Drop dates that are not YYYY or YYYY-MM so validation succeeds; mark them uncertain."""
    if isinstance(obj, dict):
        for k, v in list(obj.items()):
            p = f"{path}.{k}" if path else k
            if k in _DATE_KEYS and isinstance(v, str):
                v2 = v.strip()
                m = re.match(r"^(\d{4})[-/.](\d{1,2})$", v2) or re.match(r"^(\d{1,2})[-/.](\d{4})$", v2)
                if m:
                    a, b = m.groups()
                    y, mo = (a, b) if len(a) == 4 else (b, a)
                    if 1 <= int(mo) <= 12:
                        v2 = f"{y}-{int(mo):02d}"
                if v2 and not re.match(r"^\d{4}(-(0[1-9]|1[0-2]))?$", v2):
                    if v2.lower() in ("present", "heute", "now", "current", "today", "aktuell"):
                        obj["current"] = True
                    else:
                        uncertain.append(p)
                    v2 = ""
                obj[k] = v2
            elif v is None:
                obj[k] = "" if k not in ("current", "expected") else False
            else:
                _clean_dates(v, p, uncertain)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _clean_dates(v, f"{path}[{i}]", uncertain)


def profile_from_text(client: LLMClient, text: str, cancel=None) -> tuple[Profile, list[str]]:
    system, user = prompts.import_profile(text, SCHEMA_EXAMPLE)
    raw = client.chat_json(system, user, cancel=cancel, max_tokens=12000)
    uncertain = [str(x) for x in raw.pop("uncertain", []) or []]
    _clean_dates(raw, "", uncertain)
    # Normalise bullets given as plain strings.
    for sec in ("experience", "education", "projects", "volunteering"):
        for item in raw.get(sec) or []:
            if isinstance(item, dict):
                item["bullets"] = [b if isinstance(b, dict) else {"text": str(b), "priority": 2}
                                   for b in item.get("bullets") or []]
                for b in item["bullets"]:
                    try:
                        b["priority"] = min(3, max(1, int(b.get("priority", 2))))
                    except (TypeError, ValueError):
                        b["priority"] = 2
    raw.pop("letter", None)
    try:
        profile = Profile.model_validate(raw)
    except Exception as e:
        raise LLMError(f"Could not understand the extracted CV data: {e}") from e
    return profile, uncertain


def merge(base: Profile, new: Profile) -> Profile:
    """Add entries from `new` that aren't in `base` yet; fill empty personal fields."""
    out = base.model_copy(deep=True)
    for k, v in new.personal.model_dump().items():
        if v and not getattr(out.personal, k):
            setattr(out.personal, k, v)
    if not out.summary:
        out.summary = new.summary

    def key(sec: str, item) -> tuple:
        if sec == "experience":
            return (item.title.lower(), item.employer.lower(), item.start)
        if sec == "education":
            return (item.degree.lower(), item.institution.lower(), item.start)
        if sec == "projects":
            return (item.name.lower(), item.organisation.lower(), item.start)
        if sec == "volunteering":
            return (item.role.lower(), item.organisation.lower(), item.start)
        if sec == "certifications":
            return (item.name.lower(),)
        if sec == "publications":
            return (item.title.lower(),)
        if sec == "conferences":
            return (item.event.lower(), item.title.lower())
        if sec == "awards":
            return (item.title.lower(),)
        raise KeyError(sec)

    for sec in ("experience", "education", "projects", "volunteering", "certifications", "publications",
                "conferences", "awards"):
        existing = {key(sec, i) for i in getattr(out, sec)}
        for item in getattr(new, sec):
            if key(sec, item) not in existing:
                item = item.model_copy(update={"id": new_id()})
                getattr(out, sec).append(item)
    cats = {c.name.lower(): c for c in out.skills}
    for c in new.skills:
        if c.name.lower() in cats:
            have = {s.lower() for s in cats[c.name.lower()].skills}
            cats[c.name.lower()].skills += [s for s in c.skills if s.lower() not in have]
        else:
            out.skills.append(c)
    langs = {lng.name.lower() for lng in out.languages}
    out.languages += [lng for lng in new.languages if lng.name.lower() not in langs]
    links = {lk.url for lk in out.links}
    out.links += [lk for lk in new.links if lk.url not in links]
    out.interests += [i for i in new.interests if i not in out.interests]
    return out
