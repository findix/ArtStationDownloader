"""Read public ArtStation pages in a visible, isolated Chromium window."""

import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import unquote, urlsplit

import requests
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from http_client import (
    Cancelled,
    DownloadError,
    PROXY_MESSAGE,
    REFUSED_MESSAGE,
    TIMEOUT_MESSAGE,
    check_destination,
    check_status,
)


def navigation_error(code):
    return {
        "net::ERR_CONNECTION_TIMED_OUT": TIMEOUT_MESSAGE,
        "net::ERR_TIMED_OUT": TIMEOUT_MESSAGE,
        "net::ERR_CONNECTION_REFUSED": REFUSED_MESSAGE,
        "net::ERR_PROXY_CONNECTION_FAILED": PROXY_MESSAGE,
    }.get(code, "Browser unavailable. Check network and proxy settings")


def executable():
    if sys.platform == "darwin":
        for name in ("Google Chrome", "Microsoft Edge", "Chromium"):
            for root in (Path("/Applications"), Path.home() / "Applications"):
                path = root / f"{name}.app/Contents/MacOS/{name}"
                if path.is_file():
                    return path
    elif os.name == "nt":
        for name in (
            "Google/Chrome/Application/chrome.exe",
            "Microsoft/Edge/Application/msedge.exe",
        ):
            for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                if base := os.getenv(key):
                    path = Path(base) / name
                    if path.is_file():
                        return path
    else:
        for name in ("google-chrome", "microsoft-edge", "chromium", "chromium-browser"):
            if path := shutil.which(name):
                return Path(path)
    raise DownloadError(
        "Cannot launch browser. Install Chrome or Edge or disable Browser mode"
    )


