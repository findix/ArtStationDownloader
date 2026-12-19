#!/usr/bin/env python
"""ArtStation Downloader. Copyright 2018 Sean Feng."""

import argparse
from configparser import Error
import sys

from options import DownloadSorting, TYPES
from targets import lines

__version__ = "0.4.0"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        try:
            from app import App
        except ImportError as exc:
            raise SystemExit(
                f"GUI unavailable ({exc}). Install PySide6-Essentials or use -u and -d."
            ) from exc
        App(version=__version__).run()
        return 0

    if argv == ["--self-test"]:
        # Exercise the actual frozen libraries without a network request.
        from app import App
        import ssl
        import certifi
        from browser import Browser
        from core import Core
        from yt_dlp import YoutubeDL

        ssl.create_default_context(cafile=certifi.where())
        window = App(__version__)
        window.editor.setPlainText("demo, demo")
        window.parse()
        window.show()
        window.qt.processEvents()
        ok = window.queue.count() == 1 and window.primary.isEnabled()
        window.close()
        with YoutubeDL({"quiet": True}) as dl:
            for site, url in (
                ("Youtube", "https://www.youtube.com/watch?v=abc_xYz-012"),
                ("Vimeo", "https://player.vimeo.com/video/12345678"),
            ):
                if not dl.get_info_extractor(site).suitable(url):
                    return 1
            return 0 if ok else 1

    parser = argparse.ArgumentParser(
        prog="ArtStationDownloader",
        description="Download public ArtStation portfolio media. Run without arguments for the GUI.",
    )
    parser.add_argument(
        "--version", action="version", version="%(prog)s " + __version__
    )
    parser.add_argument(
        "-u",
        "--username",
        nargs="+",
        help="Artists, projects or Marketplace product links",
    )
    parser.add_argument("-f", "--file", help="UTF-8 list of artists or links")
    parser.add_argument("-d", "--directory", help="Output directory")
    parser.add_argument("-t", "--type", choices=TYPES, default="all")
    parser.add_argument(
        "-s",
        "--sorting",
        choices=list(DownloadSorting.__members__),
        default="TITLE_BASED",
    )
    parser.add_argument(
        "--proxy", help="Override config.ini proxy, e.g. http://127.0.0.1:7890"
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Load ArtStation pages in a temporary Chrome or Edge window",
    )
    parser.add_argument(
        "-v",
        "--verbosity",
        action="count",
        default=0,
        help="Show diagnostic tracebacks on startup errors",
    )
    args = parser.parse_args(argv)
    if not (args.username or args.file) or not args.directory:
        parser.error("Supply -u or -f with -d")
    try:
        from core import Core

        targets = args.username or []
        if args.file:
            targets.extend(lines(args.file))
        core = Core(browser=args.browser, proxy=args.proxy)
        core.root_path = args.directory
        result = core.download_by_usernames(
            targets, args.type, DownloadSorting[args.sorting]
        )
        return result.exit_code
    except (OSError, UnicodeError, Error) as exc:
        if args.verbosity:
            raise
        parser.error(str(exc))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
