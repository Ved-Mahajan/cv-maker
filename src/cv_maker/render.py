"""Turn profile + tailored content into Typst data and compile PDFs / PNG previews."""

from __future__ import annotations

import json
import shutil
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

import typst

from . import i18n
from .i18n import clean, fmt_level, fmt_month, fmt_range, label, rich, strip_url
from .models import CvContent, LetterContent, LetterSection, Profile, TEntry
from .paths import TEMPLATES_DIR, resolve_user_file

PT_PER_CM = 72 / 2.54

# Page geometry, mirrored from the templates.
CV_PAGE_H = 792.0
CV_BOTTOM_LIMIT = CV_PAGE_H - 0.35 * PT_PER_CM - 0.8 * PT_PER_CM  # bottom margin + column inset
# The sidebar text may run into the grey box's bottom padding (still looks fine).
SIDEBAR_SLACK = 0.5 * PT_PER_CM
CV_ATS_PAGE_H = 841.89
CV_ATS_BOTTOM_LIMIT = CV_ATS_PAGE_H - 1.1 * PT_PER_CM
LETTER_PAGE_H = 841.89
LETTER_BOTTOM_LIMIT = LETTER_PAGE_H - 1.5 * PT_PER_CM


def placeholder_letter(profile: Profile, lang: str) -> LetterContent:
    if lang == "de":
        return LetterContent(
            company="Firma", recipient_lines=["Firma GmbH", "Personalabteilung"],
            address_lines=["Musterstraße 1", "12345 Musterstadt"], title="Bewerbung als …",
            opening="Sehr geehrte Damen und Herren,",
            sections=[
                LetterSection(heading="Über mich",
                              paragraphs=["Fügen Sie links eine Stellenanzeige ein und klicken Sie auf „Generieren“. "
                                          "Eine passende Vorstellung Ihres Hintergrunds erscheint dann hier."]),
                LetterSection(heading="Warum Firma",
                              paragraphs=["Ihre Motivation für diese Stelle und das Unternehmen wird hier formuliert."]),
                LetterSection(heading="Warum ich",
                              paragraphs=["Ihre relevanten Qualifikationen, Stärken und der Mehrwert für das Team "
                                          "werden hier hervorgehoben."]),
            ],
            closing="Mit freundlichen Grüßen,", enclosures="Lebenslauf, Zeugnisse")
    return LetterContent(
        company="Company", recipient_lines=["Company Ltd.", "Human Resources"],
        address_lines=["1 Example Street", "12345 Example City"], title="Application for …",
        opening="Dear Hiring Team,",
        sections=[
            LetterSection(heading="About Me",
                          paragraphs=["Paste a job advert on the left and click “Generate”. "
                                      "A tailored introduction to your background and focus will appear here."]),
            LetterSection(heading="Why Company",
                          paragraphs=["Your motivation for applying to this company and role will be presented here."]),
            LetterSection(heading="Why Me",
                          paragraphs=["Your key qualifications, relevant achievements, and the value you bring "
                                      "will be highlighted here."]),
        ],
        closing="Kind regards,", enclosures="CV, certificates")


# ------------------------------------------------------------ data builders


def _loc(city: str, country: str) -> str:
    return ", ".join(x for x in (city.strip(), country.strip()) if x)


def default_cv_content(profile: Profile, lang: str = "en", max_bullet_priority: int = 2) -> CvContent:
    """Deterministic content straight from the profile (no AI)."""

    def bullets(items, extra: list[str] | None = None):
        out = list(extra or [])
        out += [b.text for b in items if b.priority <= max_bullet_priority]
        return out

    edu_bullets = []
    for e in profile.education:
        derived = []
        if e.grade:
            derived.append(f"{label(lang, 'grade')}: {e.grade}")
        if e.thesis:
            derived.append(f"{label(lang, 'thesis')}: {e.thesis}")
        if e.supervisor:
            derived.append(f"{label(lang, 'supervisor')}: {e.supervisor}")
        edu_bullets.append(TEntry(id=e.id, bullets=bullets(e.bullets, derived)))

    return CvContent(
        headline=profile.personal.headline,
        summary=profile.summary,
        experience=[TEntry(id=e.id, bullets=bullets(e.bullets)) for e in profile.experience],
        projects=[TEntry(id=p.id, bullets=bullets(p.bullets)) for p in profile.projects],
        education=edu_bullets,
        volunteering=[TEntry(id=v.id, bullets=bullets(v.bullets)) for v in profile.volunteering],
        skills=[{"category": s.name, "items": s.skills} for s in profile.skills],
        languages=[{"name": lang.name, "level": lang.level} for lang in profile.languages],
        certifications=[{"id": c.id} for c in profile.certifications],
        conferences=[{"id": c.id} for c in profile.conferences],
        publications=[{"id": p.id} for p in profile.publications],
        awards=[{"id": a.id} for a in profile.awards],
        interests=list(profile.interests),
    )


