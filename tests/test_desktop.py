"""Exercise real Qt controls and queued worker signals without touching the network."""

import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from app import App
from config import read_config
from core import Core
from http_client import HttpClient, DownloadError, REFUSED_MESSAGE, TIMEOUT_MESSAGE
from tasks import hint, preview, valid_proxy


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


def settle(condition):
    deadline = time.monotonic() + 4
    while not condition():
        assert time.monotonic() < deadline
        QTest.qWait(20)


@pytest.fixture
def window(qt, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def offline(*args):
        raise AssertionError("Unexpected live request")

    monkeypatch.setattr(HttpClient, "text", offline)
    app = App("test")
    app.directory.setText(str(tmp_path / "downloads"))
    app.show()
    qt.processEvents()
    yield app
    app.cancel()
    settle(lambda: app.worker is None)
    app.close()
    app.deleteLater()
    qt.processEvents()


def test_preview_normalizes_deduplicates_and_keeps_line_numbers():
    tasks, duplicates = preview(
        " \n Demo, demo.artstation.com # note\n# test\nhttps://www.artstation.com/artwork/Test，https://www.artstation.com/learning/course"
    )
    assert duplicates == 1
    assert [(t.kind, t.line) for t in tasks.values()] == [
        ("user", 1),
        ("project", 3),
        ("invalid", 3),
    ]


@pytest.mark.parametrize(
    "value,expected",
    [
        ("", True),
        ("http://127.0.0.1:7890", True),
        ("https://proxy:abcd", False),
        ("socks5://user:pass@host:1080", True),
        ("ftp://example.com", False),
        ("http://host:77777", False),
        ("localhost:8080", False),
    ],
)
def test_proxy(value, expected):
    assert valid_proxy(value, True) == expected


def test_connection_hints_are_distinct():
    assert "超时" in hint(TIMEOUT_MESSAGE, True)
    assert "连接被拒绝" in hint(REFUSED_MESSAGE, True)
    assert hint(REFUSED_MESSAGE, False) == REFUSED_MESSAGE


def test_import_review_language_and_clear(window, tmp_path):
    path = tmp_path / "artists.txt"
    path.write_text("Alice\nBob,alice # artist\n", encoding="utf-8-sig")
    window.import_paths([path])
    settle(lambda: window.queue.count() == 2)
    assert window.worker is None
    assert window.duplicates == 1
    assert window.primary.isEnabled()
    window.media.button(2).click()
    window.sorting.setCurrentIndex(1)
    before = window.zh
    window.language.click()
    assert (
        window.zh != before
        and window.media.checkedId() == 2
        and window.sorting.currentIndex() == 1
    )
    assert window.queue.count() == 2
    assert read_config()["Settings"]["type"] == "video"
    window.clear.click()
    settle(lambda: window.queue.count() == 0)
    assert not window.primary.isEnabled()


def test_invalid_link_can_be_located(window):
    window.editor.setPlainText("test\nhttps://invalid.example/test")
    window.parse()
    assert not window.primary.isEnabled()
    window.activate_task(window.queue.item(1))
    assert "invalid.example" in window.editor.textCursor().selectedText()
    window.start()
    assert window.worker is None


def test_minimum_layout_and_toggle(window):
    for _ in range(2):
        window.resize(840, 590)
        window.qt.processEvents()
        assert window.editor.geometry().bottom() < window.paste.geometry().top()
        assert window.browser.geometry().bottom() < window.primary.geometry().top()
        assert window.browser.geometry().right() < window.browser_info.geometry().left()
        checked = window.browser.isChecked()
        window.browser.click()
        assert window.browser.isChecked() != checked
        window.language.click()


def test_cancel_and_retry(window, monkeypatch):
    def wait_for_stop(self, targets, *args):
        self.progress(targets[0], "started", "")
        self.progress(targets[0], "verify", "")
        self.cancel.wait(3)

    monkeypatch.setattr(Core, "download_by_usernames", wait_for_stop)
    window.editor.setPlainText("first,second")
    window.parse()
    window.primary.click()
    assert window.editor.isReadOnly()
    assert not window.network.isEnabled()
    settle(lambda: window.verifying)
    QTest.keyClick(window, Qt.Key_Escape)
    settle(lambda: window.worker is None)
    assert not window.editor.isReadOnly()
    assert window.retry.isVisible()
    assert all(t.state == "cancelled" for t in window.tasks.values())


def test_async_failure_logs_and_selective_retry(window, monkeypatch):
    calls = []

    def projects(self, url):
        key = url.split("/")[-1].split(".")[0]
        calls.append(key)
        if key == "Bad" and calls.count("Bad") == 1:
            raise DownloadError("HTTP 404")
        return {
            "user": {"username": "artist"},
            "slug": key,
            "assets": [{"image_url": f"https://cdna.artstation.com/{key}.jpg"}],
        }

    def save(client, media, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        return "saved", path

    monkeypatch.setattr(HttpClient, "json", projects)
    monkeypatch.setattr("core.save", save)
    window.editor.setPlainText(
        "https://www.artstation.com/artwork/Good\nhttps://www.artstation.com/artwork/Bad"
    )
    window.start()
    settle(lambda: window.worker is None)
    good, bad = window.tasks.values()
    assert good.saved == 1 and good.state == "done"
    assert bad.state == "failed" and bad.errors == 1
    window.history.click()
    window.only_errors.click()
    assert window.output.toPlainText() == "[Error] Bad: HTTP 404"
    window.logs.close()
    window.retry.click()
    settle(lambda: window.worker is None)
    assert calls == ["Good", "Bad", "Bad"]
    assert all(
        task.state == "done" and task.saved == 1 for task in window.tasks.values()
    )
    assert not window.retry.isVisible() and window.open_dir.isEnabled()


def test_worker_exception_restores_controls(window, monkeypatch):
    def fail(*args):
        raise OSError("write error")

    monkeypatch.setattr(Core, "download_by_usernames", fail)
    window.editor.setPlainText("demo")
    window.start()
    settle(lambda: window.worker is None)
    assert window.tasks["demo"].reason == "write error"
    assert window.retry.isVisible() and window.primary.isEnabled()


def test_clean_invalid_inputs_is_undoable(window):
    text = "alice, alice # demo\nhttps://wrong.invalid/a\nbob"
    window.editor.setPlainText(text)
    window.parse()
    assert window.clean.isVisible()
    window.clean.click()
    assert window.editor.toPlainText() == "alice\nbob"
    assert window.primary.isEnabled()
    window.editor.undo()
    assert window.editor.toPlainText() == text


def test_close_stops_active_worker(window, monkeypatch):
    def wait_for_stop(self, targets, *args):
        self.cancel.wait(2)

    monkeypatch.setattr(Core, "download_by_usernames", wait_for_stop)
    window.editor.setPlainText("demo")
    window.start()
    window.close()
    assert window.worker.cancel.is_set()
    settle(lambda: not window.isVisible() and window.worker is None)
