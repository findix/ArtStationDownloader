<p align="center">
  <a href="https://findix.github.io/ArtStationDownloader/?lang=en"><img src="./docs/icon.png" width="112" height="112" alt="ArtStation Downloader"></a>
</p>

<h1 align="center">ArtStation Downloader</h1>

[Homepage](https://findix.github.io/ArtStationDownloader/?lang=en) · [中文说明](./README-zh.md) · [Releases](https://github.com/findix/ArtStationDownloader/releases) · [Report an issue](https://github.com/findix/ArtStationDownloader/issues)

Save images, videos and Marmoset files from public ArtStation portfolios. Only download content you have permission to save.

## Direct downloads

| Platform | Download |
| --- | --- |
| Windows 10 / 11 x64 | [Installer EXE](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-Windows-x64-Setup.exe) · [Portable ZIP](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-Windows-x64.zip) |
| macOS 13+ · Apple silicon (M series) | [Apple silicon DMG](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-macOS-arm64.dmg) |
| macOS 13+ · Intel | [Intel DMG](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-macOS-x64.dmg) |

No Python installation is required. Extract the entire portable ZIP before opening the EXE. On macOS, check **About This Mac** for your chip, then open the DMG and drag the app to Applications.

**Updated v0.4.0 packages** include the [network diagnostics fix](https://github.com/findix/ArtStationDownloader/commit/5ac2e95b81dd60cf43c498cc6a1216d546c42b9b) on both platforms. If you already have v0.4.0, compare its package checksum with the current list and download a fresh copy if it differs.

Both macOS downloads are signed with the Developer ID of Shanghai FantaBlade Network Technology Co., Ltd. and notarized by Apple. The Windows builds remain unsigned and may trigger a warning. Verify the [SHA-256 checksums](https://github.com/findix/ArtStationDownloader/releases/latest/download/SHA256SUMS.txt).

## Run from source

Use Python 3.10 or newer. Python 3.12 is recommended. From the project directory, run

```sh
python -m pip install -r requirements.txt
python src/ArtStationDownloader.py
```

The desktop app uses PySide6, included in the dependencies. For command-line use alone, install `requirements_cli.txt`. The language button in the upper right switches between English and Simplified Chinese.

![Preview of the desktop download queue](./docs/desktop-en.png)

1. Enter artist names, profile URLs or artwork URLs, separated by commas or new lines. Drop UTF-8 text files onto the input area or select **Import TXT** to append lists. Blank lines and comments starting with `#` are ignored.
2. Review the queue. Duplicate entries are ignored automatically. Double-click an invalid entry to edit its line or choose **Keep valid** to clean up the list. Undo restores the original text.
3. Choose a media type, destination and folder layout. The default location is `ArtStation` in your home directory.
4. Select **Start download**. **Browser mode** opens a temporary Chrome or Edge window by default. Complete any site verification yourself within two minutes. Leave the window open during the batch. The app does not use your personal browser profile or export cookies.

```text
xrnothing
https://www.artstation.com/artist_name/  # Artist profile
https://www.artstation.com/artwork/PROJECT_ID
```

**Cancel download** stops new work. Requests in progress can take time to finish. **Retry unfinished** runs failed and cancelled entries again, skipping existing files with recognizable headers. Double-click a finished task to open its folder. Use **View log** to filter and copy errors. Check for private file paths before sharing logs.

| Shortcut | Action |
| --- | --- |
| Ctrl + Enter | Start download |
| Ctrl + O | Import TXT |
| Ctrl + L | View log |
| Esc | Cancel download |

On macOS, use ⌘ instead of Ctrl.

## Command line

```sh
python src/ArtStationDownloader.py -u xrnothing other_artist -d ./ArtStation --browser
python src/ArtStationDownloader.py -f artists.txt -t image -s USERNAME_BASED -d ./images --browser
python src/ArtStationDownloader.py -u https://www.artstation.com/artwork/PROJECT_ID -t video -d ./videos --browser
python src/ArtStationDownloader.py --help
```

- Combine `-u` and `-f` as needed. Supply an output directory with `-d`. Browser mode is opt-in on the command line.
- `-t` accepts `all` (default), `image`, `video` or `mview`.
- `-s` accepts `TITLE_BASED` (artist/project, default), `USERNAME_BASED` (artist) or `ALL_IN_ONE` (one folder).
- Exit codes are `0` for success including existing files, `1` for errors or no matching media, `2` for argument or configuration errors and `130` for cancellation.

## Supported media

| Source | Behavior |
| --- | --- |
| Images | Tries 4K first, then the provided size on HTTP 403 or 404. Detects the file format from the content. |
| Video | Supports direct MP4, WebM and MOV sources in ArtStation players and YouTube and Vimeo embeds. yt-dlp selects a high-quality MP4 for external videos. Install FFmpeg on PATH to combine separate video and audio streams. Some YouTube videos also require Deno. Providers may deny access or require sign-in. The app does not import account credentials. |
| Marmoset | Saves public `.mview` files exposed by the viewer in their original format. |
| Marketplace | Tries public previews on `/marketplace/p/ID/name` pages only. If a product redirects to an artist's store, check availability there. Purchased files are outside the scope of the app. |
| Learning | Course videos are unsupported. Check the course page for official offline options and downloadable resources. See [ArtStation Terms, section 9](https://www.artstation.com/tos). |

## Troubleshooting

- **403** — Enable **Browser mode** or pass `--browser`. Install Chrome, Edge or Chromium. If the site still denies access, try again later. Browser mode is for portfolio, project and player pages. Media transfers use separate requests.
- **Timeout (WinError 10060)** — Open the same public page in a browser on this computer. If it loads, compare your browser and app proxy settings.
- **Connection refused (WinError 10061)** — Check that the proxy is running and that its address and port match. Clear and save the proxy field if you use the default network settings. The port below is an example.
- **TLS errors** — Check your system clock, trusted certificates and proxy settings. For **429**, wait before trying again.
- **Proxy** — Use **Proxy settings**, pass `--proxy http://127.0.0.1:7890` or edit `config.ini` in the working directory. CLI flags take precedence. The desktop app saves inputs and settings when changing language, saving the proxy or starting a batch. Proxy URLs are stored in plain text. Keep credentials private. The packaged macOS app uses `~/Library/Application Support/ArtStationDownloader/config.ini`.

```ini
[Proxy]
http = http://127.0.0.1:7890
https = http://127.0.0.1:7890
```

## Development

```sh
python -m pip install -r requirements_dev.txt
python -m pytest -q
python -m black --check src tests
```

On Windows, install Inno Setup 6 and run `build.bat` for the installer and portable ZIP. On macOS, run `bash packaging/macos.sh` to create a DMG for the host architecture.

macOS builds use ad hoc signing by default. To sign and notarize a DMG locally, install a [Developer ID Application certificate](https://developer.apple.com/help/account/certificates/create-developer-id-certificates/) with its private key in Keychain. Run the first command once to store your notarization credentials.

```sh
xcrun notarytool store-credentials ArtStationDownloader
bash packaging/macos.sh --release
```

If you have multiple signing identities, set `DEVELOPER_ID_SHA1` to the certificate fingerprint from `security find-identity -v -p codesigning`. Set `NOTARY_PROFILE` to use an existing Keychain profile. Release builds submit the DMG to Apple and replace the matching file in `dist/` only after notarization and verification succeed.

To separate signing from notarization, run `bash packaging/macos.sh --sign-only` to write a signed image to `dist/pending-notarization/`. Run `bash packaging/notarize.sh path/to/file.dmg` to submit one image and staple the ticket in place. Generate release checksums after stapling. The packaging script can also take an existing `.app` path and re-sign it in place, so use a copy. When cross-signing, run the startup self-test separately on the target architecture.

Issues and pull requests are welcome. Please include your version, operating system, a public example link and a log with any sensitive information removed.

[MIT License](./LICENSE) © 2018 Sean Feng
