"""Orchestrates: parse advert → tailor CV → write letter → fact check → fit to one page."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from typing import Callable

from pydantic import ValidationError

from .. import i18n
from ..fit import Workbench, problem_text, trim_cv, trim_letter
from ..i18n import plain
from ..models import CvContent, LetterContent, ParsedAd, Profile
from ..render import FitReport, Renderer
import cv_maker.llm.prompts as prompts
from .client import Cancelled, LLMClient, LLMError

ProgressFn = Callable[[str], None]


@dataclass
class Result:
    ad: ParsedAd
    cv: CvContent
    letter: LetterContent
    cv_report: FitReport
    letter_report: FitReport
    notes: list[str] = field(default_factory=list)


def profile_for_prompt(profile: Profile) -> dict:
    """The profile without contact details or file names (privacy + shorter prompts)."""
    d = profile.model_dump(mode="json")
    d["personal"] = {"headline": profile.personal.headline, "city": profile.personal.city,
                     "country": profile.personal.country}
    d.pop("letter", None)
    d.pop("links", None)
    d.pop("voice_dna", None)
    d.pop("targets", None)

    def prune(x):
        if isinstance(x, dict):
            return {k: prune(v) for k, v in x.items() if v not in ("", [], None, False)}
        if isinstance(x, list):
            return [prune(v) for v in x]
        return x

    return prune(d)


# ---------------------------------------------------------------- checks


_NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?:%|×)?")
_NORM = re.compile(r"[^a-z0-9+#]")


def _norm(s: str) -> str:
    return _NORM.sub("", s.lower())


def _numbers(text: str) -> set[str]:
    return {re.sub(r"[.,%×]", "", n) for n in _NUM.findall(plain(text))}


def corpus_numbers(*texts: str) -> set[str]:
    out: set[str] = set()
    for t in texts:
        out |= _numbers(t)
        # also allow plain years/digits contained in dates like 2023-09
        out |= set(re.findall(r"\d+", t))
    return out


def cv_text_fields(c: CvContent) -> list[str]:
    out = [c.headline, c.summary]
    for sec in (c.experience, c.projects, c.education, c.volunteering):
        for t in sec:
            out += t.bullets + [t.title or ""]
    for sec in (c.awards, c.conferences, c.certifications, c.publications):
        for t in sec:
            out += [t.title or "", t.text or ""]
    return out


def letter_text_fields(L: LetterContent) -> list[str]:
    out = [L.title, L.closing_paragraph]
    for s in L.sections:
        out += [s.heading] + s.paragraphs
    return out


def sanitize_cv(raw: dict, profile: Profile) -> tuple[CvContent, list[str]]:
    problems: list[str] = []
    ids = profile.all_ids()
    for sec in ("experience", "projects", "education", "volunteering", "certifications", "conferences",
                "publications", "awards"):
        items = raw.get(sec) or []
        if not isinstance(items, list):
            items = []
        seen, keep = set(), []
        for it in items:
            if isinstance(it, str):
                it = {"id": it}
            if not isinstance(it, dict):
                continue
            iid = str(it.get("id", ""))
            if ids.get(iid) != sec:
                problems.append(f"'{iid}' is not a valid id in profile section '{sec}' — use only existing ids.")
                continue
            if iid in seen:
                continue
            seen.add(iid)
            if "bullets" in it:
                it["bullets"] = [str(b) for b in (it.get("bullets") or []) if str(b).strip()][:4]
            keep.append(it)
        raw[sec] = keep
    for key in ("skills", "languages", "interests"):
        if not isinstance(raw.get(key), list):
            raw[key] = []
    raw["interests"] = [str(x) for x in raw["interests"]]
    try:
        c = CvContent.model_validate(raw)
    except ValidationError as e:
        raise LLMError(f"CV JSON has the wrong format: {e.errors()[0]['msg']}") from e
    if not c.experience and profile.experience:
        problems.append("You must include at least the most recent experience entry.")
    return c, problems


def check_cv_facts(c: CvContent, profile: Profile, allowed_numbers: set[str]) -> list[str]:
    problems = []
    if len(c.headline) > 60:
        problems.append(f"The headline is {len(c.headline)} characters long; it must be at most 60.")
    known = set()
    for s in profile.skills:
        known |= {_norm(x) for x in s.skills}
    for sec in (profile.experience, profile.projects):
        for e in sec:
            known |= {_norm(x) for x in e.technologies}
    for s in c.skills:
        for item in s.items:
            if _norm(item) not in known:
                problems.append(f"Skill '{item}' is not in the profile.")
    for text in cv_text_fields(c):
        for n in _numbers(text):
            if n not in allowed_numbers:
                problems.append(f"The number '{n}' in “{plain(text)[:80]}” does not appear in the profile.")
    return problems


def check_letter_facts(L: LetterContent, allowed_numbers: set[str]) -> list[str]:
    problems = []
    for text in letter_text_fields(L):
        for n in _numbers(text):
            if n not in allowed_numbers:
                problems.append(f"The number '{n}' in “{plain(text)[:80]}” is not supported by the profile, "
                                "the advert or the notes.")
    return problems


def drop_unknown_tools(c: CvContent, problems: list[str]) -> list[str]:
    """After the retry: remove single-word skills that are not in the profile (likely invented tools)."""
    notes = []
    bad = {p.split("'")[1] for p in problems if p.startswith("Skill '")}
    for s in c.skills:
        keep = []
        for item in s.items:
            if item in bad and " " not in item.strip():
                notes.append(f"Removed skill '{item}' (not in your profile).")
            else:
                if item in bad:
                    notes.append(f"Please verify skill '{item}' (not literally in your profile).")
                keep.append(item)
        s.items = keep
    c.skills = [s for s in c.skills if s.items]
    return notes


_CLOSING_TAIL = re.compile(r"\s*(Mit freundlichen Grüßen|Mit besten Grüßen|Viele Grüße|Freundliche Grüße|"
                          r"Kind regards|Best regards|Sincerely|Yours sincerely|Yours faithfully)[,.!]?\s*$", re.I)


def sanitize_letter(raw: dict, ad: ParsedAd, lang: str, candidate: Profile | None = None) -> LetterContent:
    for key in ("recipient_lines", "address_lines", "sections"):
        if not isinstance(raw.get(key), list):
            raw[key] = []
    secs = []
    for s in raw["sections"]:
        if isinstance(s, dict):
            paras = s.get("paragraphs")
            if isinstance(paras, str):
                paras = [paras]
            if not paras and s.get("text"):
                paras = [s["text"]]
            secs.append({"heading": str(s.get("heading", "")), "paragraphs": [str(p) for p in paras or []]})
    raw["sections"] = secs
    raw["recipient_lines"] = [str(x) for x in raw["recipient_lines"]]
    raw["address_lines"] = [str(x) for x in raw["address_lines"]]
    try:
        L = LetterContent.model_validate(raw)
    except ValidationError as e:
        raise LLMError(f"Letter JSON has the wrong format: {e.errors()[0]['msg']}") from e
    L.company = L.company or ad.company
    # The focused extraction of the advert is more reliable than the letter writer for addresses.
    if ad.recipient_lines:
        L.recipient_lines = ad.recipient_lines
    elif not L.recipient_lines:
        L.recipient_lines = [ad.company] if ad.company else []
    if ad.address_lines:
        L.address_lines = ad.address_lines
    elif candidate is not None:
        own = {x.lower() for x in (candidate.personal.street, candidate.personal.city,
                                   candidate.personal.postal_code) if x}
        if any(o in line.lower() for line in L.address_lines for o in own):
            L.address_lines = []
    L.closing_paragraph = _CLOSING_TAIL.sub("", L.closing_paragraph).strip()
    if not L.closing:
        L.closing = i18n.label(lang, "closing")
    comp = L.company or ad.company or ""
    if lang == "de":
        default_headings = ["Über mich", f"Warum {comp}" if comp else "Warum das Unternehmen", "Warum ich"]
    else:
        default_headings = ["About Me", f"Why {comp}" if comp else "Why the company", "Why Me"]
    for i, s in enumerate(L.sections):
        if not s.heading.strip() and i < len(default_headings):
            s.heading = default_headings[i]
    return L


# --------------------------------------------------------------- pipeline


class Pipeline:
    def __init__(self, client: LLMClient | None, profile: Profile, renderer: Renderer, lang: str,
                 progress: ProgressFn | None = None, cancel: threading.Event | None = None) -> None:
        self.client = client
        self.profile = profile
        self.lang = lang
        self.wb = Workbench(renderer, profile, lang)
        self.progress = progress or (lambda msg: None)
        self.cancel = cancel or threading.Event()
        self.pjson = profile_for_prompt(profile)

    def _check_cancel(self) -> None:
        if self.cancel.is_set():
            raise Cancelled()

    def _ask(self, system: str, user: str) -> dict:
        self._check_cancel()
        assert self.client is not None
        out = self.client.chat_json(system, user, cancel=self.cancel)
        self._check_cancel()
        return out

    def _ask_retry(self, build: Callable[[str], tuple[str, str]], parse: Callable[[dict], object]):
        """Ask, and if the answer is malformed, ask once more with the error as feedback."""
        try:
            return parse(self._ask(*build("")))
        except LLMError as e:
            self.progress("Answer was malformed — asking again…")
            return parse(self._ask(*build(f"- {e}. Return valid JSON in the requested format.")))

    # ---- steps

    def parse_ad(self, ad_text: str) -> ParsedAd:
        self.progress("Reading the job advert…")
        raw = self._ask_retry(lambda fb: prompts.parse_ad(ad_text), lambda d: d)
        for key in ("recipient_lines", "address_lines", "requirements", "keywords"):
            v = raw.get(key)
            raw[key] = [str(x) for x in v] if isinstance(v, list) else ([str(v)] if v else [])
        for k, v in list(raw.items()):
            if v is None:
                raw[k] = ""
            elif not isinstance(v, (list, str)):
                raw[k] = str(v)
        return ParsedAd.model_validate(raw)

    def tailor_cv(self, ad: ParsedAd, ad_text: str, extras: dict) -> tuple[CvContent, list[str]]:
        self.progress("Tailoring your CV…")
        allowed = corpus_numbers(json.dumps(self.pjson, ensure_ascii=False))
        ad_d = ad.model_dump()
        feedback = ""
        notes: list[str] = []
        content = None
        for attempt in range(2):
            raw = self._ask_retry(
                lambda fb: prompts.tailor_cv(
                    self.pjson, ad_d, self.lang, feedback or fb,
                    house_rules=self.profile.voice_dna.house_rules,
                ),
                lambda d: d,
            )
            content, problems = sanitize_cv(raw, self.profile)
            problems += check_cv_facts(content, self.profile, allowed)
            if not problems:
                break
            if attempt == 0:
                self.progress("Fact check found issues — asking the AI to fix them…")
                feedback = "\n".join(f"- {p}" for p in problems[:15])
            else:
                notes += drop_unknown_tools(content, problems)
                notes += [f"Please verify: {p}" for p in problems if not p.startswith("Skill '")]
        if not content.headline or len(content.headline) > 70:
            content.headline = self.profile.personal.headline
        if not content.languages:
            content.languages = [{"name": lng.name, "level": lng.level} for lng in self.profile.languages]
        return content, notes

    def write_letter(self, ad: ParsedAd, ad_text: str, extras: dict, headline: str) -> tuple[LetterContent, list[str]]:
        self.progress("Writing your cover letter…")
        allowed = corpus_numbers(json.dumps(self.pjson, ensure_ascii=False), ad_text,
                                 " ".join(str(v) for v in extras.values()))
        ad_d = ad.model_dump()
        feedback = ""
        notes: list[str] = []
        letter = None
        for attempt in range(2):
            raw = self._ask_retry(
                lambda fb: prompts.write_letter(
                    self.pjson, ad_d, ad_text, self.lang, extras,
                    self.profile.letter.samples, headline, feedback or fb,
                    voice_notes=self.profile.voice_dna.tone_notes,
                    banned_phrases=self.profile.voice_dna.banned_phrases,
                ),
                lambda d: d)
            letter = sanitize_letter(raw, ad, self.lang, self.profile)
            problems = check_letter_facts(letter, allowed)
            if len(letter.sections) < 3:
                problems.append("The letter needs 3 sections with paragraphs (1. About Me, 2. Why <company>, 3. Why Me).")
            if not problems:
                break
            if attempt == 0:
                self.progress("Fact check found issues in the letter — asking the AI to fix them…")
                feedback = "\n".join(f"- {p}" for p in problems[:15])
            else:
                notes += [f"Please verify: {p}" for p in problems]
        return letter, notes

    # ---- one-page fitting

    def fit_cv(self, content: CvContent, use_ai: bool = True) -> tuple[CvContent, FitReport, list[str]]:
        self.progress("Checking the CV fits on one page…")
        rep = self.wb.measure_cv(content)
        notes: list[str] = []
        tries = 0
        while not rep.ok and use_ai and self.client is not None and tries < 2:
            tries += 1
            self.progress(f"CV is too long ({rep.describe()}) — asking the AI to shorten it…")
            try:
                raw = self._ask(*prompts.shorten("cv", content.model_dump(exclude_none=True),
                                                 problem_text("cv", rep), self.lang))
                shorter, _ = sanitize_cv(raw, self.profile)
                if not shorter.experience:
                    break
                allowed = corpus_numbers(json.dumps(self.pjson, ensure_ascii=False))
                bad = check_cv_facts(shorter, self.profile, allowed)
                drop_unknown_tools(shorter, bad)
                content = shorter
                rep = self.wb.measure_cv(content)
            except LLMError:
                break
        if not rep.ok:
            self.progress("Trimming the CV to one page…")
            content, removed, rep = trim_cv(self.wb, content)
            notes += removed
        return content, rep, notes

    def fit_letter(self, letter: LetterContent, headline: str, date: str,
                   use_ai: bool = True) -> tuple[LetterContent, FitReport, list[str]]:
        self.progress("Checking the letter fits on one page…")
        rep = self.wb.measure_letter(letter, headline, date)
        notes: list[str] = []
        tries = 0
        while not rep.ok and use_ai and self.client is not None and tries < 2:
            tries += 1
            self.progress(f"Letter is too long ({rep.describe()}) — asking the AI to shorten it…")
            try:
                raw = self._ask(*prompts.shorten("letter", letter.model_dump(), problem_text("letter", rep),
                                                 self.lang))
                shorter = sanitize_letter(raw, ParsedAd(company=letter.company), self.lang)
                if not shorter.sections:
                    break
                letter = shorter
                rep = self.wb.measure_letter(letter, headline, date)
            except LLMError:
                break
        if not rep.ok:
            self.progress("Trimming the letter to one page…")
            letter, removed, rep = trim_letter(self.wb, letter, headline, date)
            notes += removed
        return letter, rep, notes

    # ---- everything

    def run(self, ad_text: str, extras: dict, date: str, parsed_ad: ParsedAd | None = None) -> Result:
        if not ad_text.strip():
            raise LLMError("Paste a job advert first.")
        ad = parsed_ad if parsed_ad is not None else self.parse_ad(ad_text)
        cv, notes = self.tailor_cv(ad, ad_text, extras)
        cv, cv_rep, n2 = self.fit_cv(cv)
        letter, n3 = self.write_letter(ad, ad_text, extras, cv.headline)
        letter, letter_rep, n4 = self.fit_letter(letter, cv.headline, date)
        self.progress("Done.")
        return Result(ad, cv, letter, cv_rep, letter_rep, notes + n2 + n3 + n4)
