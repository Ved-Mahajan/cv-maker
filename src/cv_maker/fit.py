"""Strict one-page enforcement: measuring and deterministic trimming (no AI needed)."""

from __future__ import annotations

import re

from .i18n import plain
from .models import CvContent, LetterContent, Profile
from .render import PT_PER_CM, FitReport, Renderer, build_cv_data, build_letter_data

_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ0-9„“\"(])")


class Workbench:
    """Bundles profile, language and renderer so content can be rendered and measured quickly."""

    def __init__(self, renderer: Renderer, profile: Profile, lang: str,
                 template: str = "cv", include_photo: bool = True) -> None:
        self.r = renderer
        self.profile = profile
        self.lang = lang
        self.template = "cv_ats" if template in ("cv_ats", "ats_single") else "cv"
        self.include_photo = include_photo
        self.photo = renderer.stage_image(profile.personal.photo, "photo") if include_photo else None
        self.signature = renderer.stage_image(profile.letter.signature, "signature")

    def cv_data(self, c: CvContent) -> dict:
        return build_cv_data(self.profile, c, self.lang, self.photo)

    def letter_data(self, letter: LetterContent, headline: str, date: str) -> dict:
        return build_letter_data(self.profile, letter, headline, self.lang, date, self.signature)

    def measure_cv(self, c: CvContent) -> FitReport:
        return self.r.measure(self.template, self.cv_data(c))

    def measure_letter(self, letter: LetterContent, headline: str, date: str) -> FitReport:
        return self.r.measure("letter", self.letter_data(letter, headline, date))


# ----------------------------------------------------------- AI hint text


def problem_text(kind: str, rep: FitReport) -> str:
    parts = []
    if rep.pages > 1 or rep.main_free_pt < 0:
        over = -rep.main_free_pt
        if kind == "cv":
            chars = int(over / 12.5 * 95 * 1.15) + 40
            parts.append(f"the main column (experience/projects/education) is {over / PT_PER_CM:.1f} cm too "
                         f"long — remove about {chars} characters there")
        else:
            chars = int(over / 12.6 * 105 * 1.15) + 60
            parts.append(f"the letter is {over / PT_PER_CM:.1f} cm too long — remove about {chars} characters "
                         "from the paragraphs")
    if rep.sidebar_free_pt is not None and rep.sidebar_free_pt < 0:
        over = -rep.sidebar_free_pt
        chars = int(over / 11 * 40 * 1.15) + 30
        parts.append(f"the sidebar (summary, skills, languages, conferences, interests) is "
                     f"{over / PT_PER_CM:.1f} cm too long — remove about {chars} characters there")
    return "; ".join(parts) + "."


# ------------------------------------------------------- deterministic trim


def _short(text: str, n: int = 60) -> str:
    t = plain(text)
    return t if len(t) <= n else t[: n - 1] + "…"


def _drop_last_sentence(text: str) -> str | None:
    parts = _SENT.split(text.strip())
    if len(parts) <= 1:
        return None
    return " ".join(parts[:-1])


