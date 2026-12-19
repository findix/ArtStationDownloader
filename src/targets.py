"""Classify user input before constructing any request or output path."""

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE = "https://www.artstation.com"
IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]+")


def lines(filename):
    return Path(filename).read_text(encoding="utf-8-sig").splitlines()


def entries(values):
    for value in values:
        for item in re.split("[,，]", value.partition("#")[0]):
            if item.strip():
                yield item.strip()


def parse_target(value):
    if IDENTIFIER.fullmatch(value):
        return "user", value.lower()
    if "://" not in value:
        value = "https://" + value.lstrip("/")
    url = urlsplit(value)
    host = url.hostname or ""
    if url.scheme not in ("http", "https") or url.netloc.lower() != host:
        raise ValueError("Expected an ArtStation profile or project URL")
    main = host in ("artstation.com", "www.artstation.com")
    sub = re.fullmatch(r"([a-z0-9_-]+)\.artstation\.com", host)
    if not main and not sub:
        raise ValueError("Only ArtStation links are supported")
    parts = unquote(url.path).strip("/").split("/")
    if "learning" in parts:
        raise ValueError(
            "ArtStation Learning is separate from portfolios. Use the course page "
            "for available offline viewing or downloads."
        )
    if parts[0] in ("artwork", "projects") and len(parts) == 2:
        if IDENTIFIER.fullmatch(parts[1]):
            return "project", parts[1]
    if main and parts[0] == "marketplace" and len(parts) >= 3 and parts[1] == "p":
        if (
            IDENTIFIER.fullmatch(parts[2])
            and len(parts) <= 4
            and all(p not in (".", "..") and "\\" not in p for p in parts)
        ):
            return "preview", BASE + url.path.rstrip("/")
    if not main and parts in ([""], ["projects"]):
        return "user", sub[1]
    if main and parts[1:] in ([], ["albums", "all"]):
        if IDENTIFIER.fullmatch(parts[0]) and parts[0] not in {
            "marketplace",
            "artwork",
            "projects",
            "search",
            "blogs",
            "prints",
        }:
            return "user", parts[0].lower()
    raise ValueError("Expected an artist profile, artwork or Marketplace product URL")


def safe_name(value, fallback="untitled"):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    if not name:
        return fallback
    if re.fullmatch(
        r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", name.split(".")[0].rstrip()
    ):
        name = "_" + name
    if len(name.encode()) > 180:
        suffix = Path(name).suffix[:12]
        name = name.encode()[:140].decode(errors="ignore").rstrip(" .") + suffix
    return name
