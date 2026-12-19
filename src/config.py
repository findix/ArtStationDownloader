"""Preserve settings from the Windows GUI and legacy [Paths] files."""

from configparser import ConfigParser
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def settings_path():
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        return (
            Path.home()
            / "Library"
            / "Application Support"
            / "ArtStationDownloader"
            / "config.ini"
        )
    return Path("config.ini")


def read_config(path=None):
    path = path or settings_path()
    config = ConfigParser(interpolation=None)
    config.read(path, encoding="utf-8-sig")
    if not config.has_section("Settings"):
        config.add_section("Settings")
    if not config.get("Settings", "root_path", fallback=""):
        old = config.get("Paths", "root_path", fallback="")
        if old:
            config["Settings"]["root_path"] = old
    return config


def save_config(config, path=None):
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            config.write(f)
            f.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def proxies(config, override=None):
    if override:
        return {"http": override, "https": override}
    return {
        key: value
        for key in ("http", "https")
        if (value := config.get("Proxy", key, fallback="").strip())
    }
