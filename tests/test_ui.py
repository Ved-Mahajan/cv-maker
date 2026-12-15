import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QUrl  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from cv_maker.config import LLMSettings, Settings  # noqa: E402
from cv_maker.paths import QML_DIR  # noqa: E402
from cv_maker.render import FitReport  # noqa: E402
from cv_maker.ui.backend import StudioBackend  # noqa: E402
from cv_maker.ui.image_provider import PreviewImageProvider, UserImageProvider  # noqa: E402


@pytest.fixture(scope="module")
def app():
    QQuickStyle.setStyle("Basic")
    return QApplication.instance() or QApplication([])


def test_export_disabled_until_one_page(app, sample):
    b = StudioBackend(Settings(llm=LLMSettings(), onboarded=True), sample)
    b.cv_rep = FitReport(pages=2, main_free_pt=-30, sidebar_free_pt=10)
    assert not b.exportReady
    b.cv_rep = FitReport(pages=1, main_free_pt=20, sidebar_free_pt=10)
    b.letter_generated = True
    b.letter_rep = FitReport(pages=1, main_free_pt=-5)
    assert not b.exportReady
    b.letter_rep = FitReport(pages=1, main_free_pt=5)
    assert b.exportReady
    b.cleanup()


def test_profile_round_trip_and_validation(app, sample):
    b = StudioBackend(Settings(llm=LLMSettings(), onboarded=True), sample)
    assert b.validateProfile() == []
    d = dict(b.profileState)
    personal = dict(d["personal"])
    personal["email"] = ""
    d["personal"] = personal
    b.stageProfile(d)
    assert "Personal → Email" in b.validateProfile()
    b.cleanup()


def test_cv_and_letter_round_trip(app, sample):
    b = StudioBackend(Settings(llm=LLMSettings(), onboarded=True), sample)
    orig_ids = [t.id for t in b.cv.experience]
    b.updateCvFromQml({"headline": "Staff ML Engineer"})
    assert b.cv.headline == "Staff ML Engineer"
    assert [t.id for t in b.cv.experience] == orig_ids

    b.updateLetterFromQml({"title": "Application for Staff ML Engineer"})
    assert b.letter.title == "Application for Staff ML Engineer"
    b.cleanup()


def test_fetch_models_and_test_connection(app, sample, monkeypatch):
    from cv_maker.llm.client import LLMClient, ModelScan
    from cv_maker.ui import workers

    def sync_start(fn, on_done=None, on_error=None, on_progress=None, **_):
        try:
            res = fn(on_progress or (lambda *_: None), None)
        except Exception as e:
            if on_error:
                on_error(str(e), "")
        else:
            if on_done:
                on_done(res)
        return None

    monkeypatch.setattr(workers, "start", sync_start)
    b = StudioBackend(Settings(llm=LLMSettings(mode="cloud", provider="gemini", model="old")), sample)

    monkeypatch.setattr(LLMClient, "usable_models",
                        lambda self, p=None, c=None: ModelScan(usable=["gemini-2.5-flash", "gemini-2.5-pro"], checked=3))
    b.fetchCloudModels("gemini", "AIzaTestKey", "")
    assert b.aiState["cloudModels"] == ["gemini-2.5-flash", "gemini-2.5-pro"]
    assert "2 model(s) available" in b.aiState["testStatus"]

    monkeypatch.setattr(LLMClient, "usable_models", lambda self, p=None, c=None: ModelScan(checked=4))
    b.fetchCloudModels("gemini", "AIzaTestKey", "")
    assert "None of the 4 models" in b.aiState["testStatus"]

    monkeypatch.setattr(workers, "start", lambda *a, **k: None)
    b.testAiConnection({"mode": "cloud", "provider": "openai", "model": "gpt-5", "apiKey": "sk-test"})
    assert "local" not in b.aiState["testStatus"]
    assert "OpenAI" in b.aiState["testStatus"]
    b.cleanup()


def test_qml_engine_loads_main_and_toggles_theme(app, sample):
    prov = PreviewImageProvider()
    uprov = UserImageProvider()
    b = StudioBackend(Settings(llm=LLMSettings(), onboarded=True), sample, prov, uprov)

    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda errs: warnings.extend(e.toString() for e in errs))
    engine.addImageProvider("preview", prov)
    engine.addImageProvider("userfile", uprov)
    engine.rootContext().setContextProperty("backend", b)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))

    assert len(engine.rootObjects()) == 1, warnings
    assert not warnings, warnings

    assert b.themeMode == "light"
    b.toggleTheme()
    assert b.themeMode == "dark"

    for ws in ("discover", "studio", "tracker", "interview", "profile"):
        b.setWorkspace(ws)
        assert b.workspace == ws

    b.cleanup()


