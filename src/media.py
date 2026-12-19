"""Extract public portfolio media and product previews."""

import re
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

from http_client import DownloadError
from targets import BASE, safe_name


@dataclass(frozen=True)
class Media:
    kind: str
    url: str

    @property
    def filename(self):
        if self.kind in ("youtube", "vimeo"):
            return self.url + ".mp4"
        name = safe_name(unquote(urlsplit(self.url).path.rsplit("/", 1)[-1]), self.kind)
        if self.kind == "mview" and not name.lower().endswith(".mview"):
            raise DownloadError("Invalid Marmoset filename")
        if self.kind == "video" and not name.lower().endswith(
            (".mp4", ".webm", ".mov")
        ):
            raise DownloadError("Unsupported video format")
        return name


def artstation_url(value, base=BASE):
    url = urljoin(base, value)
    parsed = urlsplit(url)
    if (
        parsed.scheme == "https"
        and parsed.hostname
        and parsed.hostname.endswith(".artstation.com")
        and parsed.netloc == parsed.hostname
    ):
        return url
    raise DownloadError("Unexpected media host or protocol")


def youtube_id(url):
    parsed = urlsplit(url)
    parts = parsed.path.strip("/").split("/")
    if parsed.hostname in {
        "www.youtube.com",
        "youtube.com",
        "www.youtube-nocookie.com",
        "youtube-nocookie.com",
    }:
        if len(parts) == 2 and parts[0] in ("embed", "shorts", "v"):
            video = parts[1]
        else:
            video = parse_qs(parsed.query).get("v", [""])[0]
    elif parsed.hostname == "youtu.be":
        video = parts[0]
    else:
        return
    if re.fullmatch("[A-Za-z0-9_-]{11}", video):
        return video


def embedded(html, base, types, fetch=None):
    soup = BeautifulSoup(html, "html.parser")
    if "mview" in types:
        match = re.search(
            r"""marmoset\.embed\(\s*['"]([^'"]+\.mview[^'"]*)['"]""",
            html.replace(r"\/", "/"),
        )
        if match:
            yield Media("mview", artstation_url(unescape(match[1]), base))
    for player in soup.select("iframe[src]"):
        src = urljoin(base, player["src"])
        video = youtube_id(src)
        if video and "video" in types:
            yield Media("youtube", video)
        elif "video" in types and (
            match := re.fullmatch(
                r"https://player\.vimeo\.com/video/([0-9]+)", src.split("?")[0]
            )
        ):
            yield Media("vimeo", match[1])
        elif (
            fetch
            and urlsplit(src).hostname == "www.artstation.com"
            and urlsplit(src).path.startswith("/embed/")
        ):
            src = artstation_url(src)
            yield from embedded(fetch(src), src, types)
    if "video" in types:
        for player in soup.select("video"):
            sources = player.select("source[src]") or [player]

            def quality(source):
                height = re.search(
                    "[0-9]+",
                    source.get("size")
                    or source.get("label")
                    or source.get("res")
                    or "",
                )
                return int(height[0]) if height else 0

            for source in sorted(sources, key=quality, reverse=True):
                src = source.get("src")
                if src and Path(urlsplit(src).path).suffix.lower() in (
                    ".mp4",
                    ".webm",
                    ".mov",
                ):
                    yield Media("video", artstation_url(src, base))
                    break


def asset_media(asset, types, fetch):
    url = asset.get("image_url")
    if "image" in types and url and asset.get("has_image", True):
        yield Media("image", artstation_url(url))
    if "video" in types and asset.get("video_url"):
        yield Media("video", artstation_url(asset["video_url"]))
    if "mview" in types and asset.get("mview_url"):
        yield Media("mview", artstation_url(asset["mview_url"]))
    if asset.get("asset_type") == "marmoset" and "mview" not in types:
        return
    if asset.get("player_embedded") and types.intersection({"video", "mview"}):
        yield from embedded(asset["player_embedded"], BASE, types, fetch)


def preview_media(html, url, types, fetch):
    soup = BeautifulSoup(html, "html.parser")
    if "image" in types:
        for tag in soup.select(
            'meta[property="og:image"][content], img[src*="/p/marketplace/"]'
        ):
            yield Media("image", artstation_url(tag.get("content") or tag["src"], url))
    if "video" in types:
        for tag in soup.select(
            'meta[property="og:video"][content], meta[property="og:video:url"][content]'
        ):
            src = tag["content"]
            if video := youtube_id(src):
                yield Media("youtube", video)
            elif urlsplit(src).path.lower().endswith(".mp4"):
                yield Media("video", artstation_url(src, url))
    if types.intersection({"video", "mview"}):
        yield from embedded(html, url, types, fetch)
