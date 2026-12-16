# PyInstaller spec — builds dist/cv-maker (onedir) for Linux/Windows/AppImage
# and dist/CV Maker.app (macOS BUNDLE) on macOS (Apple Silicon arm64 / macOS).
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

_IS_LINUX = sys.platform.startswith("linux")
_IS_MAC = sys.platform == "darwin"
_IS_WIN = sys.platform == "win32"

# Never strip Mach-O binaries on macOS (invalidates Apple Silicon signatures) or PE DLLs on Windows.
_STRIP = _IS_LINUX

ROOT = Path(SPECPATH).parent
PKG = ROOT / "src" / "cv_maker"

_init_text = (PKG / "__init__.py").read_text(encoding="utf-8")
_ver_match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', _init_text)
_VERSION = _ver_match.group(1) if _ver_match else "1.0.0"

if _IS_WIN and (ROOT / "packaging" / "cv-maker.ico").exists():
    _ICON = str(ROOT / "packaging" / "cv-maker.ico")
elif _IS_MAC and (ROOT / "packaging" / "cv-maker.icns").exists():
    _ICON = str(ROOT / "packaging" / "cv-maker.icns")
else:
    _ICON = None

datas = [
    (str(PKG / "templates"), "cv_maker/templates"),
    (str(PKG / "assets"), "cv_maker/assets"),
    (str(PKG / "data"), "cv_maker/data"),
    (str(PKG / "qml"), "cv_maker/qml"),
]
datas += collect_data_files("certifi")

binaries = collect_dynamic_libs("typst")

def _local_submodules(pkg_dir: Path) -> list[str]:
    mods = []
    for py in sorted(pkg_dir.rglob("*.py")):
        parts = list(py.relative_to(pkg_dir.parent).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        if parts:
            mods.append(".".join(parts))
    return mods


hiddenimports = (
    sorted(set(collect_submodules("cv_maker") + _local_submodules(PKG)))
    + collect_submodules("keyring.backends")
    + [
        "anthropic",
        "openai",
        "typst",
        "certifi",
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtQuickControls2",
    ]
)
if _IS_LINUX:
    hiddenimports += ["secretstorage", "jeepney"]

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

if _IS_LINUX:
    # Drop system GTK/ICU pulled in by Qt's GTK platform theme plugin and unused Qt modules on Linux:
    # they bloat the bundle and can clash with the host's GTK. Qt ships its own ICU.
    _DROP = (
        "libgtk-3", "libgdk-3", "libgdk_pixbuf", "libglycin", "libqgtk3",
        "libicudata.so.7", "libicuuc.so.7", "libicui18n.so.7",
        "libQt6Quick3D", "libQt6Pdf", "libatk", "libcairo",
        "libpango", "libharfbuzz-gobject", "librsvg", "libepoxy", "libtiff", "libjxl", "libheif",
    )
    _KEEP_ICU = "PySide6/Qt/lib/"

    def _wanted(entry):
        dest = entry[0].replace("\\", "/")
        name = Path(dest).name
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
    icon=_ICON,
    strip=_STRIP,
    upx=False,
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=_STRIP, upx=False, name="cv-maker")

if _IS_MAC:
    app = BUNDLE(
        coll,
        name="CV Maker.app",
        icon=_ICON,
        bundle_identifier="io.github.cv_maker",
        info_plist={
            "CFBundleName": "CV Maker",
            "CFBundleDisplayName": "CV Maker",
            "CFBundleShortVersionString": _VERSION,
            "CFBundleVersion": _VERSION,
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
            "NSSupportsAutomaticGraphicsSwitching": True,
        },
    )