def test_fetch_job_url_populates_summary_and_caches_parsed_ad(app, sample, monkeypatch):
    from cv_maker import scanner
    from cv_maker.llm.client import LLMClient
    from cv_maker.ui import workers

    def sync_start(fn, on_done=None, on_error=None, on_progress=None, **_):
        try:
            res = fn(on_progress or (lambda *_: None), None)
        except Exception as e:
            if on_error:
                on_error(str(e), "")
        else:
            if on_done:
                on_done(res)
        return None

    monkeypatch.setattr(workers, "start", sync_start)
    monkeypatch.setattr(
        scanner,
        "fetch_and_check_url",
        lambda u: scanner.LivenessResult(
            url=u,
            final_url=u,
            status="active",
            reason="Posting text extracted",
            title="Senior Python Engineer | Acme",
            jd_text="We need a Senior Python Engineer in Berlin to build FastAPI and Docker services.",
            meta={"role": "Senior Python Engineer", "company": "Acme", "location": "Berlin, DE", "work_mode": "Hybrid"},
        ),
    )
    monkeypatch.setattr(
        LLMClient,
        "chat_json",
        lambda self, s, u, cancel=None, max_tokens=8000: {
            "company": "Acme",
            "role": "Senior Python Engineer",
            "language": "en",
            "work_mode": "Hybrid",
            "summary": "Build FastAPI microservices and containerized ML tooling in Berlin.",
            "location": "Berlin, DE",
            "salary_hint": "95,000 EUR",
            "requirements": ["5+ years Python", "Docker & FastAPI"],
            "keywords": ["Python", "FastAPI", "Docker"],
            "about_company": "Acme builds developer tooling.",
        },
    )

    monkeypatch.setenv("CV_MAKER_OPENAI_API_KEY", "sk-test")
    b = StudioBackend(Settings(llm=LLMSettings(mode="cloud", provider="openai", model="gpt-5"), onboarded=True), sample)
    b.fetchJobUrl("https://acme.example/jobs/1")

    summary = b.jobInput["summary"]
    assert summary["hasSummary"] is True
    assert summary["source"] == "ai"
    assert summary["company"] == "Acme"
    assert summary["role"] == "Senior Python Engineer"
    assert summary["workMode"] == "Hybrid"
    assert "FastAPI" in summary["keywords"]
    assert b._cached_parsed_ad is not None
    b.cleanup()


def test_antigravity_settings_and_qml_sheets(app, sample, monkeypatch):
    from cv_maker import config
    from cv_maker.ui import backend as backend_mod
    from cv_maker.ui import workers

    def sync_start(fn, on_done=None, on_error=None, on_progress=None, **_):
        try:
            res = fn(on_progress or (lambda *_: None), None)
        except Exception as e:
            if on_error:
                on_error(str(e), "")
        else:
            if on_done:
                on_done(res)
        return None

    monkeypatch.setattr(workers, "start", sync_start)
    monkeypatch.setattr(backend_mod, "agy_binary", lambda custom="": "/usr/local/bin/agy")
    monkeypatch.setattr(backend_mod, "agy_auth_status", lambda exe=None: (True, "Signed in as user@example.com (Google OAuth)."))
    monkeypatch.setattr(backend_mod, "agy_models", lambda exe=None: [{"id": "gemini-4-carbon-high", "name": "Gemini 4 Carbon (High) (gemini-4-carbon-high)"}])
    monkeypatch.setattr(backend_mod, "agy_usage_summary", lambda exe=None: "Gemini 4 Quota: 71% (5h) · 40% (weekly)")
    monkeypatch.setattr(config, "save_settings", lambda s: None)

    prov = PreviewImageProvider()
    uprov = UserImageProvider()
    b = StudioBackend(Settings(llm=LLMSettings(mode="antigravity", provider="antigravity", model="gemini-4-carbon-high"), onboarded=True), sample, prov, uprov)
    b.refreshAntigravity("")
    assert "user@example.com" in b.aiState["agyStatus"]
    assert "71% (5h)" in b.aiState["agyUsage"]
    assert b.aiState["agyModels"][0]["id"] == "gemini-4-carbon-high"

    b.saveAiSettings({"mode": "antigravity", "model": "gemini-4-neon-high", "useG1Credits": True, "baseUrl": ""})
    assert b.settings.llm.mode == "antigravity"
    assert b.settings.llm.provider == "antigravity"
    assert b.settings.llm.model == "gemini-4-neon-high"
    assert b.settings.llm.use_g1_credits is True

    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda errs: warnings.extend(e.toString() for e in errs))
    engine.addImageProvider("preview", prov)
    engine.addImageProvider("userfile", uprov)
    engine.rootContext().setContextProperty("backend", b)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    assert len(engine.rootObjects()) == 1, warnings
    assert not warnings, warnings

    b.openSheet("ai_settings")
    assert b.activeSheet == "ai_settings"
    assert not warnings, warnings
    b.cleanup()


def test_cv_all_sections_toggle_and_scoped_field_ai(app, sample, monkeypatch):
    from cv_maker import outreach
    from cv_maker.ui import workers

    def sync_start(fn, on_done=None, on_error=None, on_progress=None, **_):
        try:
            res = fn(on_progress or (lambda *_: None), None)
        except Exception as e:
            if on_error:
                on_error(str(e), "")
        else:
            if on_done:
                on_done(res)
        return None

    monkeypatch.setattr(workers, "start", sync_start)
    monkeypatch.setenv("CV_MAKER_OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(
        outreach,
        "rewrite_field",
        lambda client, profile, ad_text, field_label, current_text, instruction, lang="en", multiline=True: (
            f"Refined {field_label}: {instruction}"
        ),
    )

    b = StudioBackend(Settings(llm=LLMSettings(mode="cloud", provider="openai", model="gpt-5"), onboarded=True), sample)
    b.updateCvFromQml({
        "summaryTitle": "About Me",
        "hiddenSections": ["publications", "contact"],
    })
    assert b.cvState["summaryTitle"] == "About Me"
    assert "publications" in b.cvState["hiddenSections"]
    assert "contact" in b.cvState["hiddenSections"]

    orig_headline = b.cv.headline
    received = []
    b.fieldRewriteFinished.connect(lambda rid, txt, err: received.append((rid, txt, err)))
    b.rewriteField("req_about_1", "About Me", b.cv.summary, "Make it punchier", True)
    assert received == [("req_about_1", "Refined About Me: Make it punchier", "")]
    # Scoped AI rewrite does not mutate unrelated CV fields
    assert b.cv.headline == orig_headline
    b.cleanup()