def contact_lines(profile: Profile, lang: str) -> list[str]:
    p = profile.personal
    lines = []
    if p.phone:
        lines.append(p.phone)
    if p.email:
        lines.append(p.email)
    addr = ", ".join(x for x in (p.street, " ".join(y for y in (p.postal_code, p.city) if y), p.country) if x)
    if addr:
        lines.append(addr)
    if lang == "de":
        if p.date_of_birth:
            lines.append(f"{label(lang, 'born')}: {p.date_of_birth}")
        if p.nationality:
            lines.append(f"{label(lang, 'nationality')}: {p.nationality}")
    if p.work_permit:
        lines.append(f"{label(lang, 'work_permit')}: {p.work_permit}")
    if p.driving_licence:
        lines.append(f"{label(lang, 'driving_licence')}: {p.driving_licence}")
    for link in profile.links:
        lines.append(f"[{link.label}]({link.url})" if link.url.startswith("http") else link.label)
    return lines


def build_cv_data(profile: Profile, content: CvContent, lang: str, photo: str | None) -> dict:
    hidden = set(content.hidden_sections or [])
    by_id = {}
    for sec in ("experience", "education", "projects", "volunteering", "certifications",
                "publications", "conferences", "awards"):
        for item in getattr(profile, sec):
            by_id[item.id] = item

    def entries(tentries: list[TEntry], kind: str) -> list[dict]:
        out = []
        for t in tentries:
            src = by_id.get(t.id)
            if src is None:
                continue
            if kind == "experience":
                title, sub, loc = src.title, src.employer, _loc(src.city, src.country)
                dates = fmt_range(src.start, src.end, src.current, lang)
            elif kind == "education":
                title, sub, loc = src.degree, _loc(src.institution, src.country), ""
                dates = fmt_range(src.start, src.end, src.current, lang, src.expected)
            elif kind == "projects":
                title, sub, loc = src.name, src.organisation, ""
                dates = fmt_range(src.start, src.end, src.current, lang)
            else:  # volunteering
                title, sub, loc = src.role, src.organisation, _loc(src.city, src.country)
                dates = fmt_range(src.start, src.end, src.current, lang)
            out.append({
                "title": clean(t.title or title),
                "subtitle": clean(t.subtitle if t.subtitle is not None else sub),
                "location": clean(t.location if t.location is not None else loc),
                "dates": dates,
                "bullets": [rich(b) for b in t.bullets if b.strip()],
            })
        return out

    main = []
    if content.experience and "experience" not in hidden:
        main.append({"title": label(lang, "experience"), "kind": "entries",
                     "entries": entries(content.experience, "experience")})
    if content.projects and "projects" not in hidden:
        main.append({"title": clean(content.projects_title) or label(lang, "projects"), "kind": "entries",
                     "entries": entries(content.projects, "projects")})
    if content.education and "education" not in hidden:
        main.append({"title": label(lang, "education"), "kind": "entries",
                     "entries": entries(content.education, "education")})
    if content.publications and "publications" not in hidden:
        pubs = []
        for t in content.publications:
            src = by_id.get(t.id)
            if src is None:
                continue
            pubs.append({"title": clean(t.title or src.title), "venue": clean(t.subtitle or src.venue),
                         "date": fmt_month(src.date, lang), "url": strip_url(src.url),
                         "role": clean(t.text or src.role)})
        main.append({"title": clean(content.publications_title) or label(lang, "publications"), "kind": "pubs", "entries": pubs})
    if content.volunteering and "volunteering" not in hidden:
        main.append({"title": label(lang, "volunteering"), "kind": "entries",
                     "entries": entries(content.volunteering, "volunteering")})
    if content.awards and "awards" not in hidden:
        awards = []
        for t in content.awards:
            src = by_id.get(t.id)
            if src is None:
                continue
            awards.append({"title": clean(t.title or src.title), "text": rich(t.text or src.description)})
        main.append({"title": label(lang, "awards"), "kind": "awards", "entries": awards})
    main = [m for m in main if m["entries"]]

    side_sections = []
    if content.certifications and "certifications" not in hidden:
        items = []
        for t in content.certifications:
            src = by_id.get(t.id)
            if src is None:
                continue
            sub = ", ".join(x for x in (src.issuer, fmt_month(src.date, lang)) if x)
            items.append({"title": clean(t.title or src.name), "subtitle": clean(t.subtitle or sub),
                          "extra": rich(t.text) if t.text else None})
        side_sections.append({"title": label(lang, "certifications"), "entries": items})
    if content.conferences and "conferences" not in hidden:
        items = []
        for t in content.conferences:
            src = by_id.get(t.id)
            if src is None:
                continue
            extra = t.text
            if extra is None and src.title:
                extra = f"{src.kind}: {src.title}" if src.kind else src.title
            items.append({"title": clean(t.title or src.event), "subtitle": clean(t.subtitle or src.location),
                          "extra": rich(extra) if extra else None})
        side_sections.append({"title": label(lang, "conferences"), "entries": items})
    side_sections = [s for s in side_sections if s["entries"]]

    labels_map = {k: label(lang, k) for k in i18n.LABELS["en"]}
    if clean(content.summary_title):
        labels_map["profile"] = clean(content.summary_title)

    raw_contacts = content.contact_lines if content.contact_lines is not None else contact_lines(profile, lang)

    return {
        "lang": lang,
        "labels": labels_map,
        "name": clean(content.name_override or profile.personal.full_name),
        "headline": clean(content.headline or profile.personal.headline),
        "photo": photo,
        "summary": [] if "summary" in hidden else rich(content.summary),
        "contact": [] if "contact" in hidden else [rich(c) for c in raw_contacts if c.strip()],
        "skills": [] if "skills" in hidden else [
            {"category": clean(s.category), "items": clean(", ".join(s.items))}
            for s in content.skills if s.items
        ],
        "languages": [] if "languages" in hidden else [
            {"name": clean(lng.name), "level": clean(fmt_level(lng.level, lang))}
            for lng in content.languages
        ],
        "side_sections": side_sections,
        "interests": "" if "interests" in hidden else clean(" · ".join(content.interests)),
        "main": main,
    }


