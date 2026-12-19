import json
from pathlib import Path
from threading import Event

import pytest
import requests

from ArtStationDownloader import main
from config import proxies, read_config, save_config
from core import Core, DownloadSorting
from http_client import HttpClient, DownloadError, check_destination
from media import Media, asset_media, preview_media
from storage import save
from targets import BASE, parse_target, safe_name

CDN = "https://cdna.artstation.com"
IMAGE = CDN + "/large/painting.webp?t=1"
JPEG = b"\xff\xd8\xff" + b"pixels"
VIDEO = b"\x00\x00\x00\x20ftypisom"


@pytest.fixture(autouse=True)
def offline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def reject(*args, **kwargs):
        pytest.fail("Unexpected network call")

    monkeypatch.setattr(requests.Session, "get", reject)


def response(url, data, status=200, **headers):
    resp = requests.Response()
    resp.url = url
    resp.status_code = status
    resp._content = data if isinstance(data, bytes) else json.dumps(data).encode()
    resp._content_consumed = True
    resp.headers.update(headers)
    return resp


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Artist_2", ("user", "artist_2")),
        ("artist.artstation.com/projects/", ("user", "artist")),
        (BASE + "/ArtIST/albums/all?test=1", ("user", "artist")),
        (BASE + "/artwork/Q7jn8/?test=1", ("project", "Q7jn8")),
        ("https://abc.artstation.com/projects/Q7jn8", ("project", "Q7jn8")),
        (
            BASE + "/marketplace/p/123/name?query=123",
            ("preview", BASE + "/marketplace/p/123/name"),
        ),
    ],
)
def test_inputs(raw, expected):
    assert parse_target(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "https://elsewhere.com/name",
        "../../root",
        BASE + "/marketplace/p/abc/..",
        BASE + "/alice/likes",
        "https://evil@www.artstation.com/alice",
    ],
)
def test_invalid_targets(raw):
    with pytest.raises(ValueError):
        parse_target(raw)


@pytest.mark.parametrize(
    "path",
    [
        "/learning/instructors/alex_castaneda",
        "/goodbyekitty137/learning",
        "/learning/courses/jAL/test/chapters/zYXM/part-1",
    ],
)
def test_learning_is_not_a_portfolio(path, capsys):
    assert main(["-u", BASE + path, "-t", "video", "-d", "out"]) == 1
    assert "Learning" in capsys.readouterr().out
    assert not Path("out").exists()


def test_names():
    assert safe_name("../a:b*") == "_a_b_"
    assert safe_name("CON.jpeg") == "_CON.jpeg"
    assert safe_name("..") == "untitled"
    assert len(safe_name("图" * 200 + ".jpg").encode()) <= 180


def test_config_preserves_proxy_and_legacy_path():
    Path("config.ini").write_text(
        "[Paths]\nroot_path = C:/作品\n[Proxy]\nhttps = http://user:p%20@host:81\n",
        encoding="utf-8",
    )
    config = read_config()
    assert config["Settings"]["root_path"] == "C:/作品"
    save_config(config)
    assert proxies(read_config()) == {"https": "http://user:p%20@host:81"}
    assert proxies(config, "http://local:8000")["https"] == "http://local:8000"


def test_cli_batch_pagination_reuse_and_fallback(monkeypatch, capsys):
    calls = []

    def get(self, url, **kwargs):
        assert kwargs["proxies"]["https"] == "http://localhost:8000"
        assert kwargs["timeout"] and kwargs["stream"]
        calls.append(url)
        if "projects.json" in url:
            key = "A" if url.endswith("page=1") else "B"
            return response(url, {"total_count": 2, "data": [{"hash_id": key}]})
        if url.endswith(".json"):
            key = url.split("/")[-1][0]
            return response(
                url,
                {
                    "slug": key,
                    "user": {"username": "art"},
                    "assets": [{"image_url": IMAGE}],
                },
            )
        if "/4k/" in url:
            return response(url, b"", 404)
        return response(url, JPEG)

    monkeypatch.setattr(requests.Session, "get", get)
    Path("list.txt").write_text(
        "# comment\n Art # hello\n\n ART，art.artstation.com\n", encoding="utf-8-sig"
    )
    args = [
        "-f",
        "list.txt",
        "-d",
        "out",
        "--proxy",
        "http://localhost:8000",
        "-u",
        BASE + "/artwork/A",
    ]
    assert main(args) == 0
    assert calls.count(BASE + "/projects/A.json") == 1
    assert calls.count(IMAGE) == 2
    assert Path("out/art/B/painting.jpg").read_bytes() == JPEG
    assert main(args) == 0
    assert calls.count(IMAGE) == 2
    assert "2 skipped, 0 errors" in capsys.readouterr().out