class Browser:
    def __init__(self, client):
        self.client = client
        self.socket = None
        self.process = None
        self.profile = None
        self.serial = 0
        self.auth = None

    def start(self):
        program = executable()
        args = [
            str(program),
            "--no-first-run",
            "--no-default-browser-check",
            "--remote-debugging-port=0",
        ]
        if address := self.client.proxies.get("https"):
            proxy = urlsplit(address)
            if not proxy.hostname or proxy.scheme not in ("http", "https", "socks5"):
                raise DownloadError("Invalid browser proxy URL")
            args.append(
                f"--proxy-server={proxy.scheme}://{proxy.netloc.rsplit('@',1)[-1]}"
            )
            if proxy.username:
                self.auth = {
                    "username": unquote(proxy.username),
                    "password": unquote(proxy.password or ""),
                }
        self.profile = TemporaryDirectory(
            prefix="artstation-", ignore_cleanup_errors=True
        )
        args += [f"--user-data-dir={self.profile.name}", "about:blank"]
        self.process = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        port_file = Path(self.profile.name) / "DevToolsActivePort"
        deadline = monotonic() + 15
        with requests.Session() as local:
            local.trust_env = False
            while monotonic() < deadline and self.process.poll() is None:
                if self.client.cancel.wait(0.1):
                    raise Cancelled
                if not port_file.exists():
                    continue
                lines = port_file.read_text().splitlines()
                if len(lines) < 2:
                    continue
                host = f"127.0.0.1:{int(lines[0])}"
                try:
                    tabs = local.get(f"http://{host}/json/list", timeout=1).json()
                except requests.RequestException:
                    continue
                for tab in tabs:
                    if tab["type"] == "page" and tab["url"] == "about:blank":
                        self.socket = connect(
                            f"ws://{host}/devtools/page/{tab['id']}",
                            proxy=None,
                            max_size=32 * 1024 * 1024,
                            open_timeout=3,
                            close_timeout=1,
                        )
                        self.send("Network.enable")
                        self.send("Page.enable")
                        if self.auth:
                            self.send("Fetch.enable", handleAuthRequests=True)
                        return
        raise DownloadError(
            "Cannot launch browser. Check Chrome or Edge and proxy settings"
        )

    def close(self):
        if self.socket:
            try:
                self.send("Browser.close")
            except (OSError, WebSocketException):
                pass
            self.socket.close()
        if self.process:
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        if self.profile:
            self.profile.cleanup()

    def send(self, method, **params):
        self.serial += 1
        self.socket.send(
            json.dumps({"id": self.serial, "method": method, "params": params})
        )
        return self.serial

    def read(self, url):
        self.verifying = False
        try:
            if not self.socket:
                self.start()
            return self.navigate(url)
        except (OSError, WebSocketException, KeyError, ValueError) as exc:
            raise DownloadError(
                "Browser unavailable, closed or navigation timed out"
            ) from exc
        finally:
            if self.verifying and self.client.verification:
                self.client.verification(False)

    def navigate(self, url):
        deadline = monotonic() + 30
        navigate = self.send("Page.navigate", url=url)
        frame = pending = request = body = document = html = None
        metadata = urlsplit(url).path.endswith(".json")
        authenticated = set()
        while monotonic() < deadline:
            if self.client.cancel.is_set():
                raise Cancelled
            try:
                message = json.loads(self.socket.recv(timeout=0.3))
            except TimeoutError:
                continue
            method = message.get("method")
            data = message.get("params", {})
            if message.get("id") == navigate and (
                "error" in message or message["result"].get("errorText")
            ):
                raise DownloadError(
                    navigation_error(message.get("result", {}).get("errorText"))
                )
            if document and message.get("id") == document:
                root = message["result"]["root"]
                check_destination(url, root["documentURL"])
                html = self.send("DOM.getOuterHTML", nodeId=root["nodeId"])
            if html and message.get("id") == html:
                return message["result"]["outerHTML"]
            if body and message.get("id") == body:
                result = message["result"]
                if result.get("base64Encoded"):
                    return base64.b64decode(result["body"]).decode("utf-8-sig")
                return result["body"]
            if method == "Fetch.requestPaused":
                self.send("Fetch.continueRequest", requestId=data["requestId"])
            elif method == "Fetch.authRequired":
                key = data["requestId"]
                answer = {"response": "CancelAuth"}
                if (
                    self.auth
                    and data["authChallenge"]["source"] == "Proxy"
                    and key not in authenticated
                ):
                    authenticated.add(key)
                    answer = {"response": "ProvideCredentials", **self.auth}
                self.send(
                    "Fetch.continueWithAuth",
                    requestId=key,
                    authChallengeResponse=answer,
                )
            elif (
                method == "Network.requestWillBeSent"
                and data.get("type") == "Document"
                and data["request"]["url"] == url
            ):
                frame = data["frameId"]
                # A refused connection can fail before responseReceived.
                pending = data.get("requestId")
            elif (
                method == "Network.responseReceived"
                and frame
                and data.get("frameId") == frame
                and data["type"] == "Document"
            ):
                response = data["response"]
                final = response["url"]
                check_destination(url, final)
                if urlsplit(final).hostname != urlsplit(url).hostname:
                    raise DownloadError("Unexpected browser redirect")
                headers = {k.lower(): v for k, v in response["headers"].items()}
                if headers.get("cf-mitigated") == "challenge":
                    pending = None
                    if not self.verifying:
                        self.verifying = True
                        deadline = monotonic() + 120
                        self.client.log(
                            "Complete verification in the browser within 2 minutes."
                        )
                        if self.client.verification:
                            self.client.verification(True)
                    continue
                check_status(response["status"])
                if (
                    urlsplit(final).path != urlsplit(url).path
                    and "/marketplace/p/" not in url
                ):
                    raise DownloadError("Unexpected browser redirect")
                request = data["requestId"]
            elif method == "Page.loadEventFired" and request and not metadata:
                document = self.send("DOM.getDocument", depth=0)
            elif (
                method == "Network.loadingFinished"
                and metadata
                and request
                and data["requestId"] == request
            ):
                body = self.send("Network.getResponseBody", requestId=request)
            elif (
                method == "Network.loadingFailed"
                and data.get("requestId")
                and data["requestId"] in (pending, request)
            ):
                raise DownloadError(navigation_error(data.get("errorText")))
        raise DownloadError(
            "Browser verification timed out"
            if self.verifying
            else "Browser navigation timed out"
        )
