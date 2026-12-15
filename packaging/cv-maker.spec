# PyInstaller spec — builds dist/cv-maker (onedir) for Linux, Windows, and AppImage.
import sys
from pathlib import Path

_STRIP = sys.platform != "win32"

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).parent
PKG = ROOT / "src" / "cv_maker"

datas = [
    (str(PKG / "templates"), "cv_maker/templates"),
    (str(PKG / "assets"), "cv_maker/assets"),
    (str(PKG / "data"), "cv_maker/data"),
    (str(PKG / "qml"), "cv_maker/qml"),
]
datas += collect_data_files("certifi")

binaries = collect_dynamic_libs("typst")

hiddenimports = (
    collect_submodules("cv_maker")
    + collect_submodules("keyring.backends")
    + ["secretstorage", "jeepney", "anthropic", "openai", "typst"]
)

excludes = [
    "tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtQuick3D", "PySide6.QtQuickWidgets", "PySide6.QtVirtualKeyboard", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtOpenGLWidgets", "PySide6.QtSvgWidgets", "PySide6.QtRemoteObjects",
    "PySide6.QtScxml", "PySide6.QtSpatialAudio", "PySide6.QtTextToSpeech", "PySide6.QtWebSockets",
    "PySide6.QtWebChannel", "PySide6.QtHttpServer", "PySide6.QtNfc",
    "PIL", "numpy", "pytest", "IPython",
]

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
)
# Drop system GTK/ICU pulled in by Qt's GTK platform theme plugin and unused Qt modules: they bloat the
# bundle and can clash with the host's GTK. Qt ships its own ICU.
_DROP = ("libgtk-3", "libgdk-3", "libgdk_pixbuf", "libglycin", "libqgtk3", "libicudata.so.7", "libicuuc.so.7",
         "libicui18n.so.7", "libQt6Quick3D", "libQt6Pdf", "libatk", "libcairo",
         "libpango", "libharfbuzz-gobject", "librsvg", "libepoxy", "libtiff", "libjxl", "libheif")
_KEEP_ICU = "PySide6/Qt/lib/"


def _wanted(entry):
    dest = entry[0]
    name = dest.rsplit("/", 1)[-1]
    if name.startswith(("libicudata", "libicuuc", "libicui18n")) and dest.startswith(_KEEP_ICU):
        return True
    return not any(name.startswith(d) for d in _DROP)


a.binaries = [b for b in a.binaries if _wanted(b)]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="cv-maker",
    strip=_STRIP,
    upx=False,
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=_STRIP, upx=False, name="cv-maker")