@pytest.mark.parametrize(
    "error, message",
    [
        (requests.exceptions.ProxyError("secret"), "Proxy"),
        (requests.exceptions.SSLError("secret"), "TLS"),
        (requests.Timeout("secret"), "timed out"),
        (requests.ConnectionError("secret [WinError 10060] 连接超时"), "timed out"),
        (requests.ConnectionError("secret [WinError 10061] 拒绝连接"), "refused"),
        (requests.ConnectionError("secret [Errno 61] Connection refused"), "refused"),
        (requests.exceptions.ProxyError("secret [WinError 10061]"), "Proxy"),
        (requests.ConnectionError("secret"), "Connection failed"),
        (403, "--browser"),
        (429, "Rate limited"),
        (404, "not found"),
        (200, "JSON"),
    ],
)
def test_diagnostics(monkeypatch, capsys, error, message):
    def get(self, url, **kwargs):
        if isinstance(error, Exception):
            raise error
        return response(url, b"<html>secret</html>", error)

    monkeypatch.setattr(requests.Session, "get", get)
    assert main(["-u", "test", "-d", "out"]) == 1
    out = capsys.readouterr().out
    assert message in out and "secret" not in out and "1 error" in out


def test_repeated_page_stops(monkeypatch):
    core = Core()
    core.client = HttpClient({}, False, print, Event())
    monkeypatch.setattr(
        core.client,
        "json",
        lambda url: {"data": [{"hash_id": "abc"}], "total_count": 2},
    )
    pages = core.get_projects("artist")
    assert next(pages) == "abc"
    with pytest.raises(DownloadError, match="pagination"):
        next(pages)


def test_failed_project_does_not_abort_batch(monkeypatch):
    def get(self, url, **kwargs):
        if "/projects/B" in url:
            return response(url, {}, 404)
        if "/projects/" in url:
            return response(
                url,
                {
                    "slug": "..",
                    "user": {"username": "a"},
                    "assets": [
                        {"image_url": IMAGE},
                        {"image_url": CDN + "/other/painting.jpg"},
                    ],
                },
            )
        return response(url, JPEG)

    monkeypatch.setattr(requests.Session, "get", get)
    core = Core()
    core.root_path = "out"
    result = core.download_by_usernames(
        [BASE + "/artwork/B", BASE + "/artwork/A"], "image", DownloadSorting.ALL_IN_ONE
    )
    assert result.saved == 2 and result.failed == 1 and result.exit_code == 1
    assert {p.name for p in Path("out").iterdir()} == {"painting.jpg", "painting-2.jpg"}


@pytest.mark.parametrize(
    "data,status,headers",
    [
        (b"", 200, {}),
        (JPEG, 500, {}),
        (JPEG, 200, {"Content-Length": "3000"}),
        (b"<html>", 200, {}),
        (JPEG, 200, {"Content-Type": "text/html"}),
    ],
)
def test_bad_download_leaves_no_file(data, status, headers, monkeypatch):
    monkeypatch.setattr(
        requests.Session,
        "get",
        lambda self, url, **kw: response(url, data, status, **headers),
    )
    client = HttpClient({}, False, print, Event())
    with pytest.raises(DownloadError):
        save(client, Media("image", IMAGE), Path("painting.webp"))
    assert not list(Path.cwd().iterdir())
    client.close()


def test_cancel_before_start():
    core = Core()
    core.root_path = "out"
    core.cancel.set()
    assert (
        core.download_by_usernames(
            ["user"], "all", DownloadSorting.TITLE_BASED
        ).exit_code
        == 130
    )


def test_mview_and_video_filters():
    asset = {
        "image_url": IMAGE,
        "player_embedded": '<iframe src="/embed/123"></iframe>',
    }

    def fetch(url):
        assert url == BASE + "/embed/123"
        return f"""marmoset.embed("{CDN}/scene.mview?123", 800);
        <video><source size="360" src="{CDN}/preview.mp4">
        <source size="1080" src="{CDN}/full.mp4"></video>"""

    assert list(asset_media(asset, {"video"}, fetch)) == [
        Media("video", CDN + "/full.mp4")
    ]
    assert list(asset_media(asset, {"mview"}, fetch)) == [
        Media("mview", CDN + "/scene.mview?123")
    ]
    assert list(asset_media(asset, {"image"}, None)) == [Media("image", IMAGE)]


def test_preview_redirect_and_embeds():
    url = BASE + "/marketplace/p/abc/demo"
    with pytest.raises(DownloadError, match="redirected"):
        check_destination(url, BASE + "/author/store")
    html = f"""<meta property="og:image" content="{IMAGE}">
    <iframe src="//www.youtube.com/embed/abc_xYz-012?start=50"></iframe>
    <iframe src="https://player.vimeo.com/video/1289?dnt=1"></iframe>
    <iframe src="https://evil.com/embed/example"></iframe>"""
    assert list(preview_media(html, url, {"video"}, None)) == [
        Media("youtube", "abc_xYz-012"),
        Media("vimeo", "1289"),
    ]


