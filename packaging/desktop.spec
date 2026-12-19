# -*- mode: python ; coding: utf-8 -*-
"""Fast-start, single-architecture desktop builds. Keep Qt dynamically linked."""

from importlib.metadata import distribution
from pathlib import Path
import sys

root = Path(SPECPATH).parent
mac = sys.platform == "darwin"
name = "ArtStationDownloader"
icon = str(root / "assets" / (name + (".icns" if mac else ".ico")))
licenses = [
    (str(root / "LICENSE"), "licenses"),
    (str(root / "packaging/licenses"), "licenses"),
]
for package in (
    "yt-dlp",
    "yt-dlp-ejs",
    "mutagen",
    "pycryptodomex",
    "requests",
    "websockets",
    "beautifulsoup4",
    "soupsieve",
    "urllib3",
    "certifi",
    "idna",
    "charset-normalizer",
    "pysocks",
    "brotli",
    "typing-extensions",
    "PySide6-Essentials",
    "shiboken6",
):
    dist = distribution(package)
    for entry in dist.files or ():
        if ".dist-info/" in str(entry) and entry.name.upper().startswith(
            ("LICENSE", "COPYING", "NOTICE")
        ):
            licenses.append((str(dist.locate_file(entry)), "licenses/" + package))

a = Analysis(
    [str(root / "src" / (name + ".py"))],
    pathex=[str(root / "src")],
    datas=licenses,
    # yt-dlp's eager fallback imports every site. The app only generates
    # YouTube and Vimeo links and the wheel provides its lazy registry.
    hiddenimports=[
        "yt_dlp.extractor.lazy_extractors",
        "yt_dlp.extractor.youtube",
        "yt_dlp.extractor.vimeo",
    ],
    excludes=[
        "yt_dlp.extractor._extractors",
        "tkinter",
        "playwright",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtWebEngineCore",
    ],
    optimize=1,
)
# The UI has its own English and Chinese text. Keep native dialogs and the
# platform, style, image and accessibility plug-ins for the host OS.
a.datas = [
    item
    for item in a.datas
    if not item[0].endswith(".qm")
    or Path(item[0]).stem.endswith(("_en", "_zh_CN", "_zh_TW"))
]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=name,
    icon=icon,
    console=False,
    strip=mac,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=name, strip=mac, upx=False)
if mac:
    app = BUNDLE(
        coll,
        name=name + ".app",
        icon=icon,
        bundle_identifier="com.findix.ArtStationDownloader",
        version="0.4.0",
        info_plist={
            "CFBundleDisplayName": "ArtStation Downloader",
            "CFBundleShortVersionString": "0.4.0",
            "NSHighResolutionCapable": True,
        },
    )
