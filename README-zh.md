<p align="center">
  <a href="https://findix.github.io/ArtStationDownloader/?lang=zh"><img src="./docs/icon.png" width="112" height="112" alt="ArtStation Downloader"></a>
</p>

<h1 align="center">ArtStation Downloader</h1>

[项目主页](https://findix.github.io/ArtStationDownloader/?lang=zh) · [English](./README.md) · [已发布版本](https://github.com/findix/ArtStationDownloader/releases) · [问题反馈](https://github.com/findix/ArtStationDownloader/issues)

批量保存 ArtStation 公开作品集中的图片、视频和 Marmoset 模型。请只下载你有权保存的内容。

## 一键下载

| 系统 | 直接下载 |
| --- | --- |
| Windows 10 / 11 x64 | [安装版 EXE](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-Windows-x64-Setup.exe) · [便携版 ZIP](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-Windows-x64.zip) |
| macOS 13+ · Apple 芯片（M 系列） | [下载 Apple 芯片版 DMG](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-macOS-arm64.dmg) |
| macOS 13+ · Intel | [下载 Intel 版 DMG](https://github.com/findix/ArtStationDownloader/releases/latest/download/ArtStationDownloader-macOS-x64.dmg) |

桌面版无需安装 Python。Windows 便携版请先完整解压，再运行文件夹中的 EXE。macOS 请打开 DMG，将应用拖入“应用程序”。可在“关于本机”中确认芯片类型。

**v0.4.0 安装包已更新**。四个安装包都包含[网络错误提示修复](https://github.com/findix/ArtStationDownloader/commit/5ac2e95b81dd60cf43c498cc6a1216d546c42b9b)。如果此前已下载同版本，请核对下方校验值，文件不匹配时请重新下载。

两个 macOS 安装包均由 Shanghai FantaBlade Network Technology Co., Ltd. 使用 Developer ID 签名并通过 Apple 公证。Windows 安装包未签名，系统可能显示安全提示。请核对 [SHA-256 校验值](https://github.com/findix/ArtStationDownloader/releases/latest/download/SHA256SUMS.txt)。

## 从源码运行

推荐 Python 3.12，最低 Python 3.10。在项目目录执行以下命令。Windows 下如果没有 `python` 命令，可以使用 `py`。

```sh
python -m pip install -r requirements.txt
python src/ArtStationDownloader.py
```

桌面版使用 PySide6，已包含在依赖中。只使用命令行时可安装 `requirements_cli.txt`。点击右上角的语言按钮即可切换简体中文和英文。

![桌面版下载队列预览](./docs/desktop-zh.png)

1. 在左侧输入作者名、主页或作品链接，用换行或中英文逗号分隔。也可以拖入 UTF-8 文本，或点击 **导入 TXT** 追加多个文件。空行和 `#` 后的注释会被忽略。
2. 在右侧检查队列。程序会自动去重。双击无效项可以定位输入行，也可以点击 **保留有效项** 整理列表。使用撤销快捷键可恢复原文。
3. 选择媒体类型、保存位置和目录结构。默认保存在主目录下的 `ArtStation` 文件夹中。
4. 点击 **开始下载**。默认开启的 **浏览器模式** 会打开临时 Chrome 或 Edge 窗口。若出现验证，请在两分钟内手动完成，下载期间保持窗口打开。程序不会读取个人浏览器配置或导出 Cookie。

```text
xrnothing
https://www.artstation.com/artist_name/  # 作者主页
https://www.artstation.com/artwork/PROJECT_ID
```

取消下载会停止安排新任务。等待网络响应的请求可能需要一段时间才能退出。用 **重试未完成项** 再次处理失败或取消的目标，已保存的有效文件会自动跳过。双击已完成项打开所在文件夹。可在 **查看日志** 中筛选错误并复制日志，分享前请检查路径等隐私信息。

| 快捷键 | 操作 |
| --- | --- |
| Ctrl + Enter | 开始下载 |
| Ctrl + O | 导入 TXT |
| Ctrl + L | 查看日志 |
| Esc | 取消下载 |

macOS 上用 ⌘ 代替 Ctrl。

## 命令行

```sh
python src/ArtStationDownloader.py -u xrnothing other_artist -d ./ArtStation --browser
python src/ArtStationDownloader.py -f artists.txt -t image -s USERNAME_BASED -d ./images --browser
python src/ArtStationDownloader.py -u https://www.artstation.com/artwork/PROJECT_ID -t video -d ./videos --browser
python src/ArtStationDownloader.py --help
```

- `-u` 和 `-f` 可以一起使用，`-d` 必填。命令行默认不启动浏览器。
- `-t` 支持 `all`、`image`、`video`、`mview`，默认全部下载。
- `-s` 支持按作者和作品分目录的 `TITLE_BASED`（默认）、按作者分目录的 `USERNAME_BASED` 和全部放在同一目录的 `ALL_IN_ONE`。
- 退出码为 `0` 表示成功或文件已存在，`1` 表示出现错误或没有匹配内容，`2` 表示输入或配置错误，`130` 表示取消。

## 支持范围

| 内容 | 行为 |
| --- | --- |
| 图片 | 优先尝试 4K，遇到 403 或 404 再试作品提供的尺寸。根据文件内容识别图片格式。 |
| 视频 | 支持 ArtStation 播放器公开的 MP4、WebM、MOV 直链，以及 YouTube 和 Vimeo 嵌入视频。外部视频通过 yt-dlp 选择可用的高画质 MP4。将 FFmpeg 加入 PATH 可合并分离的音视频流。部分 YouTube 视频还需要 Deno。外部平台可能要求登录或拒绝请求，本工具不导入账号凭据。 |
| Marmoset | 提取公开播放器中的原始 `.mview` 文件，不转换为其他模型格式。 |
| Marketplace | 仅尝试 `/marketplace/p/商品ID/名称` 页面上的公开预览。若链接已跳转到作者商店，请到商店确认商品状态。不会下载购买内容。 |
| Learning | 不支持抓取课程视频。请在课程页面查看官方提供的离线选项和下载资源，详见 [ArtStation 条款第 9 节](https://www.artstation.com/tos)。 |

## 网络和代理

- **403** 可尝试开启 **浏览器模式** 或添加 `--browser`。请安装 Chrome、Edge 或 Chromium。若站点仍拒绝访问，请稍后再试。浏览器模式只用于作品列表、详情和播放器等页面，媒体文件独立请求。
- **连接超时（WinError 10060）** 在同一台电脑的浏览器中打开报错的公开页面。若页面可以打开，检查应用与浏览器使用的代理是否一致。
- **连接被拒绝（WinError 10061）** 检查代理服务是否运行、地址和端口是否正确。如果不需要单独指定代理，清空应用的代理地址并保存。下方的端口仅为示例。
- **TLS 证书错误** 请检查系统时间、受信任的证书和代理设置。**429** 表示请求过于频繁，请稍后再试。
- 可在界面的 **代理设置**、命令行的 `--proxy http://127.0.0.1:7890` 或工作目录的 `config.ini` 设置代理。命令行参数优先。切换语言、保存代理或开始下载时会保存当前输入和配置，代理地址以明文存储，请勿分享含凭据的配置文件。macOS 打包版配置位于 `~/Library/Application Support/ArtStationDownloader/config.ini`。

```ini
[Proxy]
http = http://127.0.0.1:7890
https = http://127.0.0.1:7890
```

## 开发和打包

```sh
python -m pip install -r requirements_dev.txt
python -m pytest -q
python -m black --check src tests
```

Windows 需要 Inno Setup 6，运行 `build.bat` 生成安装程序和便携版 ZIP。macOS 运行 `bash packaging/macos.sh` 生成当前架构的 DMG。

macOS 默认使用临时签名。要在本机签名并公证 DMG，先在钥匙串中安装带私钥的 [Developer ID Application 证书](https://developer.apple.com/help/account/certificates/create-developer-id-certificates/)，再按提示保存公证凭据。仅首次配置需要运行第一条命令。

```sh
xcrun notarytool store-credentials ArtStationDownloader
bash packaging/macos.sh --release
```

有多个有效证书时，用 `DEVELOPER_ID_SHA1` 指定 `security find-identity -v -p codesigning` 列出的证书指纹。已有公证凭据时，可用 `NOTARY_PROFILE` 指定钥匙串中的配置名称。正式构建会将 DMG 提交给 Apple，公证和验证通过后才替换 `dist/` 中的同名文件。

分步操作时，运行 `bash packaging/macos.sh --sign-only` 将签名后的镜像保存到 `dist/pending-notarization/`。用 `bash packaging/notarize.sh 路径/文件.dmg` 提交单个镜像并直接将公证票据附加到该文件。公证通过后再生成发布用的 SHA-256 校验值。打包脚本也接受现有的 `.app` 路径，会原地重签，请使用副本。跨架构签名时需在目标架构上另行运行启动自测。

欢迎提交 Issue 和 PR。反馈时请附版本、操作系统、公开示例链接和脱敏日志。

[MIT License](./LICENSE) © 2018 Sean Feng
