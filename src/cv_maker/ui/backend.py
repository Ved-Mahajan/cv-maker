"""Reactive Python <-> QML ViewModel bridging all 5 workspaces, Typst rendering, ATS checks, and AI pipelines."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QFileDialog

from .. import (
    ats,
    career_suite,
    config,
    evaluation,
    i18n,
    importer,
    markdown_export,
    outreach,
    profile_store,
    radar,
    scanner,
    workspace_store,
)
from ..config import LLMSettings, Settings
from ..fit import Workbench
from ..llm.client import (
    CLOUD_PROVIDERS,
    PROVIDERS,
    LLMClient,
    LLMError,
    agy_auth_status,
    agy_binary,
    agy_models,
    agy_usage_summary,
    ollama_models,
)
from ..llm.pipeline import Pipeline, Result
from ..models import (
    ApplicationRecord,
    CvContent,
    EvaluationReport,
    InboxItem,
    LetterContent,
    ParsedAd,
    PortalSource,
    Profile,
    SalaryObservation,
    StarStory,
    TEntry,
    TItem,
)
from ..render import FitReport, Renderer, contact_lines as build_contact_lines, default_cv_content, placeholder_letter
from . import workers
from .image_provider import PreviewImageProvider, UserImageProvider


def _safe_name(name: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", name or "", flags=re.UNICODE).strip("_")
    return s[:40] or "Company"


class StudioBackend(QObject):
    """Central reactive ViewModel exposed to QML as `backend`."""

    workspaceChanged = Signal()
    studioTabChanged = Signal()
    previewKindChanged = Signal()
    themeModeChanged = Signal()
    sidebarCollapsedChanged = Signal()
    cvTemplateChanged = Signal()
    includePhotoChanged = Signal()
    marketPresetChanged = Signal()
    languageChanged = Signal()
    zoomFactorChanged = Signal()
    activeSheetChanged = Signal()
    busyChanged = Signal()
    statusTextChanged = Signal()
    renderingChanged = Signal()
    previewChanged = Signal()
    atsSummaryChanged = Signal()
    aiStateChanged = Signal()
    jobInputChanged = Signal()
    notesChanged = Signal()
    evaluationChanged = Signal()
    cvStateChanged = Signal()
    letterStateChanged = Signal()
    outreachStateChanged = Signal()
    profileStateChanged = Signal()
    discoverStateChanged = Signal()
    trackerStateChanged = Signal()
    interviewStateChanged = Signal()
    insightsStateChanged = Signal()
    confirmStateChanged = Signal()
    toastRequested = Signal(str, str, str)
    fieldRewriteFinished = Signal(str, str, str)

    def __init__(
        self,
        settings: Settings,
        profile: Profile | None,
        preview_provider: PreviewImageProvider | None = None,
        user_img_provider: UserImageProvider | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings
        self.profile = profile or Profile()
        self.preview_provider = preview_provider or PreviewImageProvider()
        self.user_img_provider = user_img_provider or UserImageProvider()
        self.renderer = Renderer()

        self._workspace = "studio"
        self._studio_tab = "cv"
        self._preview_kind = "cv"
        self._theme_mode = settings.theme if settings.theme in ("light", "dark") else "light"
        self._sidebar_collapsed = settings.sidebar_collapsed
        self._cv_template = settings.cv_template if settings.cv_template in ("two_column", "ats_single") else "two_column"
        self._include_photo = settings.include_photo
        self._market_preset = settings.market_preset if settings.market_preset in ("dach", "international") else "dach"
        self._lang = settings.language if settings.language in ("en", "de") else "en"
        self._zoom_factor = 1.0
        self._active_sheet = "" if (settings.onboarded and profile is not None) else "onboarding"

        self._busy = False
        self._status_text = ""
        self._rendering = False
        self._task = None
        self._render_task = None
        self._fetch_task = None
        self._field_ai_task = None
        self._render_gen = 0
        self._preview_rev = 0
        self._preview_pages = 1
        self._user_img_rev = 0

        self.cv: CvContent = default_cv_content(self.profile, self._lang)
        self.letter: LetterContent = placeholder_letter(self.profile, self._lang)
        self.cv_generated = False
        self.letter_generated = False
        self.cv_rep: FitReport | None = None
        self.letter_rep: FitReport | None = None
        self.ats_report: ats.AtsReport | None = None
        self.eval_report: EvaluationReport | None = None
        self.current_app_id: str = ""
        self._hm_audit: dict = {}
        self._deep_brief: dict = {}

        self._job_url = ""
        self._job_advert = ""
        self._liveness: dict = {"status": "unknown", "reason": "", "postedAt": ""}
        self._job_summary: dict = {"hasSummary": False}
        self._cached_parsed_ad: tuple[str, ParsedAd] | None = None
        self._extra_enabled = False
        self._extra_salary = self.profile.letter.salary
        self._extra_start = self.profile.letter.start_date
        self._extra_note = ""
        self._angle_why = ""
        self._angle_problems = ""
        self._angle_approach = ""
        self._angle_tone = ""
        self._notes: list[dict] = []

        self._outreach_drafts: dict = {}
        self._form_answers: list[dict] = []
        self._linkedin_matches: list[dict] = []

        self._profile_dirty = False
        self._uncertain_paths: dict[str, str] = {}
        self._missing_paths: dict[str, str] = {}
        self._confirm_state: dict = {}
        self._pending_import_path = ""

        self._ollama_models: list[str] = []
        self._ollama_status = "Checking Ollama…"
        self._agy_models: list[dict[str, str]] = [
            {"id": m, "name": m} for m in PROVIDERS["antigravity"].models
        ]
        self._agy_status = "Checking Antigravity CLI (`agy`)…"
        self._agy_usage = ""
        self._cloud_models: list[str] = list(PROVIDERS.get(settings.llm.provider, PROVIDERS["openai"]).models)
        self._ai_test_status = ""
        self._ai_busy = False

        self._funded_list: list[dict] = []
        self._upskill_ideas: dict = {}
        self._practice_history: list[dict[str, str]] = []
        self._practice_feedback = ""

        self._sync_user_images()

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(400)
        self._render_timer.timeout.connect(self._render_now)

    # ------------------------------------------------------------ properties

    @Property(str, notify=workspaceChanged)
    def workspace(self) -> str:
        return self._workspace

    @Property(str, notify=studioTabChanged)
    def studioTab(self) -> str:  # noqa: N802
        return self._studio_tab

    @Property(str, notify=previewKindChanged)
    def previewKind(self) -> str:  # noqa: N802
        return self._preview_kind

    @Property(str, notify=themeModeChanged)
    def themeMode(self) -> str:  # noqa: N802
        return self._theme_mode

    @Property(bool, notify=sidebarCollapsedChanged)
    def sidebarCollapsed(self) -> bool:  # noqa: N802
        return self._sidebar_collapsed

    @Property(str, notify=cvTemplateChanged)
    def cvTemplate(self) -> str:  # noqa: N802
        return self._cv_template

    @Property(bool, notify=includePhotoChanged)
    def includePhoto(self) -> bool:  # noqa: N802
        return self._include_photo

    @Property(str, notify=marketPresetChanged)
    def marketPreset(self) -> str:  # noqa: N802
        return self._market_preset

    @Property(str, notify=languageChanged)
    def language(self) -> str:
        return self._lang

    @Property(float, notify=zoomFactorChanged)
    def zoomFactor(self) -> float:  # noqa: N802
        return self._zoom_factor

    @Property(str, notify=activeSheetChanged)
    def activeSheet(self) -> str:  # noqa: N802
        return self._active_sheet

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(str, notify=statusTextChanged)
    def statusText(self) -> str:  # noqa: N802
        return self._status_text

    @Property(bool, notify=renderingChanged)
    def rendering(self) -> bool:
        return self._rendering

    @Property(int, notify=previewChanged)
    def previewRevision(self) -> int:  # noqa: N802
        return self._preview_rev

    @Property(int, notify=previewChanged)
    def previewPageCount(self) -> int:  # noqa: N802
        return self._preview_pages

    @Property("QVariantMap", notify=previewChanged)
    def cvFit(self) -> dict:  # noqa: N802
        return self.cv_rep.to_dict() if self.cv_rep else {"ok": True, "pages": 1, "label": "Ready", "fillRatio": 0.5}

    @Property("QVariantMap", notify=previewChanged)
    def letterFit(self) -> dict:  # noqa: N802
        return self.letter_rep.to_dict() if self.letter_rep else {"ok": True, "pages": 1, "label": "Ready", "fillRatio": 0.5}

    @Property(bool, notify=previewChanged)
    def exportReady(self) -> bool:  # noqa: N802
        cv_ok = self.cv_rep is not None and self.cv_rep.ok
        letter_ok = (not self.letter_generated) or (self.letter_rep is not None and self.letter_rep.ok)
        return cv_ok and letter_ok

    @Property(str, notify=previewChanged)
    def exportHint(self) -> str:  # noqa: N802
        cv_ok = self.cv_rep is not None and self.cv_rep.ok
        letter_ok = (not self.letter_generated) or (self.letter_rep is not None and self.letter_rep.ok)
        if not cv_ok:
            return "CV must fit on one page to export"
        if not letter_ok:
            return "Letter must fit on one page to export"
        return ""

    @Property("QVariantMap", notify=atsSummaryChanged)
    def atsSummary(self) -> dict:  # noqa: N802
        return self.ats_report.to_dict() if self.ats_report else {"score": 0, "grade": "—", "issues": [], "lints": [], "titleChanges": []}

    @Property("QVariantMap", notify=aiStateChanged)
    def aiState(self) -> dict:  # noqa: N802
        s = self.settings.llm
        providers = [
            {"id": k, "name": PROVIDERS[k].name, "keyUrl": PROVIDERS[k].key_url,
             "needsKey": PROVIDERS[k].needs_key, "models": list(PROVIDERS[k].models)}
            for k in CLOUD_PROVIDERS
        ]
        prov_obj = PROVIDERS.get(s.provider)
        prov_label = prov_obj.name if prov_obj else s.provider
        return {
            "mode": s.mode or "local",
            "provider": s.provider,
            "model": s.model,
            "baseUrl": s.base_url,
            "useG1Credits": s.use_g1_credits,
            "apiKey": config.get_api_key(s.provider) if s.mode == "cloud" else "",
            "label": f"{prov_label} · {s.model}" if s.mode and s.model else "Configure AI",
            "configured": bool(s.mode and s.model),
            "ollamaModels": self._ollama_models,
            "ollamaStatus": self._ollama_status,
            "agyModels": self._agy_models,
            "agyStatus": self._agy_status,
            "agyUsage": self._agy_usage,
            "cloudModels": self._cloud_models,
            "providers": providers,
            "testStatus": self._ai_test_status,
            "aiBusy": self._ai_busy,
        }

    @Property("QVariantMap", notify=jobInputChanged)
    def jobInput(self) -> dict:  # noqa: N802
        return {
            "url": self._job_url,
            "advert": self._job_advert,
            "liveness": self._liveness,
            "summary": self._job_summary,
            "extraEnabled": self._extra_enabled,
            "extraSalary": self._extra_salary,
            "extraStart": self._extra_start,
            "extraNote": self._extra_note,
            "angleWhy": self._angle_why,
            "angleProblems": self._angle_problems,
            "angleApproach": self._angle_approach,
            "angleTone": self._angle_tone,
        }

    @Property("QVariantList", notify=notesChanged)
    def notesList(self) -> list:  # noqa: N802
        return self._notes

    @Property("QVariantMap", notify=evaluationChanged)
    def evaluationState(self) -> dict:  # noqa: N802
        if self.eval_report is None:
            return {"hasReport": False}
        d = self.eval_report.model_dump(mode="json")
        d["hasReport"] = True
        d["hmAudit"] = self._hm_audit
        d["deepBrief"] = self._deep_brief
        return d

    @Property("QVariantMap", notify=cvStateChanged)
    def cvState(self) -> dict:  # noqa: N802
        def _entry_list(sec: str, label_fn) -> list[dict]:
            src = getattr(self.profile, sec)
            chosen = {t.id: t for t in getattr(self.cv, sec)}
            order = [t.id for t in getattr(self.cv, sec)] + [e.id for e in src if e.id not in chosen]
            by_id = {e.id: e for e in src}
            out = []
            for eid in order:
                if eid not in by_id:
                    continue
                e = by_id[eid]
                t = chosen.get(eid)
                out.append({
                    "id": eid,
                    "label": label_fn(e),
                    "included": t is not None,
                    "title": (t.title or "") if t else "",
                    "subtitle": (t.subtitle or "") if t else "",
                    "location": (t.location or "") if t else "",
                    "bullets": list(t.bullets) if t else [b.text for b in e.bullets if b.priority <= 2],
                })
            return out

        def _item_list(sec: str, label_fn) -> list[dict]:
            src = getattr(self.profile, sec)
            chosen = {t.id: t for t in getattr(self.cv, sec)}
            order = [t.id for t in getattr(self.cv, sec)] + [x.id for x in src if x.id not in chosen]
            by_id = {x.id: x for x in src}
            out = []
            for iid in order:
                if iid not in by_id:
                    continue
                x = by_id[iid]
                t = chosen.get(iid)
                out.append({
                    "id": iid,
                    "label": label_fn(x),
                    "included": t is not None,
                    "title": (t.title or "") if t else "",
                    "subtitle": (t.subtitle or "") if t else "",
                    "text": (t.text or "") if t else "",
                    "placeholderTitle": getattr(x, "title", None) or getattr(x, "name", None) or getattr(x, "event", "") or "",
                    "placeholderSubtitle": getattr(x, "venue", None) or getattr(x, "issuer", None) or getattr(x, "location", "") or "",
                    "placeholderText": getattr(x, "role", None) or getattr(x, "description", "") or "",
                })
            return out

        resolved_contacts = (
            list(self.cv.contact_lines)
            if self.cv.contact_lines is not None
            else build_contact_lines(self.profile, self._lang)
        )
        return {
            "nameOverride": self.cv.name_override,
            "defaultName": self.profile.personal.full_name,
            "headline": self.cv.headline,
            "summaryTitle": self.cv.summary_title,
            "summary": self.cv.summary,
            "contactLines": resolved_contacts,
            "contactCustomized": self.cv.contact_lines is not None,
            "projectsTitle": self.cv.projects_title,
            "publicationsTitle": self.cv.publications_title,
            "hiddenSections": list(self.cv.hidden_sections or []),
            "experience": _entry_list("experience", lambda e: f"{e.title} — {e.employer}"),
            "projects": _entry_list("projects", lambda e: e.name),
            "education": _entry_list("education", lambda e: f"{e.degree} — {e.institution}"),
            "volunteering": _entry_list("volunteering", lambda e: f"{e.role} — {e.organisation}"),
            "skills": [{"category": s.category, "items": list(s.items)} for s in self.cv.skills],
            "languages": [{"name": l.name, "level": l.level} for l in self.cv.languages],
            "certifications": _item_list("certifications", lambda x: x.name),
            "conferences": _item_list("conferences", lambda x: x.event),
            "publications": _item_list("publications", lambda x: x.title),
            "awards": _item_list("awards", lambda x: x.title),
            "interests": list(self.cv.interests),
            "hmAudit": self._hm_audit,
        }

    @Property("QVariantMap", notify=letterStateChanged)
    def letterState(self) -> dict:  # noqa: N802
        return self.letter.model_dump(mode="json")

    @Property("QVariantMap", notify=outreachStateChanged)
    def outreachState(self) -> dict:  # noqa: N802
        return {
            "drafts": self._outreach_drafts,
            "formAnswers": self._form_answers,
            "linkedinMatches": self._linkedin_matches,
        }

    @Property("QVariantMap", notify=profileStateChanged)
    def profileState(self) -> dict:  # noqa: N802
        d = self.profile.model_dump(mode="json")
        d["dirty"] = self._profile_dirty
        d["missing"] = self.profile.missing_required()
        d["uncertainPaths"] = self._uncertain_paths
        d["missingPaths"] = self._missing_paths
        d["userImgRev"] = self._user_img_rev
        return d

    @Property("QVariantMap", notify=discoverStateChanged)
    def discoverState(self) -> dict:  # noqa: N802
        return {
            "portals": [p.model_dump(mode="json") for p in workspace_store.load_portals()],
            "inbox": [it.model_dump(mode="json") for it in workspace_store.load_inbox()],
            "funded": self._funded_list,
        }

    @Property("QVariantMap", notify=trackerStateChanged)
    def trackerState(self) -> dict:  # noqa: N802
        apps = workspace_store.load_applications()
        due = career_suite.compute_due_followups(apps, self.settings.followup_days)
        return {
            "applications": [a.model_dump(mode="json") for a in apps],
            "dueFollowups": due,
            "compareRows": evaluation.compare_offers([a for a in apps if a.score >= 3.0][:6]),
        }

    @Property("QVariantMap", notify=interviewStateChanged)
    def interviewState(self) -> dict:  # noqa: N802
        apps = workspace_store.load_applications()
        return {
            "stories": [s.model_dump(mode="json") for s in workspace_store.load_story_bank()],
            "applications": [{"id": a.id, "label": f"{a.company} — {a.role}", "status": a.status,
                              "prep": a.interview_prep_md, "studyPlan": a.study_plan_md,
                              "debriefs": a.debriefs, "redflags": a.employer_redflags}
                             for a in apps],
            "practiceHistory": self._practice_history,
            "practiceFeedback": self._practice_feedback,
        }

    @Property("QVariantMap", notify=insightsStateChanged)
    def insightsState(self) -> dict:  # noqa: N802
        apps = workspace_store.load_applications()
        reports = [self.eval_report] if self.eval_report else []
        gaps = career_suite.aggregate_skill_gaps(reports)
        return {
            "funnel": career_suite.compute_funnel_and_sankey(apps),
            "patterns": career_suite.analyze_rejection_patterns(apps),
            "calibration": career_suite.calibrate_scores(apps),
            "skillGaps": gaps,
            "digest": career_suite.generate_weekly_digest(apps),
            "upskillIdeas": self._upskill_ideas,
        }

    @Property("QVariantMap", notify=confirmStateChanged)
    def confirmState(self) -> dict:  # noqa: N802
        return self._confirm_state

    # ------------------------------------------------------- basic UI slots

    @Slot(str)
    def setWorkspace(self, ws: str) -> None:  # noqa: N802
        if ws != self._workspace:
            self._workspace = ws
            self.workspaceChanged.emit()

    @Slot(str)
    def setStudioTab(self, tab: str) -> None:  # noqa: N802
        if tab != self._studio_tab:
            self._studio_tab = tab
            self.studioTabChanged.emit()
            if tab in ("cv", "letter") and tab != self._preview_kind:
                self.setPreviewKind(tab)

    @Slot(str)
    def setPreviewKind(self, kind: str) -> None:  # noqa: N802
        if kind in ("cv", "letter") and kind != self._preview_kind:
            self._preview_kind = kind
            self.previewKindChanged.emit()
            self.schedule_render(0)

    @Slot()
    def toggleTheme(self) -> None:  # noqa: N802
        self._theme_mode = "dark" if self._theme_mode == "light" else "light"
        self.settings.theme = self._theme_mode
        config.save_settings(self.settings)
        self.themeModeChanged.emit()

    @Slot()
    def toggleSidebar(self) -> None:  # noqa: N802
        self._sidebar_collapsed = not self._sidebar_collapsed
        self.settings.sidebar_collapsed = self._sidebar_collapsed
        config.save_settings(self.settings)
        self.sidebarCollapsedChanged.emit()

    @Slot(str)
    def setCvTemplate(self, tmpl: str) -> None:  # noqa: N802
        norm = "ats_single" if tmpl in ("ats_single", "cv_ats") else "two_column"
        if norm != self._cv_template:
            self._cv_template = norm
            self.settings.cv_template = norm
            config.save_settings(self.settings)
            self.cvTemplateChanged.emit()
            self.schedule_render(0)

    @Slot(bool)
    def setIncludePhoto(self, on: bool) -> None:  # noqa: N802
        if on != self._include_photo:
            self._include_photo = on
            self.settings.include_photo = on
            config.save_settings(self.settings)
            self.includePhotoChanged.emit()
            self.schedule_render(0)

    @Slot(str)
    def setMarketPreset(self, preset: str) -> None:  # noqa: N802
        if preset in ("dach", "international") and preset != self._market_preset:
            self._market_preset = preset
            self.settings.market_preset = preset
            if preset == "international":
                self._include_photo = False
                self.settings.include_photo = False
                self.includePhotoChanged.emit()
            config.save_settings(self.settings)
            self.marketPresetChanged.emit()
            self.schedule_render(0)

    @Slot(str)
    def setLanguage(self, lang: str) -> None:  # noqa: N802
        if lang in ("en", "de") and lang != self._lang:
            self._lang = lang
            self.settings.language = lang
            config.save_settings(self.settings)
            if not self.letter_generated:
                self.letter = placeholder_letter(self.profile, lang)
                self.letterStateChanged.emit()
            if not self.cv_generated:
                self.cv = default_cv_content(self.profile, lang)
                self.cvStateChanged.emit()
            if self.cv_generated or self.letter_generated:
                self._add_note("info", f"Language changed — click Generate to rewrite in {'German' if lang == 'de' else 'English'}.")
            self.languageChanged.emit()
            self.schedule_render(0)

    @Slot(float)
    def setZoomFactor(self, z: float) -> None:  # noqa: N802
        z = max(0.5, min(2.0, round(z, 2)))
        if z != self._zoom_factor:
            self._zoom_factor = z
            self.zoomFactorChanged.emit()

    @Slot(str)
    def openSheet(self, name: str) -> None:  # noqa: N802
        self._active_sheet = name
        self.activeSheetChanged.emit()
        if name in ("ai_settings", "onboarding"):
            self.refreshOllama()
            self.refreshAntigravity()

    @Slot()
    def closeSheet(self) -> None:  # noqa: N802
        self._active_sheet = ""
        self.activeSheetChanged.emit()

    # ------------------------------------------------------------ utilities

    def _sync_user_images(self) -> None:
        self.user_img_provider.set_path("photo", self.profile.personal.photo)
        self.user_img_provider.set_path("signature", self.profile.letter.signature)
        self._user_img_rev += 1

    def _set_busy(self, on: bool, msg: str = "") -> None:
        self._busy = on
        self._status_text = msg
        self.busyChanged.emit()
        self.statusTextChanged.emit()

    def _add_note(self, kind: str, text: str) -> None:
        self._notes.append({"kind": kind, "text": text})
        self.notesChanged.emit()

    def _client(self) -> LLMClient | None:
        if not self.settings.llm.mode:
            return None
        return LLMClient(self.settings.llm)

    def _safe_client(self) -> LLMClient | None:
        try:
            return self._client()
        except LLMError:
            return None

    @Slot(str)
    def copyToClipboard(self, text: str) -> None:  # noqa: N802
        cb = QGuiApplication.clipboard()
        if cb:
            cb.setText(text)
            self.toastRequested.emit("ok", "Copied to clipboard", "")

    @Slot(str)
    def openExternalUrl(self, url: str) -> None:  # noqa: N802
        if url:
            QDesktopServices.openUrl(QUrl(url))

    @Slot()
    def openDataFolder(self) -> None:  # noqa: N802
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(profile_store.profile_path().parent)))

    # ------------------------------------------------------------ rendering

    def schedule_render(self, delay_ms: int = 400) -> None:
        self._render_timer.start(delay_ms)

    def _render_now(self) -> None:
        self._render_gen += 1
        gen = self._render_gen
        show_letter = self._preview_kind == "letter"
        cv_tmpl = "cv_ats" if self._cv_template == "ats_single" else "cv"
        profile, cv, letter, lang = self.profile, self.cv, self.letter, self._lang
        date_str = i18n.fmt_letter_date(lang)
        include_photo = self._include_photo
        keywords = self.eval_report.keywords if self.eval_report else []
        role = self.eval_report.role if self.eval_report else ""
        renderer = self.renderer
        self._rendering = True
        self.renderingChanged.emit()

        def job(progress, cancel):
            wb = Workbench(renderer, profile, lang, template=cv_tmpl, include_photo=include_photo)
            cv_data = wb.cv_data(cv)
            l_data = wb.letter_data(letter, cv.headline, date_str)
            cv_rep = renderer.measure(cv_tmpl, cv_data)
            l_rep = renderer.measure("letter", l_data)
            pngs = renderer.png("letter", l_data, ppi=180) if show_letter else renderer.png(cv_tmpl, cv_data, ppi=180)
            cv_pdf = renderer.pdf(cv_tmpl, cv_data)
            ats_rep = ats.verify_ats_pdf(cv_pdf, profile, cv, lang=lang, template=cv_tmpl,
                                         keywords=keywords, role=role)
            return cv_rep, l_rep, pngs, ats_rep, ("letter" if show_letter else cv_tmpl)

        def done(out):
            if gen != self._render_gen:
                return
            self._rendering = False
            self.renderingChanged.emit()
            self.cv_rep, self.letter_rep, pngs, self.ats_report, img_kind = out
            self._preview_pages = self.preview_provider.set_pages(img_kind, pngs)
            self._preview_rev += 1
            self.previewChanged.emit()
            self.atsSummaryChanged.emit()

        def err(msg, tb):
            if gen != self._render_gen:
                return
            self._rendering = False
            self.renderingChanged.emit()
            self._status_text = f"Render error: {msg.splitlines()[0][:200]}"
            self.statusTextChanged.emit()

        self._render_task = workers.start(job, done, err)

    # --------------------------------------------------------- job input & AI

    @Slot("QVariantMap")
    def updateJobInput(self, patch: dict) -> None:  # noqa: N802
        if "url" in patch:
            self._job_url = str(patch["url"])
        if "advert" in patch:
            new_ad = str(patch["advert"])
            if new_ad != self._job_advert:
                self._job_advert = new_ad
                self._cached_parsed_ad = None
        if "extraEnabled" in patch:
            self._extra_enabled = bool(patch["extraEnabled"])
        if "extraSalary" in patch:
            self._extra_salary = str(patch["extraSalary"])
        if "extraStart" in patch:
            self._extra_start = str(patch["extraStart"])
        if "extraNote" in patch:
            self._extra_note = str(patch["extraNote"])
        if "angleWhy" in patch:
            self._angle_why = str(patch["angleWhy"])
        if "angleProblems" in patch:
            self._angle_problems = str(patch["angleProblems"])
        if "angleApproach" in patch:
            self._angle_approach = str(patch["angleApproach"])
        if "angleTone" in patch:
            self._angle_tone = str(patch["angleTone"])
        self.jobInputChanged.emit()

    @staticmethod
    def _build_summary_dict(ad: ParsedAd, jd_text: str, source: str, summarizing: bool = False) -> dict:
        words = len((jd_text or "").split())
        return {
            "hasSummary": True,
            "source": source,
            "summarizing": summarizing,
            "company": ad.company,
            "role": ad.role,
            "location": ad.location,
            "workMode": ad.work_mode,
            "language": (ad.language or "").upper(),
            "salaryHint": ad.salary_hint,
            "summary": ad.summary or ad.about_company,
            "aboutCompany": ad.about_company,
            "requirements": list(ad.requirements[:6]),
            "keywords": list(ad.keywords[:12]),
            "wordCount": words,
        }

    def _run_ai_summary(self, ad_text: str) -> None:
        client = self._safe_client()
        if client is None or len(ad_text.strip()) < 60:
            return
        ad_hash = radar.jd_content_hash(ad_text)
        if self._job_summary.get("hasSummary"):
            self._job_summary = {**self._job_summary, "summarizing": True}
            self.jobInputChanged.emit()
        profile, renderer, lang = self.profile, self.renderer, self._lang

        def job(progress, cancel):
            pl = Pipeline(client, profile, renderer, lang, progress=progress, cancel=cancel)
            return pl.parse_ad(ad_text)

        def done(parsed: ParsedAd):
            if radar.jd_content_hash(self._job_advert) != ad_hash:
                return
            self._cached_parsed_ad = (ad_hash, parsed)
            self._job_summary = self._build_summary_dict(parsed, ad_text, "ai", summarizing=False)
            if parsed.language in ("en", "de") and not (self.cv_generated or self.letter_generated):
                self.setLanguage(parsed.language)
            self.jobInputChanged.emit()

        def err(msg, tb):
            if self._job_summary.get("hasSummary"):
                self._job_summary = {**self._job_summary, "summarizing": False}
                self.jobInputChanged.emit()

        self._task = workers.start(job, done, err)

    @Slot()
    def summarizeCurrentAdvert(self) -> None:  # noqa: N802
        ad = self._job_advert.strip()
        if ad.startswith(("http://", "https://")) and "\n" not in ad:
            self.fetchJobUrl(ad)
            return
        if len(ad) < 60:
            self.toastRequested.emit("warn", "Job advert too short", "Paste the complete job advert first.")
            return
        heur = scanner.summarize_job_heuristic(ad)
        self._job_summary = self._build_summary_dict(heur, ad, "heuristic", summarizing=self._safe_client() is not None)
        self.jobInputChanged.emit()
        self._run_ai_summary(ad)

    @Slot(str)
    def fetchJobUrl(self, url: str = "") -> None:  # noqa: N802
        u = url.strip()
        if not u:
            ad_trim = self._job_advert.strip()
            if ad_trim.startswith(("http://", "https://")) and "\n" not in ad_trim:
                u = ad_trim
            else:
                self.summarizeCurrentAdvert()
                return
        self._job_url = u
        self._set_busy(True, "Checking job URL & extracting JD…")

        def job(progress, cancel):
            res = scanner.fetch_and_check_url(u)
            heur = scanner.summarize_job_heuristic(res.jd_text, res.title, res.meta) if res.jd_text else None
            return res, heur

        def done(out):
            res, heur = out
            self._set_busy(False, f"URL {res.status}: {res.reason}")
            self._liveness = {"status": res.status, "reason": res.reason, "postedAt": res.posted_at}
            if res.jd_text and res.status != "closed":
                self._job_advert = res.jd_text
                self._cached_parsed_ad = None
            if heur is not None and res.status != "closed":
                self._job_summary = self._build_summary_dict(
                    heur, res.jd_text, "heuristic", summarizing=self._safe_client() is not None
                )
            self.jobInputChanged.emit()
            if res.status == "closed":
                self.toastRequested.emit("warn", "Posting appears closed", res.reason)
            elif res.status == "active":
                self.toastRequested.emit("ok", "Job description loaded", res.title[:80])
                self._run_ai_summary(res.jd_text)
            else:
                self.toastRequested.emit("info", "Could not confirm liveness", "Paste the JD text if needed.")
                if res.jd_text and len(res.jd_text) >= 60:
                    self._run_ai_summary(res.jd_text)

        def err(msg, tb):
            self._set_busy(False, "")
            self.toastRequested.emit("error", "URL fetch failed", msg.splitlines()[0][:160])

        self._task = workers.start(job, done, err)

    @Slot()
    def evaluateJob(self) -> None:  # noqa: N802
        ad = self._job_advert.strip()
        if len(ad) < 60:
            self.toastRequested.emit("warn", "Job advert missing", "Paste a job advert or fetch a job URL first.")
            return
        try:
            client = self._client()
            if client is None:
                raise LLMError("AI is not configured.")
        except LLMError as e:
            self.toastRequested.emit("warn", "AI not configured", str(e))
            self.openSheet("ai_settings")
            return

        self._notes = []
        self.notesChanged.emit()
        self._add_note("info", f"Evaluating with {client.label}")
        self._set_busy(True, "Running Two-Pass A–H Evaluation…")
        profile, lang, url = self.profile, self._lang, self._job_url
        existing = workspace_store.load_applications()

        def job(progress, cancel):
            ev = evaluation.Evaluator(client, profile, lang, progress=progress, cancel=cancel)
            rep = ev.evaluate(ad, url=url, existing_apps=existing)
            # Persist report + tracker row + verified stories
            records = workspace_store.load_applications()
            rep.report_num = workspace_store.next_record_number(records)
            md = markdown_export.evaluation_to_markdown(rep)
            rep_path, _ = workspace_store.save_evaluation_artifacts(rep, md)
            app_rec = ApplicationRecord(
                number=rep.report_num,
                company=rep.company or "Unknown",
                via_agency=rep.via_agency,
                role=rep.role or "Role",
                archetype=rep.archetype,
                company_type=rep.comp.company_type,
                url=url,
                score=rep.global_score,
                decision=rep.decision,
                status="evaluated",
                report_id=rep.id,
                report_path=str(rep_path),
                posted_date=rep.posted_label,
                archived_jd=ad,
            )
            saved_app, _ = workspace_store.upsert_application(app_rec)
            added_stories = workspace_store.append_stories(rep.stories)
            return rep, saved_app, added_stories

        def done(out):
            rep, saved_app, added_stories = out
            self.eval_report = rep
            self.current_app_id = saved_app.id
            self._set_busy(False, f"Evaluated: {rep.global_score:.1f}/5 — {rep.decision}")
            self._add_note("ok", f"Score {rep.global_score:.1f}/5 · {rep.decision} · {rep.legitimacy_tier}")
            if added_stories:
                self._add_note("info", f"Added {added_stories} STAR+R stories to Story Bank")
            self._studio_tab = "evaluate"
            self.studioTabChanged.emit()
            self.evaluationChanged.emit()
            self.trackerStateChanged.emit()
            self.interviewStateChanged.emit()
            self.insightsStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error, self._on_progress)

    @Slot()
    def generateFullKit(self) -> None:  # noqa: N802
        ad = self._job_advert.strip()
        if len(ad) < 80:
            self.toastRequested.emit("warn", "Job advert missing", "Please paste the complete job advert first.")
            return
        missing = self.profile.missing_required()
        if missing:
            self.toastRequested.emit("warn", "Profile incomplete", f"Missing: {', '.join(missing[:3])}")
            self.setWorkspace("profile")
            return
        try:
            client = self._client()
            if client is None:
                raise LLMError("AI is not configured.")
        except LLMError as e:
            self.toastRequested.emit("warn", "AI not ready", str(e))
            self.openSheet("ai_settings")
            return

        extras = {}
        if self._extra_enabled:
            extras = {
                "salary expectation": self._extra_salary.strip(),
                "earliest start / notice period": self._extra_start.strip(),
                "note": self._extra_note.strip(),
            }
        if self.profile.letter.relocation:
            extras["relocation"] = self.profile.letter.relocation

        profile, renderer, lang = self.profile, self.renderer, self._lang
        date_str = i18n.fmt_letter_date(lang)
        ad_hash = radar.jd_content_hash(ad)
        cached = self._cached_parsed_ad[1] if (self._cached_parsed_ad and self._cached_parsed_ad[0] == ad_hash) else None
        self._notes = []
        self._add_note("info", f"Using {client.label}")
        self._set_busy(True, "Generating tailored CV & Cover Letter…")

        def job(progress, cancel):
            pl = Pipeline(client, profile, renderer, lang, progress=progress, cancel=cancel)
            return pl.run(ad, extras, date_str, parsed_ad=cached)

        def done(res: Result):
            self.cv, self.letter = res.cv, res.letter
            self.cv_generated = self.letter_generated = True
            self._set_busy(False, "Done — review and edit, then export.")
            if res.ad.company:
                self._add_note("ok", f"Job: {res.ad.role or '?'} at {res.ad.company}")
            for n in res.notes:
                kind = "warn" if n.startswith(("Please verify", "Removed skill")) else "cut"
                self._add_note(kind, n)
            self._add_note("ok" if res.cv_report.ok and res.letter_report.ok else "warn",
                           f"CV: {res.cv_report.describe()} · Letter: {res.letter_report.describe()}")
            if res.ad.company:
                workspace_store.upsert_application(ApplicationRecord(
                    id=self.current_app_id or "",
                    company=res.ad.company,
                    role=res.ad.role or self.cv.headline,
                    url=self._job_url,
                    pdf_generated=True,
                    archived_jd=ad,
                ))
            self._studio_tab = "cv"
            self.studioTabChanged.emit()
            self.cvStateChanged.emit()
            self.letterStateChanged.emit()
            self.trackerStateChanged.emit()
            self.schedule_render(0)

        self._task = workers.start(job, done, self._on_task_error, self._on_progress)

    @Slot()
    def fitCurrent(self) -> None:  # noqa: N802
        letter_tab = self._preview_kind == "letter"
        try:
            client = self._client()
        except LLMError:
            client = None
        profile, renderer, lang = self.profile, self.renderer, self._lang
        date_str = i18n.fmt_letter_date(lang)
        cv, letter = self.cv, self.letter
        self._set_busy(True, "Fitting to one page…")

        def job(progress, cancel):
            pl = Pipeline(client, profile, renderer, lang, progress=progress, cancel=cancel)
            if letter_tab:
                return ("letter",) + pl.fit_letter(letter, cv.headline, date_str, use_ai=client is not None)
            return ("cv",) + pl.fit_cv(cv, use_ai=client is not None)

        def done(out):
            kind, content, rep, notes = out
            self._set_busy(False, rep.describe())
            if kind == "letter":
                self.letter = content
                self.letterStateChanged.emit()
            else:
                self.cv = content
                self.cvStateChanged.emit()
            for n in notes:
                self._add_note("cut", n)
            if not notes:
                self._add_note("ok" if rep.ok else "warn", f"{'Letter' if kind == 'letter' else 'CV'}: {rep.describe()}")
            self.schedule_render(0)

        self._task = workers.start(job, done, self._on_task_error, self._on_progress)

    @Slot()
    def cancelTask(self) -> None:  # noqa: N802
        if self._task:
            self._task.cancel.set()
        self._set_busy(False, "Cancelling…")

    def _on_progress(self, msg: str) -> None:
        self._status_text = msg
        self.statusTextChanged.emit()

    def _on_task_error(self, msg: str, tb: str) -> None:
        self._set_busy(False, "")
        if msg == "cancelled":
            self._status_text = "Cancelled."
            self.statusTextChanged.emit()
            return
        self._add_note("warn", msg)
        self.toastRequested.emit("error", "Action failed", msg.splitlines()[0][:180])

    # ---------------------------------------------------- CV & Letter edits

    @Slot("QVariantMap")
    def updateCvFromQml(self, patch: dict) -> None:  # noqa: N802
        c = self.cv.model_copy(deep=True)
        if "nameOverride" in patch:
            c.name_override = str(patch["nameOverride"]).strip()
        if "headline" in patch:
            c.headline = str(patch["headline"]).strip()
        if "summaryTitle" in patch:
            c.summary_title = str(patch["summaryTitle"]).strip()
        if "summary" in patch:
            c.summary = str(patch["summary"]).strip()
        if "contactLines" in patch:
            raw_cl = patch["contactLines"]
            c.contact_lines = None if raw_cl is None else [str(x).strip() for x in raw_cl]
        if "projectsTitle" in patch:
            c.projects_title = str(patch["projectsTitle"]).strip()
        if "publicationsTitle" in patch:
            c.publications_title = str(patch["publicationsTitle"]).strip()
        if "hiddenSections" in patch:
            c.hidden_sections = [str(x).strip() for x in (patch["hiddenSections"] or []) if str(x).strip()]
        for sec in ("experience", "projects", "education", "volunteering"):
            if sec in patch:
                rows = []
                for r in patch[sec]:
                    if r.get("included"):
                        rows.append(TEntry(
                            id=r["id"],
                            title=str(r.get("title") or "").strip() or None,
                            subtitle=str(r.get("subtitle") or "").strip() or None,
                            location=str(r.get("location") or "").strip() or None,
                            bullets=[str(b).strip() for b in (r.get("bullets") or []) if str(b).strip()],
                        ))
                setattr(c, sec, rows)
        for sec in ("certifications", "conferences", "publications", "awards"):
            if sec in patch:
                rows = []
                for r in patch[sec]:
                    if r.get("included"):
                        rows.append(TItem(
                            id=r["id"],
                            title=str(r.get("title") or "").strip() or None,
                            subtitle=str(r.get("subtitle") or "").strip() or None,
                            text=str(r.get("text") or "").strip() or None,
                        ))
                setattr(c, sec, rows)
        if "skills" in patch:
            c.skills = [
                {"category": str(s.get("category") or "").strip(),
                 "items": [str(x).strip() for x in (s.get("items") or []) if str(x).strip()]}
                for s in patch["skills"] if str(s.get("category") or "").strip()
            ]
        if "languages" in patch:
            c.languages = [
                {"name": str(l.get("name") or "").strip(), "level": str(l.get("level") or "").strip()}
                for l in patch["languages"] if str(l.get("name") or "").strip()
            ]
        if "interests" in patch:
            c.interests = [str(x).strip() for x in patch["interests"] if str(x).strip()]
        self.cv = CvContent.model_validate(c.model_dump())
        self.cvStateChanged.emit()
        self.schedule_render()

    @Slot()
    def resetCvContactLines(self) -> None:  # noqa: N802
        self.cv.contact_lines = None
        self.cvStateChanged.emit()
        self.schedule_render(0)

    @Slot()
    def syncSummaryToProfile(self) -> None:  # noqa: N802
        self.profile.summary = self.cv.summary.strip()
        self._profile_dirty = False
        profile_store.save(self.profile)
        self.profileStateChanged.emit()
        self.toastRequested.emit("ok", "Saved to Master Profile", "About Me / Profile summary updated.")

    @Slot(str, str, str, str, bool)
    def rewriteField(self, request_id: str, field_label: str, current_text: str, instruction: str, multiline: bool = True) -> None:  # noqa: N802
        client = self._safe_client()
        if client is None:
            self.fieldRewriteFinished.emit(request_id, "", "AI is not configured. Open Settings → AI.")
            return
        if self._field_ai_task is not None and getattr(self._field_ai_task, "cancel", None) is not None:
            self._field_ai_task.cancel.set()
        profile, ad_text, lang = self.profile, self._job_advert, self._lang

        def job(p, c):
            return outreach.rewrite_field(client, profile, ad_text, field_label, current_text, instruction, lang, multiline=multiline)

        def done(rewritten: str):
            self._field_ai_task = None
            self.fieldRewriteFinished.emit(request_id, rewritten, "")

        def err(msg, tb):
            self._field_ai_task = None
            if msg == "cancelled":
                self.fieldRewriteFinished.emit(request_id, "", "Cancelled.")
                return
            self.fieldRewriteFinished.emit(request_id, "", msg.splitlines()[0][:180])

        self._field_ai_task = workers.start(job, done, err)

    @Slot()
    def cancelFieldRewrite(self) -> None:  # noqa: N802
        if self._field_ai_task is not None and getattr(self._field_ai_task, "cancel", None) is not None:
            self._field_ai_task.cancel.set()
        self._field_ai_task = None

    @Slot(str)
    def revertReframedTitle(self, entry_id: str) -> None:  # noqa: N802
        by_id = {e.id: e for e in self.profile.experience}
        src = by_id.get(entry_id)
        if not src:
            return
        for t in self.cv.experience:
            if t.id == entry_id:
                t.title = src.title
        self.cvStateChanged.emit()
        self.schedule_render(0)

    @Slot(str, str, str)
    def rewriteCvSummary(self, instruction: str, current_text: str, section_label: str) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        self._set_busy(True, f"Rewriting {section_label}…")
        profile, lang = self.profile, self._lang

        def job(p, c):
            return outreach.rewrite_section(client, profile, section_label, current_text, instruction, lang)

        def done(rewritten: str):
            self._set_busy(False, "")
            if section_label == "Summary":
                self.cv.summary = rewritten
                self.cvStateChanged.emit()
                self.schedule_render(0)
            self.toastRequested.emit("ok", f"{section_label} rewritten", "")

        self._task = workers.start(job, done, self._on_task_error)

    @Slot()
    def runHmAudit(self) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        self._set_busy(True, "Running 6-second Hiring Manager audit…")
        cv, ad, lang = self.cv, self._job_advert, self._lang

        def job(p, c):
            return outreach.hiring_manager_audit(client, cv, ad, lang)

        def done(audit: dict):
            self._set_busy(False, "")
            self._hm_audit = audit
            self.cvStateChanged.emit()
            self.evaluationChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot()
    def runDeepBrief(self) -> None:  # noqa: N802
        client = self._client()
        if not client or not self.eval_report:
            return
        self._set_busy(True, "Generating deep company brief…")
        comp, role, ad = self.eval_report.company, self.eval_report.role, self._job_advert

        def job(p, c):
            ev = evaluation.Evaluator(client, self.profile, self._lang)
            return ev.deep_company_brief(comp, role, ad)

        def done(brief: dict):
            self._set_busy(False, "")
            self._deep_brief = brief
            self.evaluationChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot("QVariantMap")
    def updateLetterFromQml(self, patch: dict) -> None:  # noqa: N802
        d = self.letter.model_dump(mode="json")
        for k in ("company", "recipient_lines", "address_lines", "title", "opening",
                  "sections", "closing_paragraph", "closing", "enclosures"):
            if k in patch:
                d[k] = patch[k]
        self.letter = LetterContent.model_validate(d)
        self.letterStateChanged.emit()
        self.schedule_render()

    @Slot("QVariantMap")
    def updateOutreachFromQml(self, patch: dict) -> None:  # noqa: N802
        if "drafts" in patch and isinstance(patch["drafts"], dict):
            self._outreach_drafts = {**self._outreach_drafts, **patch["drafts"]}
        if "formAnswers" in patch and isinstance(patch["formAnswers"], list):
            self._form_answers = list(patch["formAnswers"])
        self.outreachStateChanged.emit()

    # ---------------------------------------------------- Outreach & Apply Kit

    @Slot()
    def generateOutreachKit(self) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        comp = self.eval_report.company if self.eval_report else (self.letter.company or "Company")
        role = self.eval_report.role if self.eval_report else (self.cv.headline or "Role")
        ad, profile, lang = self._job_advert, self.profile, self._lang
        self._set_busy(True, "Drafting email, LinkedIn notes & pitches…")

        def job(p, c):
            return outreach.draft_outreach_kit(client, profile, comp, role, ad, lang)

        def done(drafts):
            self._set_busy(False, "")
            self._outreach_drafts = drafts.model_dump(mode="json")
            self.outreachStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str)
    def generateFormAnswers(self, questions_text: str) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        qs = [q.strip() for q in questions_text.splitlines() if q.strip()]
        if not qs:
            return
        comp = self.eval_report.company if self.eval_report else (self.letter.company or "Company")
        role = self.eval_report.role if self.eval_report else (self.cv.headline or "Role")
        self._set_busy(True, "Drafting factual application answers…")
        ad, profile, lang = self._job_advert, self.profile, self._lang

        def job(p, c):
            return outreach.draft_form_answers(client, profile, comp, role, ad, qs, lang)

        def done(ans: list[dict]):
            self._set_busy(False, "")
            self._form_answers = ans
            self.outreachStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot()
    def matchLinkedinCsv(self) -> None:  # noqa: N802
        path, _ = QFileDialog.getOpenFileName(None, "Select LinkedIn Connections.csv", str(Path.home()), "CSV (*.csv)")
        if not path:
            return
        comp = self.eval_report.company if self.eval_report else (self.letter.company or "")
        self._linkedin_matches = outreach.match_linkedin_connections_csv(Path(path), comp)
        self.outreachStateChanged.emit()
        self.toastRequested.emit("info", f"Found {len(self._linkedin_matches)} connection(s)", comp or "CSV scanned")

    # ---------------------------------------------------- Profile management

    @Slot("QVariantMap")
    def stageProfile(self, data: dict) -> None:  # noqa: N802
        try:
            clean = {k: v for k, v in data.items() if k not in ("dirty", "missing", "uncertainPaths", "missingPaths", "userImgRev")}
            self.profile = Profile.model_validate(clean)
            self._profile_dirty = True
            self._sync_user_images()
            self.profileStateChanged.emit()
        except Exception as e:  # noqa: BLE001
            self.toastRequested.emit("error", "Invalid profile field", str(e))

    @Slot(result=bool)
    def saveProfile(self) -> bool:  # noqa: N802
        profile_store.save(self.profile)
        self._profile_dirty = False
        missing = self.validateProfile()
        if not self.cv_generated:
            self.cv = default_cv_content(self.profile, self._lang)
        self.cvStateChanged.emit()
        self.profileStateChanged.emit()
        self.schedule_render(0)
        if missing:
            self.toastRequested.emit("warn", "Profile saved with missing fields", "; ".join(missing[:3]))
        else:
            self.toastRequested.emit("ok", "Profile saved", "")
        return True

    @Slot(result="QVariantList")
    def validateProfile(self) -> list:  # noqa: N802
        missing = self.profile.missing_required()
        mp: dict[str, str] = {}
        for attr in ("first_name", "last_name", "headline", "email", "city"):
            if not getattr(self.profile.personal, attr).strip():
                mp[f"personal.{attr}"] = "missing"
        self._missing_paths = mp
        self.profileStateChanged.emit()
        return missing

    @Slot(str)
    def chooseProfileImage(self, stem: str) -> None:  # noqa: N802
        path, _ = QFileDialog.getOpenFileName(None, "Choose image", str(Path.home()), "Images (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        stored = profile_store.import_image(path, stem)
        if stem == "photo":
            self.profile.personal.photo = stored
        else:
            self.profile.letter.signature = stored
        self._profile_dirty = True
        self._sync_user_images()
        self.profileStateChanged.emit()

    @Slot(str)
    def clearProfileImage(self, stem: str) -> None:  # noqa: N802
        if stem == "photo":
            self.profile.personal.photo = ""
        else:
            self.profile.letter.signature = ""
        self._profile_dirty = True
        self._sync_user_images()
        self.profileStateChanged.emit()

    @Slot()
    def loadSampleProfile(self) -> None:  # noqa: N802
        self.profile = profile_store.load_sample()
        self._profile_dirty = True
        self._sync_user_images()
        self.cv = default_cv_content(self.profile, self._lang)
        self.profileStateChanged.emit()
        self.cvStateChanged.emit()
        self.schedule_render(0)

    @Slot()
    def importProfilePdf(self) -> None:  # noqa: N802
        path, _ = QFileDialog.getOpenFileName(None, "Import CV", str(Path.home()), "CV (*.pdf *.txt *.md *.typ)")
        if not path:
            return
        client = self._client()
        if client is None:
            self.toastRequested.emit("warn", "AI not ready", "Configure AI settings first.")
            self.openSheet("ai_settings")
            return
        self._pending_import_path = path
        if self.profile.experience or self.profile.personal.first_name:
            self._confirm_state = {
                "title": "Import CV into Profile",
                "message": "Replace your current profile or merge only new entries?",
                "primaryLabel": "Merge new entries",
                "secondaryLabel": "Replace profile",
                "actionId": "import_pdf",
            }
            self.confirmStateChanged.emit()
            self.openSheet("confirm")
        else:
            self._run_import_pdf(path, replace=True)

    @Slot(bool)
    def confirmChoice(self, primary: bool) -> None:  # noqa: N802
        action = self._confirm_state.get("actionId")
        self.closeSheet()
        if action == "import_pdf" and self._pending_import_path:
            self._run_import_pdf(self._pending_import_path, replace=not primary)

    def _run_import_pdf(self, path: str, replace: bool) -> None:
        client = self._client()
        if not client:
            return
        self._set_busy(True, "Importing CV with AI…")

        def job(progress, cancel):
            text = importer.pdf_text(path) if path.lower().endswith(".pdf") else Path(path).read_text()
            return importer.profile_from_text(client, text, cancel)

        def done(out):
            new, uncertain = out
            self._set_busy(False, "Imported — review highlighted fields and Save profile.")
            merged = new if replace else importer.merge(self.profile, new)
            if replace:
                merged.personal.photo = merged.personal.photo or self.profile.personal.photo
                merged.letter = self.profile.letter
            self.profile = merged
            self._profile_dirty = True
            self._uncertain_paths = {p: "uncertain" for p in uncertain} if replace else {}
            self._sync_user_images()
            self.profileStateChanged.emit()
            self.setWorkspace("profile")
            self.toastRequested.emit("ok", "CV imported", "Review fields and click Save Profile.")

        self._task = workers.start(job, done, self._on_task_error, self._on_progress)

    @Slot()
    def extractVoiceDna(self) -> None:  # noqa: N802
        client = self._client()
        if not client or not self.profile.letter.samples:
            self.toastRequested.emit("warn", "Add sample letters first", "Paste sample cover letters in Profile.")
            return
        self._set_busy(True, "Analyzing Voice DNA…")
        samples = list(self.profile.letter.samples)

        def job(p, c):
            return career_suite.extract_voice_dna(client, samples)

        def done(res: dict):
            self._set_busy(False, "")
            self.profile.voice_dna.tone_notes = str(res.get("tone_notes") or "")
            self.profile.voice_dna.banned_phrases = [str(x) for x in (res.get("banned_phrases") or [])]
            self._profile_dirty = True
            self.profileStateChanged.emit()
            self.toastRequested.emit("ok", "Voice DNA extracted", "")

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str)
    def addHouseRule(self, rule: str) -> None:  # noqa: N802
        r = rule.strip()
        if r and r not in self.profile.voice_dna.house_rules:
            self.profile.voice_dna.house_rules.append(r)
            self._profile_dirty = True
            self.profileStateChanged.emit()

    @Slot(int)
    def removeHouseRule(self, idx: int) -> None:  # noqa: N802
        if 0 <= idx < len(self.profile.voice_dna.house_rules):
            self.profile.voice_dna.house_rules.pop(idx)
            self._profile_dirty = True
            self.profileStateChanged.emit()

    @Slot()
    def exportBackupZip(self) -> None:  # noqa: N802
        path, _ = QFileDialog.getSaveFileName(None, "Export Workspace Backup", str(Path.home() / "cv_maker_backup.zip"), "Zip (*.zip)")
        if path:
            workspace_store.export_backup_zip(Path(path))
            self.toastRequested.emit("ok", "Backup exported", path)

    @Slot()
    def importBackupZip(self) -> None:  # noqa: N802
        path, _ = QFileDialog.getOpenFileName(None, "Restore Workspace Backup", str(Path.home()), "Zip (*.zip)")
        if path:
            restored = workspace_store.import_backup_zip(Path(path))
            if profile_store.exists():
                self.profile = profile_store.load()
            self.profileStateChanged.emit()
            self.discoverStateChanged.emit()
            self.trackerStateChanged.emit()
            self.interviewStateChanged.emit()
            self.insightsStateChanged.emit()
            self.toastRequested.emit("ok", f"Restored {len(restored)} files", "")

    # ---------------------------------------------------- Discover & Portals

    @Slot()
    def scanAllPortals(self) -> None:  # noqa: N802
        portals = [p for p in workspace_store.load_portals() if p.enabled]
        self._set_busy(True, f"Scanning {len(portals)} company boards…")

        def job(progress, cancel):
            found: list[InboxItem] = []
            for p in portals:
                if cancel.is_set():
                    break
                progress(f"Scanning {p.company} ({p.ats})…")
                try:
                    found.extend(scanner.scan_portal(p))
                except Exception:
                    continue
            added = workspace_store.add_inbox_items(found)
            return len(found), added

        def done(res):
            total, added = res
            self._set_busy(False, f"Found {total} postings ({added} new added to Inbox).")
            self.discoverStateChanged.emit()
            self.toastRequested.emit("ok", f"Added {added} new roles", f"Scanned {total} total postings")

        self._task = workers.start(job, done, self._on_task_error, self._on_progress)

    @Slot(str)
    def discoverBoard(self, company: str) -> None:  # noqa: N802
        if not company.strip():
            return
        self._set_busy(True, f"Probing ATS boards for {company}…")

        def job(p, c):
            return scanner.discover_company_board(company)

        def done(portal):
            self._set_busy(False, "")
            if portal is None:
                self.toastRequested.emit("warn", "No public board found", f"Could not auto-detect {company}")
                return
            portals = workspace_store.load_portals()
            portals.append(portal)
            workspace_store.save_portals(portals)
            self.discoverStateChanged.emit()
            self.toastRequested.emit("ok", f"Added {portal.company}", f"{portal.ats} ({portal.board_token})")

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str, str, str, str)
    def addPortal(self, company: str, ats_kind: str, token: str, url: str = "") -> None:  # noqa: N802
        if not company.strip():
            return
        portals = workspace_store.load_portals()
        portals.append(PortalSource(company=company.strip(), ats=ats_kind, board_token=token.strip(), url=url.strip()))  # type: ignore[arg-type]
        workspace_store.save_portals(portals)
        self.discoverStateChanged.emit()

    @Slot(str)
    def removePortal(self, portal_id: str) -> None:  # noqa: N802
        portals = [p for p in workspace_store.load_portals() if p.id != portal_id]
        workspace_store.save_portals(portals)
        self.discoverStateChanged.emit()

    @Slot(str)
    def importLinkedinAlert(self, raw_email: str) -> None:  # noqa: N802
        items = scanner.parse_linkedin_alert(raw_email)
        added = workspace_store.add_inbox_items(items)
        self.discoverStateChanged.emit()
        self.toastRequested.emit("ok" if added else "info", f"Imported {added} LinkedIn job(s)", "")

    @Slot()
    def loadFundedStartups(self) -> None:  # noqa: N802
        self._set_busy(True, "Fetching funded companies feed…")

        def job(p, c):
            return scanner.fetch_funded_companies_rss()

        def done(items: list[dict]):
            self._set_busy(False, "")
            self._funded_list = items
            self.discoverStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str)
    def triageInboxItem(self, item_id: str) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        items = workspace_store.load_inbox()
        target = next((it for it in items if it.id == item_id), None)
        if not target:
            return
        self._set_busy(True, f"Triaging {target.role}…")
        profile = self.profile

        def job(p, c):
            ev = evaluation.Evaluator(client, profile)
            return ev.fast_triage(target.role, target.company, target.jd_text or target.role)

        def done(res):
            score, reason = res
            self._set_busy(False, "")
            for it in items:
                if it.id == item_id:
                    it.triage_score = score
                    it.triage_reason = reason
            workspace_store.save_inbox(items)
            self.discoverStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str)
    def openInboxInStudio(self, item_id: str) -> None:  # noqa: N802
        items = workspace_store.load_inbox()
        target = next((it for it in items if it.id == item_id), None)
        if not target:
            return
        self._job_url = target.url
        self._job_advert = target.jd_text or f"{target.role} at {target.company}\n{target.url}"
        self._liveness = {"status": target.liveness, "reason": "From Inbox", "postedAt": target.posted_at}
        self.jobInputChanged.emit()
        self.setWorkspace("studio")

    # ---------------------------------------------------- Tracker & Radar

    @Slot(str, str, str)
    def updateAppStatus(self, app_id: str, new_status: str, note: str = "") -> None:  # noqa: N802
        workspace_store.update_application_status(app_id, new_status, note)
        self.trackerStateChanged.emit()
        self.insightsStateChanged.emit()

    @Slot(str)
    def deleteApp(self, app_id: str) -> None:  # noqa: N802
        workspace_store.delete_application(app_id)
        self.trackerStateChanged.emit()
        self.insightsStateChanged.emit()

    @Slot(str, str)
    def classifyReply(self, app_id: str, email_text: str) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        self._set_busy(True, "Classifying employer reply…")

        def job(p, c):
            return career_suite.classify_employer_reply(client, email_text)

        def done(res: dict):
            self._set_busy(False, "")
            workspace_store.update_application_status(app_id, res["suggested_status"], res.get("summary", ""))
            self.trackerStateChanged.emit()
            self.insightsStateChanged.emit()
            self.toastRequested.emit("ok", f"Status -> {res['suggested_status']}", res.get("summary", ""))

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str)
    def draftFollowupForApp(self, app_id: str) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        apps = workspace_store.load_applications()
        rec = next((a for a in apps if a.id == app_id), None)
        if not rec:
            return
        self._set_busy(True, "Drafting follow-up…")

        def job(p, c):
            return career_suite.draft_followup(client, self.profile, rec, self._lang)

        def done(msg: str):
            self._set_busy(False, "")
            self.copyToClipboard(msg)
            self.toastRequested.emit("ok", "Follow-up copied to clipboard", msg[:100])

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str, str)
    def checkRadarForApp(self, app_id: str, current_text_or_url: str) -> None:  # noqa: N802
        apps = workspace_store.load_applications()
        rec = next((a for a in apps if a.id == app_id), None)
        if not rec:
            return
        self._set_busy(True, "Running zero-LLM Role Change Radar…")

        def job(p, c):
            txt = current_text_or_url.strip()
            src_url = rec.url
            if txt.startswith(("http://", "https://")):
                src_url = txt
                txt = scanner.fetch_and_check_url(txt).jd_text
            elif not txt and rec.url:
                txt = scanner.fetch_and_check_url(rec.url).jd_text
            if not txt:
                raise ValueError("Provide a URL or paste current JD text.")
            diff = radar.diff_job_descriptions(rec.archived_jd, txt, src_url, rec.radar_history)
            if diff is not None:
                rec.radar_history.append(diff)
                workspace_store.save_applications(apps)
            return diff

        def done(diff):
            self._set_busy(False, "")
            self.trackerStateChanged.emit()
            if diff is None:
                self.toastRequested.emit("info", "No changes detected", "Captured JD matches previous snapshot.")
            else:
                self.toastRequested.emit("warn", f"Radar found {len(diff.changes)} change(s)", "Review in Radar history.")

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str, str, float, str)
    def addSalaryObs(self, app_id: str, kind: str, amount: float, currency: str) -> None:  # noqa: N802
        apps = workspace_store.load_applications()
        for a in apps:
            if a.id == app_id:
                a.salary_observations.append(SalaryObservation(
                    date=date.today().isoformat(), kind=kind, amount=amount, currency=currency  # type: ignore[arg-type]
                ))
                workspace_store.save_applications(apps)
                self.trackerStateChanged.emit()
                break

    @Slot()
    def exportTrackerCsv(self) -> None:  # noqa: N802
        path, _ = QFileDialog.getSaveFileName(None, "Export Applications CSV", str(Path.home() / "applications.csv"), "CSV (*.csv)")
        if path:
            Path(path).write_text(workspace_store.export_applications_csv(), encoding="utf-8")
            self.toastRequested.emit("ok", "Tracker exported", path)

    # ---------------------------------------------------- Interview Suite

    @Slot(str, str, str, str, str, str, str)
    def addStory(self, theme: str, title: str, s: str, t: str, a: str, r: str, refl: str) -> None:  # noqa: N802
        st = career_suite.verify_story_provenance(
            StarStory(theme=theme, title=title, situation=s, task=t, action=a, result=r, reflection=refl),
            self.profile,
        )
        workspace_store.append_stories([st])
        self.interviewStateChanged.emit()

    @Slot(str)
    def deleteStory(self, story_id: str) -> None:  # noqa: N802
        stories = [s for s in workspace_store.load_story_bank() if s.id != story_id]
        workspace_store.save_story_bank(stories)
        self.interviewStateChanged.emit()

    @Slot(str)
    def generatePrepForApp(self, app_id: str) -> None:  # noqa: N802
        client = self._client()
        apps = workspace_store.load_applications()
        rec = next((a for a in apps if a.id == app_id), None)
        if not client or not rec:
            return
        self._set_busy(True, "Generating interview prep brief…")

        def job(p, c):
            return career_suite.generate_interview_prep(client, self.profile, rec, self._lang)

        def done(md: str):
            self._set_busy(False, "")
            rec.interview_prep_md = md
            workspace_store.save_applications(apps)
            self.interviewStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    @Slot(str, str)
    def practiceTurnForApp(self, app_id: str, answer: str) -> None:  # noqa: N802
        client = self._client()
        apps = workspace_store.load_applications()
        rec = next((a for a in apps if a.id == app_id), None)
        if not client or not rec:
            return
        if answer.strip():
            self._practice_history.append({"role": "candidate", "text": answer.strip()})
        self._set_busy(True, "Interviewer thinking…")

        def job(p, c):
            return career_suite.practice_interview_turn(client, self.profile, rec, self._practice_history, answer, self._lang)

        def done(res: dict):
            self._set_busy(False, "")
            self._practice_feedback = res.get("feedback", "")
            if res.get("next_question"):
                self._practice_history.append({"role": "interviewer", "text": res["next_question"]})
            self.interviewStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    # ---------------------------------------------------- Insights

    @Slot()
    def generateUpskillIdeas(self) -> None:  # noqa: N802
        client = self._client()
        if not client:
            self.openSheet("ai_settings")
            return
        reports = [self.eval_report] if self.eval_report else []
        gaps = career_suite.aggregate_skill_gaps(reports)
        self._set_busy(True, "Generating portfolio & certification ideas…")

        def job(p, c):
            return career_suite.suggest_upskill_ideas(client, self.profile, gaps, self._lang)

        def done(ideas: dict):
            self._set_busy(False, "")
            self._upskill_ideas = ideas
            self.insightsStateChanged.emit()

        self._task = workers.start(job, done, self._on_task_error)

    # ---------------------------------------------------- AI Settings & Wizard

    @Slot(str)
    def refreshOllama(self, url: str = "") -> None:  # noqa: N802
        target = url.strip() or self.settings.llm.base_url or "http://localhost:11434"
        models = ollama_models(target)
        if models is None:
            self._ollama_models = []
            self._ollama_status = "Ollama was not found at " + target
        elif not models:
            self._ollama_models = []
            self._ollama_status = "Ollama is running but has no models installed."
        else:
            self._ollama_models = models
            self._ollama_status = f"Ollama running — {len(models)} model(s) installed."
        self.aiStateChanged.emit()

    @Slot(str)
    def refreshAntigravity(self, custom_bin: str = "") -> None:  # noqa: N802
        target_bin = custom_bin.strip() or (self.settings.llm.base_url if self.settings.llm.mode == "antigravity" else "")
        self._agy_status = "Checking Antigravity CLI (`agy`)…"
        self.aiStateChanged.emit()

        def job(progress, cancel):
            exe = agy_binary(target_bin)
            if not exe:
                return None, False, "Antigravity CLI (`agy`) not found. Install it or specify the binary path below.", ([], "")
            authed, status_msg = agy_auth_status(exe)
            models = agy_models(exe) if authed else None
            usage = agy_usage_summary(exe) if authed else ""
            return exe, authed, status_msg, (models or [], usage)

        def done(res):
            exe, authed, status_msg, extra = res
            if exe is None:
                self._agy_status = status_msg
                self._agy_usage = ""
                self.aiStateChanged.emit()
                return
            models, usage = extra
            self._agy_status = status_msg
            self._agy_usage = usage
            if models:
                self._agy_models = models
            self.aiStateChanged.emit()

        def err(msg, tb):
            self._agy_status = f"Could not inspect Antigravity: {msg}"
            self.aiStateChanged.emit()

        self._task = workers.start(job, done, err)

    @Slot(str, str, str)
    def fetchCloudModels(self, provider: str, api_key: str, base_url: str = "") -> None:  # noqa: N802
        self._cancel_fetch()
        self._ai_busy = True
        self._ai_test_status = "Loading models…"
        self.aiStateChanged.emit()
        try:
            tmp = LLMSettings(mode="cloud", provider=provider, model=self.settings.llm.model or "x", base_url=base_url)
            client = LLMClient(tmp, api_key=api_key.strip())
        except Exception as e:  # noqa: BLE001
            self._ai_busy = False
            self._ai_test_status = str(e)
            self.aiStateChanged.emit()
            return

        def done(scan):
            self._ai_busy = False
            self._fetch_task = None
            if scan.usable:
                self._cloud_models = scan.usable
                self._ai_test_status = f"{len(scan.usable)} model(s) available with your key."
            elif scan.checked:
                self._ai_test_status = f"None of the {scan.checked} models responded — check your plan."
            else:
                self._ai_test_status = "No chat models returned by the provider."
            self.aiStateChanged.emit()

        def err(msg, tb):
            self._ai_busy = False
            self._fetch_task = None
            self._ai_test_status = "" if msg == "cancelled" else msg
            self.aiStateChanged.emit()

        self._fetch_task = workers.start(lambda p, c: client.usable_models(p, c), done, err)

    def _cancel_fetch(self) -> None:
        if self._fetch_task is not None and getattr(self._fetch_task, "cancel", None) is not None:
            self._fetch_task.cancel.set()
        self._fetch_task = None

    @Slot("QVariantMap")
    def testAiConnection(self, cfg: dict) -> None:  # noqa: N802
        mode = cfg.get("mode", "local")
        if mode == "antigravity":
            provider = "antigravity"
        elif mode == "local":
            provider = "ollama"
        else:
            provider = str(cfg.get("provider") or "openai")
        s = LLMSettings(
            mode=mode,
            provider=provider,
            model=str(cfg.get("model") or ""),
            base_url=str(cfg.get("baseUrl") or ""),
            use_g1_credits=bool(cfg.get("useG1Credits", False)),
        )
        try:
            client = LLMClient(s, api_key=str(cfg.get("apiKey") or "") if mode == "cloud" else "")
        except Exception as e:  # noqa: BLE001
            self._ai_test_status = f"✗ {e}"
            self.aiStateChanged.emit()
            return
        self._ai_busy = True
        self._ai_test_status = f"Testing connection to {client.provider.name}…"
        self.aiStateChanged.emit()

        def done(msg):
            self._ai_busy = False
            self._ai_test_status = f"✓ {msg}"
            self.aiStateChanged.emit()

        def err(msg, tb):
            self._ai_busy = False
            self._ai_test_status = f"✗ {msg}"
            self.aiStateChanged.emit()

        self._task = workers.start(lambda p, c: client.test(), done, err)

    @Slot("QVariantMap")
    def saveAiSettings(self, cfg: dict) -> None:  # noqa: N802
        mode = cfg.get("mode", "local")
        if mode == "antigravity":
            provider = "antigravity"
        elif mode == "local":
            provider = "ollama"
        else:
            provider = str(cfg.get("provider") or "openai")
        s = LLMSettings(
            mode=mode,
            provider=provider,
            model=str(cfg.get("model") or ""),
            base_url=str(cfg.get("baseUrl") or ""),
            use_g1_credits=bool(cfg.get("useG1Credits", False)),
        )
        if mode == "cloud" and cfg.get("apiKey"):
            config.set_api_key(provider, str(cfg["apiKey"]).strip())
        self.settings.llm = s
        config.save_settings(self.settings)
        self.aiStateChanged.emit()
        self.closeSheet()
        self.toastRequested.emit("ok", "AI settings saved", f"{s.provider} · {s.model}")

    @Slot("QVariantMap")
    def completeOnboarding(self, cfg: dict) -> None:  # noqa: N802
        if cfg:
            self.saveAiSettings(cfg)
        self.settings.onboarded = True
        config.save_settings(self.settings)
        profile_store.save(self.profile)
        self.closeSheet()
        self.schedule_render(0)

    # ---------------------------------------------------- Export Documents

    @Slot(str, result=str)
    def chooseExportFolder(self, current: str = "") -> str:  # noqa: N802
        picked = QFileDialog.getExistingDirectory(None, "Export folder", current or str(Path.home() / "Documents"))
        return picked or current

    @Slot("QVariantMap")
    def exportDocuments(self, opts: dict) -> None:  # noqa: N802
        out = Path(str(opts.get("folder") or self.settings.export_dir or (Path.home() / "Documents"))).expanduser()
        out.mkdir(parents=True, exist_ok=True)
        do_cv = bool(opts.get("cv", True))
        do_letter = bool(opts.get("letter", self.letter_generated))
        do_src = bool(opts.get("sources", False))
        do_md = bool(opts.get("markdown", False))

        self.settings.export_dir = str(out)
        self.settings.export_sources = do_src
        self.settings.export_markdown = do_md
        config.save_settings(self.settings)

        cv_tmpl = "cv_ats" if self._cv_template == "ats_single" else "cv"
        wb = Workbench(self.renderer, self.profile, self._lang, template=cv_tmpl, include_photo=self._include_photo)
        company = _safe_name(self.letter.company if self.letter_generated else "")
        suffix = f"_{company}" if self.letter_generated else ""
        written: list[Path] = []
        try:
            if do_cv:
                data = wb.cv_data(self.cv)
                p = out / f"CV{suffix}_{self._lang}.pdf"
                p.write_bytes(self.renderer.pdf(cv_tmpl, data))
                written.append(p)
                if do_src:
                    self.renderer.export_sources(cv_tmpl, data, out / f"CV{suffix}_{self._lang}_source")
                if do_md:
                    mp = out / f"CV{suffix}_{self._lang}.md"
                    mp.write_text(markdown_export.cv_to_markdown(self.profile, self.cv, self._lang), encoding="utf-8")
                    written.append(mp)
            if do_letter and self.letter_generated:
                date_str = i18n.fmt_letter_date(self._lang)
                data = wb.letter_data(self.letter, self.cv.headline, date_str)
                p = out / f"Cover_Letter{suffix}_{self._lang}.pdf"
                p.write_bytes(self.renderer.pdf("letter", data))
                written.append(p)
                if do_src:
                    self.renderer.export_sources("letter", data, out / f"Cover_Letter{suffix}_{self._lang}_source")
                if do_md:
                    mp = out / f"Cover_Letter{suffix}_{self._lang}.md"
                    mp.write_text(markdown_export.letter_to_markdown(self.profile, self.letter, date_str), encoding="utf-8")
                    written.append(mp)
        except Exception as e:  # noqa: BLE001
            self.toastRequested.emit("error", "Export failed", str(e))
            return

        self.closeSheet()
        self.toastRequested.emit("ok", f"Exported {len(written)} file(s)", str(out))
        if opts.get("openFolder"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))

    def cleanup(self) -> None:
        self.renderer.cleanup()