def trim_cv(wb: Workbench, content: CvContent, max_steps: int = 80) -> tuple[CvContent, list[str], FitReport]:
    c = content.model_copy(deep=True)
    removed: list[str] = []
    prio = {}
    for sec in ("experience", "education", "projects", "volunteering"):
        for item in getattr(wb.profile, sec):
            prio[item.id] = item.priority
    names = {e.id: getattr(e, "title", None) or getattr(e, "degree", None) or getattr(e, "name", None)
             or getattr(e, "role", "") for sec in ("experience", "education", "projects", "volunteering")
             for e in getattr(wb.profile, sec)}
    section_rank = {"volunteering": 0, "projects": 1, "education": 2, "experience": 3}

    rep = wb.measure_cv(c)
    steps = 0
    while not rep.ok and steps < max_steps:
        steps += 1
        changed = False
        hidden = set(c.hidden_sections or [])
        side_over = rep.sidebar_free_pt is not None and rep.sidebar_free_pt < 0
        main_over = rep.pages > 1 or rep.main_free_pt < 0

        if side_over:
            if c.conferences and "conferences" not in hidden:
                removed.append("Sidebar: removed a conference entry")
                c.conferences.pop()
                changed = True
            elif c.certifications and "certifications" not in hidden:
                removed.append("Sidebar: removed a certification")
                c.certifications.pop()
                changed = True
            elif len(c.interests) > 0 and "interests" not in hidden:
                removed.append("Sidebar: removed interests")
                c.interests = []
                changed = True
            elif "skills" not in hidden and c.skills:
                longest = max(c.skills, key=lambda s: len(s.items), default=None)
                if longest is not None and len(longest.items) > 3:
                    removed.append(f"Sidebar: removed skill '{longest.items[-1]}'")
                    longest.items.pop()
                    changed = True
                elif len(c.skills) > 2:
                    removed.append(f"Sidebar: removed skill category '{c.skills[-1].category}'")
                    c.skills.pop()
                    changed = True
                elif "summary" not in hidden:
                    shorter = _drop_last_sentence(c.summary)
                    if shorter is not None:
                        removed.append("Sidebar: shortened the profile summary")
                        c.summary = shorter
                        changed = True
            elif "summary" not in hidden:
                shorter = _drop_last_sentence(c.summary)
                if shorter is not None:
                    removed.append("Sidebar: shortened the profile summary")
                    c.summary = shorter
                    changed = True

        if main_over and not changed:
            # 1) drop the least important bullet from entries that keep at least one bullet
            cands = []
            for sec in ("experience", "projects", "education", "volunteering"):
                if sec in hidden:
                    continue
                for idx, t in enumerate(getattr(c, sec)):
                    if len(t.bullets) > 1:
                        cands.append(((-prio.get(t.id, 2), section_rank[sec], -idx), sec, t))
            if cands:
                _, sec, t = min(cands, key=lambda x: x[0])
                removed.append(f"Removed bullet from '{names.get(t.id, sec)}': “{_short(t.bullets[-1])}”")
                t.bullets.pop()
                changed = True
            else:
                # 2) drop whole optional items, least important sections first
                for sec, keep in (("publications", 0), ("volunteering", 0), ("awards", 0), ("projects", 0),
                                  ("education", 1), ("experience", 1)):
                    if sec in hidden:
                        continue
                    lst = getattr(c, sec)
                    if len(lst) > keep:
                        item = lst.pop()
                        removed.append(f"Removed {sec} entry '{names.get(item.id, item.id)}'")
                        changed = True
                        break
                if not changed:
                    # 3) remaining entries lose their last bullets (most recent job keeps one)
                    for sec in ("volunteering", "projects", "education", "experience"):
                        if sec in hidden:
                            continue
                        for idx, t in reversed(list(enumerate(getattr(c, sec)))):
                            if t.bullets and not (sec == "experience" and idx == 0 and len(t.bullets) == 1):
                                removed.append(f"Removed bullet from '{names.get(t.id, sec)}'")
                                t.bullets.pop()
                                changed = True
                                break
                        if changed:
                            break
        if not changed:
            break
        rep = wb.measure_cv(c)
    return c, removed, rep


def trim_letter(wb: Workbench, letter: LetterContent, headline: str, date: str,
                max_steps: int = 60) -> tuple[LetterContent, list[str], FitReport]:
    L = letter.model_copy(deep=True)
    removed: list[str] = []
    rep = wb.measure_letter(L, headline, date)
    steps = 0
    while not rep.ok and steps < max_steps:
        steps += 1
        changed = False
        # longest paragraph that still has more than one sentence loses its last sentence
        cands = []
        for si, s in enumerate(L.sections):
            for pi, p in enumerate(s.paragraphs):
                if _drop_last_sentence(p) is not None:
                    cands.append((len(p), si, pi))
        if cands:
            _, si, pi = max(cands)
            p = L.sections[si].paragraphs[pi]
            last = _SENT.split(p.strip())[-1]
            L.sections[si].paragraphs[pi] = _drop_last_sentence(p)
            removed.append(f"Letter: removed sentence “{_short(last)}”")
            changed = True
        elif _drop_last_sentence(L.closing_paragraph) is not None:
            L.closing_paragraph = _drop_last_sentence(L.closing_paragraph)
            removed.append("Letter: shortened the closing paragraph")
            changed = True
        elif any(len(s.paragraphs) > 1 for s in L.sections):
            s = max(L.sections, key=lambda s: len(s.paragraphs))
            s.paragraphs.pop()
            removed.append(f"Letter: removed a paragraph from '{s.heading}'")
            changed = True
        elif len(L.sections) > 1:
            s = L.sections.pop(1 if len(L.sections) > 2 else -1)
            removed.append(f"Letter: removed section '{s.heading}'")
            changed = True
        elif L.enclosures:
            L.enclosures = ""
            removed.append("Letter: removed the enclosures line")
            changed = True
        if not changed:
            break
        rep = wb.measure_letter(L, headline, date)
    return L, removed, rep
