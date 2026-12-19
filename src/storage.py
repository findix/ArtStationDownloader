"""Keep incomplete downloads out of the output tree."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from http_client import Cancelled, DownloadError, check_status

IMAGE_FORMATS = {
    b"\xff\xd8\xff": ".jpg",
    b"\x89PNG\r\n\x1a\n": ".png",
    b"GIF87a": ".gif",
    b"GIF89a": ".gif",
}


def image_suffix(header):
    for signature, suffix in IMAGE_FORMATS.items():
        if header.startswith(signature):
            return suffix
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return ".webp"
    if header[4:12] in (b"ftypavif", b"ftypavis"):
        return ".avif"


def valid_header(kind, data):
    if kind == "image":
        return bool(image_suffix(data))
    if kind in ("video", "youtube", "vimeo"):
        return data[4:8] == b"ftyp" or data.startswith(b"\x1aE\xdf\xa3")
    return bool(data) and not data.lstrip().startswith((b"<", b"{"))


def stream(client, media, temp):
    url = media.url
    candidates = [url]
    if media.kind == "image" and "/large/" in urlsplit(url).path:
        candidates.insert(0, url.replace("/large/", "/4k/", 1))
    for candidate in candidates:
        with client.get(candidate) as response:
            if candidate != url and response.status_code in (403, 404):
                continue
            check_status(response.status_code)
            content_type = response.headers.get("Content-Type", "").lower()
            if content_type.startswith(("text/", "application/json")):
                raise DownloadError("Server returned a page instead of media")
            with temp.open("wb") as output:
                for chunk in response.iter_content(128 * 1024):
                    if client.cancel.is_set():
                        raise Cancelled
                    output.write(chunk)
                size = output.tell()
            with temp.open("rb") as source:
                if not valid_header(media.kind, source.read(32)):
                    raise DownloadError("Unexpected media format")
            expected = response.headers.get("Content-Length")
            if not size or (
                expected
                and "Content-Encoding" not in response.headers
                and int(expected) != size
            ):
                raise DownloadError("Empty or incomplete download")
            return


def external_video(client, media, temp):
    from yt_dlp import YoutubeDL

    def progress(_):
        if client.cancel.is_set():
            raise Cancelled

    fmt = "best[ext=mp4]"
    if shutil.which("ffmpeg"):
        fmt = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/" + fmt
    url = (
        f"https://www.youtube.com/watch?v={media.url}"
        if media.kind == "youtube"
        else f"https://player.vimeo.com/video/{media.url}"
    )
    options = {
        "format": fmt,
        "outtmpl": str(temp.parent).replace("%", "%%") + "/video.%(ext)s",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 2,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [progress],
    }
    if "https" in client.proxies:
        options["proxy"] = client.proxies["https"]
    try:
        with YoutubeDL(options) as downloader:
            if downloader.download([url]):
                raise DownloadError("Video provider returned an error")
    except Exception as exc:
        if client.cancel.is_set():
            raise Cancelled from exc
        reason = str(exc).lower()
        if any(
            word in reason
            for word in ("blocked", "403", "logged-in", "sign in", "private")
        ):
            message = "Provider denied access or requires sign-in. Check the video on the provider's site"
        else:
            message = "Check yt-dlp, network and video availability"
        raise DownloadError(f"{media.kind} {media.url} failed. {message}") from exc
    final = temp.parent / "video.mp4"
    if not final.is_file():
        raise DownloadError("Video provider returned no MP4 video")
    with final.open("rb") as source:
        if not valid_header(media.kind, source.read(32)):
            raise DownloadError("Invalid MP4 video")
    final.replace(temp)


def save(client, media, path):
    if client.cancel.is_set():
        raise Cancelled
    candidates = [path]
    if media.kind == "image":
        candidates.extend(
            path.with_suffix(suffix)
            for suffix in (".jpg", ".png", ".gif", ".webp", ".avif")
        )
    for candidate in candidates:
        if candidate.is_symlink():
            raise DownloadError("Refusing to write through a symbolic link")
        if candidate.is_file() and candidate.stat().st_size > 0:
            with candidate.open("rb") as existing:
                if not valid_header(media.kind, existing.read(32)):
                    raise DownloadError(
                        f"Existing file looks invalid. Inspect or move {candidate.name} before retrying"
                    )
            return "skipped", candidate
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix=".asd-") as directory:
        temp = Path(directory) / "download"
        if media.kind in ("youtube", "vimeo"):
            external_video(client, media, temp)
        else:
            stream(client, media, temp)
        if client.cancel.is_set():
            raise Cancelled
        if media.kind == "image":
            with temp.open("rb") as f:
                suffix = image_suffix(f.read(12))
            if suffix != path.suffix.lower().replace(".jpeg", ".jpg"):
                path = path.with_suffix(suffix)
        temp.replace(path)
    return "saved", path