def build_letter_data(profile: Profile, letter: LetterContent, headline: str, lang: str,
                      date_str: str, signature: str | None) -> dict:
    p = profile.personal
    addr = ", ".join(x for x in (p.street, " ".join(y for y in (p.postal_code, p.city) if y)) if x)
    links = sorted(profile.links, key=lambda lk: "linkedin" not in (lk.label + lk.url).lower())
    homepage = strip_url(links[0].url) if links else ""
    company = clean(letter.company)
    footer = f"{label(lang, 'application')} {company}".strip()
    return {
        "lang": lang,
        "name": clean(p.full_name),
        "position": clean(headline or p.headline),
        "address": clean(addr),
        "phone": clean(p.phone),
        "email": clean(p.email),
        "homepage": homepage,
        "signature": signature,
        "recipient_name": "\n".join(clean(x) for x in letter.recipient_lines if x.strip()),
        "recipient_addr": "\n".join(clean(x) for x in letter.address_lines if x.strip()),
        "date": date_str,
        "title": clean(letter.title),
        "opening": clean(letter.opening),
        "sections": [{"heading": clean(s.heading), "paragraphs": [rich(x) for x in s.paragraphs if x.strip()]}
                     for s in letter.sections],
        "closing_paragraph": rich(letter.closing_paragraph),
        "closing": clean(letter.closing or label(lang, "closing")),
        "enclosure_label": label(lang, "enclosures"),
        "enclosure": clean(letter.enclosures),
        "footer": footer,
    }


# ------------------------------------------------------------------ compile


@dataclass
class FitReport:
    pages: int
    main_free_pt: float  # >= 0 means room left on the page; < 0 means overflow
    sidebar_free_pt: float | None = None  # CV only

    @property
    def ok(self) -> bool:
        return self.pages == 1 and self.main_free_pt >= -0.5 and (
            self.sidebar_free_pt is None or self.sidebar_free_pt >= -0.5)

    @property
    def fill_ratio(self) -> float:
        if self.pages > 1 or self.main_free_pt < 0:
            return min(1.3, 1.0 + max(0.05, (-self.main_free_pt) / 700.0))
        used = max(0.0, 1.0 - max(0.0, self.main_free_pt) / 700.0)
        return round(min(1.0, used), 3)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "pages": self.pages,
            "label": self.describe(),
            "mainFreeCm": round(self.main_free_pt / PT_PER_CM, 2),
            "sidebarFreeCm": round(self.sidebar_free_pt / PT_PER_CM, 2) if self.sidebar_free_pt is not None else None,
            "fillRatio": self.fill_ratio,
        }

    def describe(self) -> str:
        if self.ok:
            return "1 page ✓"
        parts = []
        if self.pages > 1 or self.main_free_pt < 0:
            parts.append(f"main text {(-self.main_free_pt) / PT_PER_CM:.1f} cm too long")
        if self.sidebar_free_pt is not None and self.sidebar_free_pt < 0:
            parts.append(f"sidebar {(-self.sidebar_free_pt) / PT_PER_CM:.1f} cm too long")
        return "Overflows: " + ", ".join(parts) + " ✗"


