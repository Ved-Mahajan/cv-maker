"""Application entry point."""

from __future__ import annotations

import os
import sys


def selftest(out: str) -> int:
    """Render the bundled sample profile to a PDF without a GUI (used to verify builds)."""
    from . import profile_store
    from .fit import Workbench
    from .render import Renderer, default_cv_content, placeholder_letter

    p = profile_store.load_sample()
    r = Renderer()
    try:
        for lang in ("en", "de"):
            for tmpl in ("cv", "cv_ats"):
                wb = Workbench(r, p, lang, template=tmpl, include_photo=(tmpl == "cv"))
                c = default_cv_content(p, lang)
                rep = wb.measure_cv(c)
                lrep = wb.measure_letter(placeholder_letter(p, lang), c.headline, "1 May 2026")
                print(f"{lang} ({tmpl}): CV {rep.describe()} · letter {lrep.describe()}")
                if not (rep.ok and lrep.ok):
                    return 1
        with open(out, "wb") as fh:
            fh.write(r.pdf("cv", Workbench(r, p, "en").cv_data(default_cv_content(p))))
        print(f"selftest ok: {out}")
        return 0
    finally:
        r.cleanup()


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2])
    # Prefer Wayland, fall back to X11 automatically.
    os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")

    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from PySide6.QtWidgets import QApplication, QMessageBox

    from . import config, profile_store
    from .paths import ASSETS_DIR, QML_DIR
    from .ui.backend import StudioBackend
    from .ui.image_provider import PreviewImageProvider, UserImageProvider

    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv)
    app.setApplicationName("CV Maker")
    app.setDesktopFileName("cv-maker")
    icon = ASSETS_DIR / "icon.png"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    f = QFont()
    f.setPointSizeF(max(f.pointSizeF(), 10))
    app.setFont(f)

    settings = config.load_settings()
    profile = None
    if profile_store.exists():
        try:
            profile = profile_store.load()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(
                None,
                "Profile could not be read",
                f"Your profile file could not be read:\n{e}\n\nThe setup wizard will start.",
            )
            profile = None

    preview_provider = PreviewImageProvider()
    user_img_provider = UserImageProvider()
    backend = StudioBackend(settings, profile, preview_provider, user_img_provider)

    engine = QQmlApplicationEngine()
    engine.addImageProvider("preview", preview_provider)
    engine.addImageProvider("userfile", user_img_provider)
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        backend.cleanup()
        return 1

    backend.schedule_render(0)
    app.aboutToQuit.connect(backend.cleanup)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
