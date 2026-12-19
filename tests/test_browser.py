import json
from threading import Event
from unittest.mock import Mock

import pytest

from browser import Browser
from http_client import HttpClient, DownloadError, Cancelled
from targets import BASE

URL = BASE + "/projects/123.json"


def event(method, **params):
    return json.dumps({"method": method, "params": params})


def document(headers, status, url=URL):
    return event(
        "Network.responseReceived",
        frameId="main",
        type="Document",
        requestId="id",
        response={"status": status, "url": url, "headers": headers},
    )


@pytest.fixture
def browser():
    client = HttpClient({}, True, lambda _: None, Event())
    client.verification = Mock()
    page = Browser(client)
    page.socket = Mock()
    page.start_request = event(
        "Network.requestWillBeSent",
        type="Document",
        request={"url": URL},
        frameId="main",
    )
    return page


def test_manual_verification(browser):
    browser.socket.recv.side_effect = [
        browser.start_request,
        document({"Cf-Mitigated": "challenge"}, 403),
        document({}, 200),
        event("Network.loadingFinished", requestId="id"),
        json.dumps({"id": 2, "result": {"body": '{"assets":[]}'}}),
    ]
    assert browser.read(URL) == '{"assets":[]}'
    assert [call.args for call in browser.client.verification.call_args_list] == [
        (True,),
        (False,),
    ]


def test_browser_cancel(browser):
    browser.socket.recv.side_effect = [
        browser.start_request,
        document({"cf-mitigated": "challenge"}, 403),
    ]
    browser.client.verification.side_effect = lambda active: browser.client.cancel.set()
    with pytest.raises(Cancelled):
        browser.read(URL)
    browser.client.verification.assert_called_with(False)


def test_no_proxy_auth_for_site(browser):
    browser.auth = {"username": "example", "password": "secret"}
    browser.socket.recv.side_effect = [
        browser.start_request,
        event("Fetch.authRequired", requestId="1", authChallenge={"source": "Server"}),
        document({}, 403),
    ]
    with pytest.raises(DownloadError, match="403"):
        browser.read(URL)
    assert "secret" not in str(browser.socket.send.call_args_list)
    assert "CancelAuth" in str(browser.socket.send.call_args_list)


def test_browser_rejects_external_redirect(browser):
    browser.socket.recv.side_effect = [
        browser.start_request,
        document({}, 200, "https://example.org/"),
    ]
    with pytest.raises(DownloadError, match="redirect"):
        browser.read(URL)


def test_rendered_player(browser):
    url = BASE + "/embed/123"
    browser.socket.recv.side_effect = [
        event(
            "Network.requestWillBeSent",
            type="Document",
            request={"url": url},
            frameId="main",
        ),
        document({}, 200, url),
        event("Page.loadEventFired"),
        json.dumps({"id": 2, "result": {"root": {"documentURL": url, "nodeId": 42}}}),
        json.dumps({"id": 3, "result": {"outerHTML": "<video></video>"}}),
    ]
    assert browser.read(url) == "<video></video>"