@pytest.mark.parametrize("ffmpeg", [True, False])
def test_external_video_quality_and_filename(monkeypatch, ffmpeg):
    import yt_dlp

    monkeypatch.setattr("storage.shutil.which", lambda _: ffmpeg)

    class Provider:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def download(self, urls):
            assert ("bestvideo" in self.options["format"]) == ffmpeg
            assert self.options["proxy"] == "http://localhost:8080"
            assert urls == ["https://www.youtube.com/watch?v=abc_xYz-012"]
            Path(self.options["outtmpl"] % {"ext": "mp4"}).write_bytes(VIDEO)

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Provider)
    client = HttpClient({"https": "http://localhost:8080"}, False, print, Event())
    video = Media("youtube", "abc_xYz-012")
    path = Path(video.filename)
    assert save(client, video, path) == ("saved", path)
    assert path.read_bytes() == VIDEO
    assert save(client, video, path) == ("skipped", path)


def test_cancel_mid_download(monkeypatch):
    from http_client import Cancelled

    event = Event()

    def chunks(_):
        yield JPEG
        event.set()
        yield b"rest"

    def get(self, url, **kwargs):
        r = response(url, b"")
        r.iter_content = chunks
        return r

    monkeypatch.setattr(requests.Session, "get", get)
    client = HttpClient({}, False, print, event)
    with pytest.raises(Cancelled):
        save(client, Media("image", IMAGE), Path("test.jpg"))
    client.close()
    assert not list(Path.cwd().iterdir())


def test_existing_invalid_file_preserved():
    client = HttpClient({}, False, print, Event())
    path = Path("art.jpg")
    path.write_bytes(b"<html>old error</html>")
    with pytest.raises(DownloadError, match="Existing file"):
        save(client, Media("image", IMAGE), path)
    assert path.read_bytes() == b"<html>old error</html>"


def test_direct_media_and_username_folder(monkeypatch):
    def get(self, url, **kwargs):
        if url.endswith(".json"):
            return response(
                url,
                {
                    "user": {"username": "artist"},
                    "slug": "work",
                    "assets": [
                        {
                            "video_url": CDN + "/movie.mp4",
                            "image_url": IMAGE,
                            "mview_url": CDN + "/scene.mview",
                        }
                    ],
                },
            )
        if url.endswith("mp4"):
            return response(url, VIDEO)
        if url.endswith(".mview"):
            return response(url, b"thumbnail.jpg\x00image/jpeg")
        pytest.fail("Unexpected image request")

    monkeypatch.setattr(requests.Session, "get", get)
    for kind in ["video", "mview"]:
        assert (
            main(
                [
                    "-u",
                    BASE + "/artwork/abc",
                    "-d",
                    "out",
                    "-t",
                    kind,
                    "-s",
                    "USERNAME_BASED",
                ]
            )
            == 0
        )
    assert sorted(p.name for p in Path("out/artist").iterdir()) == [
        "movie.mp4",
        "scene.mview",
    ]


def test_malformed_project_does_not_hide_success(monkeypatch):
    def get(self, url, **kwargs):
        if "/projects/" in url:
            return response(
                url,
                {
                    "user": {"username": "artist"},
                    "slug": "work",
                    "assets": [
                        None,
                        {"image_url": "https://elsewhere.com/evil.jpg"},
                        {"image_url": IMAGE},
                    ],
                },
            )
        return response(url, JPEG)

    monkeypatch.setattr(requests.Session, "get", get)
    core = Core()
    core.root_path = "out"
    result = core.download_by_usernames(
        [BASE + "/artwork/abc"], "all", DownloadSorting.TITLE_BASED
    )
    assert result.saved == 1 and result.failed == 2 and result.exit_code == 1


def test_missing_cli_arguments():
    with pytest.raises(SystemExit) as exc:
        main(["-u", "artist"])
    assert exc.value.code == 2


def test_provider_denial_preserves_no_partial_file(monkeypatch):
    from unittest.mock import MagicMock
    import yt_dlp

    provider = MagicMock()
    provider.return_value.__enter__.return_value.download.side_effect = RuntimeError(
        "blocked private details"
    )
    monkeypatch.setattr(yt_dlp, "YoutubeDL", provider)
    client = HttpClient({}, False, print, Event())
    video = Media("vimeo", "1289")
    with pytest.raises(DownloadError, match="Provider denied access") as error:
        save(client, video, Path(video.filename))
    assert "private details" not in str(error.value)
    assert not list(Path.cwd().iterdir())


@pytest.mark.parametrize("kind", ["mview", "video"])
def test_unexpected_extensions(kind):
    with pytest.raises(DownloadError):
        _ = Media(kind, CDN + "/data.exe").filename
