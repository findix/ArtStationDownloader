"""Batch orchestration shared by the CLI and desktop app."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from config import proxies, read_config
from options import DownloadSorting, TYPES
from http_client import Cancelled, DownloadError, HttpClient
from media import asset_media, preview_media
from storage import save
from targets import BASE, IDENTIFIER, entries, parse_target, safe_name

INPUT_ERRORS = (ValueError, KeyError, TypeError, AttributeError, DownloadError, OSError)


@dataclass
class Result:
    saved: int = 0
    skipped: int = 0
    failed: int = 0
    cancelled: bool = False

    @property
    def exit_code(self):
        if self.cancelled:
            return 130
        return int(bool(self.failed) or not (self.saved or self.skipped))

    def __str__(self):
        state = "Cancelled" if self.cancelled else "Finished"
        errors = "error" if self.failed == 1 else "errors"
        return f"{state} | {self.saved} saved, {self.skipped} skipped, {self.failed} {errors}"


class Core:
    def __init__(
        self, log_print=None, *, browser=False, proxy=None, cancel=None, progress=None
    ):
        self.log = log_print or print
        self.root_path = None
        self.browser = browser
        self.proxy = proxy
        self.cancel = cancel or Event()
        self.progress = progress
        self.current = ""

    def notify(self, action, detail="", target=None):
        if self.progress:
            self.progress(target or self.current, action, str(detail))

    def check_cancel(self):
        if self.cancel.is_set():
            raise Cancelled

    def error(self, label, exc, target=None):
        self.result.failed += 1
        if target is None:
            self.discovery_errors += 1
        self.notify("file_error" if target else "error", exc, target)
        self.log(f"[Error] {label}: {exc}")

    def get_projects(self, username):
        seen = set()
        page = 1
        while True:
            self.check_cancel()
            data = self.client.json(
                f"{BASE}/users/{username}/projects.json?album_id=all&page={page}"
            )
            projects = data.get("data")
            if not isinstance(projects, list):
                raise DownloadError("Invalid artist response")
            self.log(f"[{username}] Page {page}, {len(projects)} projects")
            previous = len(seen)
            for project in projects:
                key = project.get("hash_id") if isinstance(project, dict) else None
                if not isinstance(key, str) or not IDENTIFIER.fullmatch(key):
                    raise DownloadError("Invalid project ID")
                if key not in seen:
                    seen.add(key)
                    yield key
            total = data.get("total_count")
            if isinstance(total, int) and len(seen) >= total:
                break
            if len(seen) == previous:
                if projects or isinstance(total, int):
                    raise DownloadError(
                        "Incomplete project list: pagination stopped advancing"
                    )
                break
            page += 1

    def folder(self, username, slug):
        folder = self.root
        if self.sorting != DownloadSorting.ALL_IN_ONE:
            folder /= safe_name(username)
        if self.sorting == DownloadSorting.TITLE_BASED:
            folder /= safe_name(slug)
        if not folder.resolve().is_relative_to(self.root):
            raise DownloadError("Output folder points outside the download directory")
        return folder

    def collect(self):
        done, _ = wait(self.pending, return_when=FIRST_COMPLETED)
        for future in done:
            path, target = self.pending.pop(future)
            try:
                status, path = future.result()
            except Cancelled:
                self.result.cancelled = True
            except Exception as exc:
                self.error(path.name, exc, target)
            else:
                if status == "saved":
                    self.result.saved += 1
                else:
                    self.result.skipped += 1
                self.notify(status, path, target)
                self.log(f"[{status}] {path}")

    def schedule(self, media, folder):
        self.check_cancel()
        path = folder / media.filename
        index = 1

        # The server may return a JPEG for a .webp URL. Reserve the stem
        # before starting workers so different formats cannot overwrite it.
        def output_key(path):
            return str(
                path.with_suffix("") if media.kind == "image" else path
            ).casefold()

        while output_key(path) in self.queued:
            if self.queued[output_key(path)] == media:
                return
            index += 1
            name = Path(media.filename)
            path = folder / f"{name.stem}-{index}{name.suffix}"
        if path.is_symlink():
            raise DownloadError("Refusing to write through a symbolic link")
        while len(self.pending) >= 12:
            self.collect()
            self.check_cancel()
        self.queued[output_key(path)] = media
        pool = self.video_pool if media.kind in ("youtube", "vimeo") else self.pool
        self.pending[pool.submit(save, self.client, media, path)] = path, self.current
        self.notify("queued", path.name)

    def download_project(self, key):
        data = self.client.json(f"{BASE}/projects/{key}.json")
        assets = data.get("assets")
        if not isinstance(assets, list):
            raise DownloadError("Missing project assets")
        folder = self.folder(data["user"]["username"], data.get("slug") or key)
        for asset in assets:
            self.check_cancel()
            try:
                for media in asset_media(asset, self.types, self.client.text):
                    self.schedule(media, folder)
            except INPUT_ERRORS as exc:
                self.error(key, exc)

    def process(self, kind, value):
        if kind == "preview":
            self.log("Marketplace: public previews only")
            html = self.client.text(value)
            folder = self.folder("Marketplace", value.split("/")[5])
            previous = len(self.queued)
            for media in preview_media(html, value, self.types, self.client.text):
                self.schedule(media, folder)
            if len(self.queued) == previous:
                self.error(value, "No matching public previews found")
            return
        keys = self.get_projects(value) if kind == "user" else [value]
        matched = False
        failures = self.discovery_errors
        for key in keys:
            self.check_cancel()
            if any(f.done() for f in self.pending):
                self.collect()
            self.notify("project", key)
            if key not in self.projects:
                previous = len(self.queued)
                try:
                    self.download_project(key)
                except INPUT_ERRORS as exc:
                    self.error(key, exc)
                self.projects[key] = len(self.queued) > previous
            matched |= self.projects[key]
        if not matched and failures == self.discovery_errors:
            self.error(value, "No matching public media found")

    def run(self, usernames):
        seen = set()
        for raw in entries(usernames):
            self.check_cancel()
            self.current = raw
            try:
                target = parse_target(raw)
                if target in seen:
                    continue
                seen.add(target)
                self.log(f"[{target[0]}] {target[1]}")
                self.notify("started")
                self.process(*target)
            except INPUT_ERRORS as exc:
                self.error("Input", exc)
            if not self.cancel.is_set():
                self.notify("listed")
        if not seen and not self.result.failed:
            self.error("Input", "No artists or project URLs provided")

    def download_by_usernames(self, usernames, download_type, download_sorting):
        self.root = Path(self.root_path).expanduser().resolve()
        self.sorting = download_sorting
        self.types = set(TYPES[1:]) if download_type == "all" else {download_type}
        self.result = Result()
        self.discovery_errors = 0
        self.projects = {}
        self.pending = {}
        self.queued = {}
        self.client = HttpClient(
            proxies(read_config(), self.proxy), self.browser, self.log, self.cancel
        )
        self.client.verification = lambda active: self.notify(
            "verify" if active else "verified"
        )
        try:
            with ThreadPoolExecutor(5) as self.pool, ThreadPoolExecutor(
                1
            ) as self.video_pool:
                try:
                    self.run(usernames)
                except (Cancelled, KeyboardInterrupt):
                    self.cancel.set()
                while self.pending:
                    try:
                        self.collect()
                    except KeyboardInterrupt:
                        self.cancel.set()
        finally:
            self.client.close()
        self.result.cancelled = self.cancel.is_set()
        self.log(str(self.result))
        return self.result
