"""Labels, dates and small text helpers for English and German output."""

from __future__ import annotations

import datetime as _dt
import re

LABELS = {
    "en": {
        "profile": "Profile",
        "contact": "Contact",
        "skills": "Technical Skills",
        "languages": "Languages",
        "certifications": "Certifications",
        "conferences": "Conferences",
        "interests": "Interests",
        "experience": "Professional Experience",
        "projects": "Selected Projects",
        "education": "Education",
        "publications": "Selected Publications",
        "volunteering": "Volunteering",
        "awards": "Honours & Awards",
        "present": "present",
        "expected": "expected",
        "enclosures": "Enclosures",
        "application": "Application",
        "born": "Born",
        "nationality": "Nationality",
        "work_permit": "Work permit",
        "driving_licence": "Driving licence",
        "closing": "Kind regards,",
        "native": "Native",
        "grade": "Grade",
        "thesis": "Thesis",
        "supervisor": "Supervisor",
    },
    "de": {
        "profile": "Profil",
        "contact": "Kontakt",
        "skills": "Fachkenntnisse",
        "languages": "Sprachen",
        "certifications": "Zertifikate",
        "conferences": "Konferenzen",
        "interests": "Interessen",
        "experience": "Berufserfahrung",
        "projects": "Ausgewählte Projekte",
        "education": "Ausbildung",
        "publications": "Ausgewählte Publikationen",
        "volunteering": "Ehrenamt",
        "awards": "Auszeichnungen",
        "present": "heute",
        "expected": "voraussichtlich",
        "enclosures": "Anlagen",
        "application": "Bewerbung",
        "born": "Geboren",
        "nationality": "Staatsangehörigkeit",
        "work_permit": "Arbeitserlaubnis",
        "driving_licence": "Führerschein",
        "closing": "Mit freundlichen Grüßen,",
        "native": "Muttersprache",
        "grade": "Note",
        "thesis": "Abschlussarbeit",
        "supervisor": "Betreuer/in",
    },
}

_MONTH_SHORT = {
    "en": ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."],
    "de": ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."],
}
_MONTH_LONG = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
           "Oktober", "November", "Dezember"],
}

_LEVELS_DE = {"native": "Muttersprache", "fluent": "Fließend", "basic": "Grundkenntnisse"}
_LEVELS_EN = {"muttersprache": "Native", "fließend": "Fluent", "grundkenntnisse": "Basic"}


def label(lang: str, key: str) -> str:
    return LABELS.get(lang, LABELS["en"])[key]


def fmt_month(ym: str, lang: str) -> str:
    if not ym:
        return ""
    parts = ym.split("-")
    if len(parts) == 1:
        return parts[0]
    return f"{_MONTH_SHORT[lang][int(parts[1]) - 1]} {parts[0]}"


def fmt_range(start: str, end: str, current: bool, lang: str, expected: bool = False) -> str:
    s = fmt_month(start, lang)
    if current:
        e = label(lang, "present")
    else:
        e = fmt_month(end, lang)
        if e and expected:
            e = f"{e} ({label(lang, 'expected')})"
    if s and e:
        return f"{s} – {e}"
    return s or e


def fmt_letter_date(lang: str, date: _dt.date | None = None) -> str:
    d = date or _dt.date.today()
    if lang == "de":
        return f"{d.day}. {_MONTH_LONG['de'][d.month - 1]} {d.year}"
    return f"{d.day} {_MONTH_LONG['en'][d.month - 1]} {d.year}"


def fmt_level(level: str, lang: str) -> str:
    key = level.strip().lower()
    if lang == "de":
        return _LEVELS_DE.get(key, level)
    return _LEVELS_EN.get(key, level)


# ------------------------------------------------------------ rich text


_WS = re.compile(r"\s+")
_TOKEN = re.compile(r"\*\*(.+?)\*\*|\[([^\]]+)\]\((https?://[^)\s]+)\)")


def smart_quotes(text: str) -> str:
    """Typographic apostrophes/quotes, like Typst's markup mode produces."""
    text = re.sub(r"(\w)'", "\\1’", text)
    text = re.sub(r"'(\w)", "‘\\1", text)
    text = text.replace("'", "’")
    text = re.sub(r'"(\S)', "“\\1", text)
    text = text.replace('"', "”")
    return text


def clean(text: str) -> str:
    return smart_quotes(_WS.sub(" ", text or "").strip())


def rich(text: str) -> list[dict]:
    """Convert a tiny markdown subset (**bold**, [label](url)) into render segments."""
    text = _WS.sub(" ", text or "").strip()
    segs: list[dict] = []
    pos = 0
    for m in _TOKEN.finditer(text):
        if m.start() > pos:
            segs.append({"t": smart_quotes(text[pos:m.start()])})
        if m.group(1) is not None:
            segs.append({"b": smart_quotes(m.group(1))})
        else:
            segs.append({"t": smart_quotes(m.group(2)), "u": m.group(3)})
        pos = m.end()
    if pos < len(text):
        segs.append({"t": smart_quotes(text[pos:])})
    return segs


def plain(text: str) -> str:
    """Strip the markdown subset (for prompts, fact checks and measuring)."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text or "")
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1", text)


def strip_url(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