class Renderer:
    """Compiles the templates in a private build directory. Thread-safe."""

    def __init__(self) -> None:
        self._dir = Path(tempfile.mkdtemp(prefix="cv-maker-"))
        for name in ("cv.typ", "cv_ats.typ", "cover_letter.typ"):
            shutil.copy(TEMPLATES_DIR / name, self._dir / name)
        self._lock = threading.Lock()

    def cleanup(self) -> None:
        shutil.rmtree(self._dir, ignore_errors=True)

    def stage_image(self, path: str, stem: str) -> str | None:
        """Copy an image into the build dir; returns the name the template should use."""
        src = resolve_user_file(path)
        if not src or not src.is_file():
            return None
        name = f"{stem}{src.suffix.lower()}"
        dst = self._dir / name
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime or dst.stat().st_size != src.stat().st_size:
            shutil.copy(src, dst)
        return name

    def _args(self, data: dict) -> dict:
        return {"root": str(self._dir), "ignore_system_fonts": True,
                "sys_inputs": {"data": json.dumps(data, ensure_ascii=False)}}

    def _main(self, kind: str) -> str:
        name = {"cv": "cv.typ", "cv_ats": "cv_ats.typ", "letter": "cover_letter.typ"}.get(kind, "cover_letter.typ")
        return str(self._dir / name)

    def pdf(self, kind: str, data: dict) -> bytes:
        with self._lock:
            return typst.compile(self._main(kind), format="pdf", **self._args(data))

    def png(self, kind: str, data: dict, ppi: float = 180) -> list[bytes]:
        with self._lock:
            out = typst.compile(self._main(kind), format="png", ppi=ppi, **self._args(data))
        return out if isinstance(out, list) else [out]

    def measure(self, kind: str, data: dict) -> FitReport:
        with self._lock:
            args = self._args(data)
            main = self._main(kind)
            if kind == "cv":
                end = json.loads(typst.query(main, "<cvm-main-end>", field="value", one=True, **args))
                side = json.loads(typst.query(main, "<cvm-sidebar>", field="value", one=True, **args))
                pages = _pages(typst.compile(main, format="png", ppi=1, **args))
                main_free = _free(end, pages, CV_BOTTOM_LIMIT, top=0.0)
                return FitReport(pages, main_free, side["avail"] + SIDEBAR_SLACK - side["used"])
            if kind == "cv_ats":
                end = json.loads(typst.query(main, "<cvm-main-end>", field="value", one=True, **args))
                pages = _pages(typst.compile(main, format="png", ppi=1, **args))
                return FitReport(pages, _free(end, pages, CV_ATS_BOTTOM_LIMIT, top=1.25 * PT_PER_CM))
            end = json.loads(typst.query(main, "<cvm-letter-end>", field="value", one=True, **args))
            pages = _pages(typst.compile(main, format="png", ppi=1, **args))
            return FitReport(pages, _free(end, pages, LETTER_BOTTOM_LIMIT, top=1.3 * PT_PER_CM))

    def export_sources(self, kind: str, data: dict, folder: Path) -> None:
        """Write a self-contained .typ + data.json (+ images) for manual tweaking."""
        folder.mkdir(parents=True, exist_ok=True)
        name = {"cv": "cv.typ", "cv_ats": "cv_ats.typ", "letter": "cover_letter.typ"}.get(kind, "cover_letter.typ")
        shutil.copy(self._dir / name, folder / name)
        (folder / f"{Path(name).stem}.data.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        src = (folder / name).read_text(encoding="utf-8").replace(
            'json("data.json")', f'json("{Path(name).stem}.data.json")'
        )
        (folder / name).write_text(src, encoding="utf-8")
        for key in ("photo", "signature"):
            if data.get(key):
                shutil.copy(self._dir / data[key], folder / data[key])


def _pages(out) -> int:
    return len(out) if isinstance(out, list) else 1


def _free(end: dict, pages: int, limit: float, top: float) -> float:
    if pages <= 1 and end["page"] == 1:
        return limit - end["y"]
    # Overflow: distance already used on later pages (approximate) plus a full page per extra page.
    extra_pages = max(end["page"], pages) - 1
    used_on_last = end["y"] - top if end["page"] > 1 else 0
    return -(used_on_last + max(0, extra_pages - 1) * (limit - top) + 1.0)
