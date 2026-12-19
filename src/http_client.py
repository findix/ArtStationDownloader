"""Network transport. Only metadata may need an interactive browser."""

import json
import threading
from contextlib import ExitStack, contextmanager
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class DownloadError(Exception):
    pass


class Cancelled(Exception):
    pass


def check_status(code):
    if code == 200:
        return
    message = {
        401: "Access requires authentication",
        403: "Access denied. Try Browser mode (--browser) and complete verification if prompted",
        404: "Artist, project or file not found",
        429: "Rate limited. Please try again later",
    }.get(code, "Unexpected response from server")
    raise DownloadError(f"HTTP {code}: {message}")


def check_destination(url, final):
    expected = urlsplit(url)
    if expected.path.startswith("/marketplace/p/"):
        actual = urlsplit(final)
        if (
            actual.hostname != expected.hostname
            or actual.path.split("/")[:4] != expected.path.split("/")[:4]
        ):
            raise DownloadError(
                "Product redirected away from Marketplace. Check the artist's store for availability"
            )


TIMEOUT_MESSAGE = "Connection timed out. Check your network and proxy settings"
REFUSED_MESSAGE = "Connection refused. Check the server and proxy address and port"
PROXY_MESSAGE = "Proxy connection failed. Check proxy address and port"


def network_error(exc):
    if isinstance(exc, requests.exceptions.SSLError):
        return "TLS verification failed. Check your clock, CA certificates and proxy"
    if isinstance(exc, requests.exceptions.ProxyError):
        return PROXY_MESSAGE
    detail = str(exc).lower()
    if isinstance(exc, requests.Timeout) or "timed out" in detail:
        return TIMEOUT_MESSAGE
    if isinstance(exc, requests.ConnectionError):
        # urllib3 wraps localized Windows errors. Never echo URLs or credentials.
        if "[winerror 10060]" in detail:
            return TIMEOUT_MESSAGE
        if "[winerror 10061]" in detail or "connection refused" in detail:
            return REFUSED_MESSAGE
        return "Connection failed. Check network, firewall and proxy settings"
    return f"Request failed ({type(exc).__name__})"


class HttpClient:
    def __init__(self, proxies, browser, log, cancel):
        self.proxies = proxies
        self.browser = browser
        self.log = log
        self.cancel = cancel
        self._local = threading.local()
        self._stack = ExitStack()
        self._page = None
        self.verification = None

    def close(self):
        self._stack.close()

    def _session(self):
        if not hasattr(self._local, "session"):
            session = requests.Session()
            self._stack.callback(session.close)
            retry = Retry(
                total=2,
                backoff_factor=0.5,
                status_forcelist=(500, 502, 503, 504),
                respect_retry_after_header=False,
                raise_on_status=False,
            )
            session.mount("https://", HTTPAdapter(max_retries=retry))
            self._local.session = session
        return self._local.session

    @contextmanager
    def get(self, url):
        try:
            with self._session().get(
                url, stream=True, timeout=(6, 25), proxies=self.proxies.copy()
            ) as response:
                yield response
        except requests.RequestException as exc:
            raise DownloadError(network_error(exc)) from exc

    def text(self, url):
        if self.browser:
            if self._page is None:
                from browser import Browser

                self._page = Browser(self)
                self._stack.callback(self._page.close)
            return self._page.read(url)
        with self.get(url) as response:
            check_status(response.status_code)
            check_destination(url, response.url)
            return response.content.decode("utf-8-sig")

    def json(self, url):
        try:
            data = json.loads(self.text(url))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise DownloadError(
                "Expected JSON. Check site access or try --browser"
            ) from exc
        if not isinstance(data, dict):
            raise DownloadError("Invalid project response")
        return data
