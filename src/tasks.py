"""Presentation state independent of Qt, the network and the file system."""

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from targets import entries, parse_target


@dataclass
class Task:
    raw: str
    kind: str
    name: str
    line: int
    state: str = "ready"
    queued: int = 0
    saved: int = 0
    skipped: int = 0
    errors: int = 0
    file_errors: int = 0
    reason: str = ""
    project: str = ""
    folder: Path | None = None
    listed: bool = False

    @property
    def finished(self):
        return self.saved + self.skipped + self.file_errors

    def update(self, action, detail):
        if action == "started":
            self.state = "active"
        elif action == "project":
            self.project = detail
        elif action == "queued":
            self.queued += 1
        elif action == "listed":
            self.listed = True
        elif action in ("error", "file_error"):
            self.file_errors += int(action == "file_error")
            self.errors += 1
            self.reason = detail
        elif action in ("saved", "skipped"):
            if action == "saved":
                self.saved += 1
            else:
                self.skipped += 1
            self.folder = Path(detail).parent
        if self.listed and self.finished == self.queued:
            self.state = "failed" if self.errors else "done"

    def finish(self, cancelled):
        if self.errors:
            self.state = "failed"
        elif self.state != "done":
            self.state = "cancelled" if cancelled else "done"


def preview(text):
    tasks = {}
    seen = set()
    duplicates = 0
    for number, line in enumerate(text.splitlines()):
        for raw in entries([line]):
            try:
                kind, value = parse_target(raw)
            except ValueError as exc:
                tasks[raw] = Task(
                    raw, "invalid", raw, number, "invalid", reason=str(exc)
                )
                continue
            if kind == "preview":
                value = urlsplit(value).path.split("/")[3]
            key = kind, value
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            tasks[raw] = Task(raw, kind, value, number)
    return tasks, duplicates


def valid_proxy(value, browser):
    if not value:
        return True
    try:
        parsed = urlsplit(value)
        schemes = (
            {"http", "https", "socks5"}
            if browser
            else {"http", "https", "socks5", "socks5h", "socks4", "socks4a"}
        )
        return bool(
            parsed.hostname
            and parsed.scheme in schemes
            and parsed.path in ("", "/")
            and not parsed.query
            and not parsed.fragment
            and parsed.port != 0
            and not any(c.isspace() for c in value)
        )
    except ValueError:
        return False


def hint(reason, zh):
    if not zh:
        return reason
    for fragment, message in (
        ("Learning", "课程视频暂不支持，请在课程页查看离线选项"),
        ("HTTP 403", "访问被拒绝，请开启浏览器模式并完成验证"),
        ("HTTP 404", "找不到作者、作品或文件，请检查链接"),
        ("HTTP 429", "请求过于频繁，请稍后重试"),
        ("TLS", "证书校验失败，请检查系统时间和代理"),
        ("Proxy", "代理连接失败，请检查地址与端口"),
        ("timed out", "请求超时，请检查网络后重试"),
        ("Connection refused", "连接被拒绝，请检查服务是否运行及代理地址和端口"),
        ("proxy settings", "连接失败，请检查网络和代理设置"),
        ("Browser unavailable", "浏览器已关闭或无法访问页面"),
        ("Cannot launch", "无法启动浏览器，请安装 Chrome 或 Edge"),
        ("No matching", "未找到匹配内容，请检查媒体类型"),
        ("redirected", "商品已跳转，请到作者商店查看"),
        ("Provider denied", "视频平台拒绝访问或要求登录"),
        ("Existing file", "已有文件格式异常，请查看日志"),
        ("Expected JSON", "站点未返回作品数据，请尝试浏览器模式"),
        ("ArtStation", "请输入 ArtStation 作者名、主页或作品链接"),
    ):
        if fragment in reason:
            return message
    return reason
