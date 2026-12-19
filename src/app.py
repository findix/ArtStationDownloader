"""Desktop batch editor. Only the Qt thread touches widgets."""

import configparser
import sys
from collections import deque
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QLocale, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPalette,
    QColor,
    QShortcut,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QVBoxLayout,
    QWidget,
    QStackedWidget,
    QSizePolicy,
    QSpacerItem,
)

from appearance import BLUE, INK, MARK, LANDSCAPE, STYLE, artwork, button, icon, label
from config import read_config, save_config
from options import DownloadSorting, TYPES
from targets import lines
from tasks import Task, preview, valid_proxy, hint
from widgets import Editor, FolderCombo, TaskDelegate, Toggle


class DownloadThread(QThread):
    progress = Signal(str, str, str)
    message = Signal(str)

    def __init__(self, targets, path, kind, sorting, browser):
        super().__init__()
        self.targets = targets
        self.kind = kind
        self.sorting = sorting
        self.cancel = Event()
        self.browser = browser
        self.path = path
        self.error = ""

    def run(self):
        try:
            from core import Core

            core = Core(
                self.message.emit,
                browser=self.browser,
                cancel=self.cancel,
                progress=self.progress.emit,
            )
            core.root_path = self.path
            core.download_by_usernames(self.targets, self.kind, self.sorting)
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
            self.message.emit(f"[Error] {self.error}")


def row(*items, gap=8):
    layout = QHBoxLayout()
    layout.setSpacing(gap)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


def space(box, pixels):
    box.addSpacerItem(
        QSpacerItem(0, pixels, QSizePolicy.Minimum, QSizePolicy.Preferred)
    )


def panel():
    widget = QFrame()
    widget.setObjectName("panel")
    box = QVBoxLayout(widget)
    box.setContentsMargins(24, 20, 24, 22)
    box.setSpacing(0)
    return widget, box


def rule():
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    return line


class App(QMainWindow):
    def __init__(self, version):
        qt = QApplication.instance() or QApplication(sys.argv[:1])
        qt.setApplicationName("ArtStation Downloader")
        qt.setStyle("Fusion")
        palette = qt.style().standardPalette()
        palette.setColor(QPalette.PlaceholderText, QColor("#74839c"))
        palette.setColor(QPalette.Highlight, QColor(BLUE))
        qt.setPalette(palette)
        qt.setStyleSheet(STYLE)
        super().__init__()
        self.qt = qt
        self.setWindowTitle("ArtStation Downloader")
        self.setWindowIcon(QIcon(artwork(MARK, 64, 64, "40 40")))
        self.version = version
        self.resize(1020, 678)
        self.setMinimumWidth(840)
        self.worker = None
        self.closing = False
        self.verifying = False
        self.log = deque(maxlen=3000)
        self.logs = None
        self.tasks = {}
        self.duplicates = 0
        self.timer = QTimer(self, singleShot=True, interval=150)
        self.timer.timeout.connect(self.parse)
        self.status_timer = QTimer(self, singleShot=True, interval=75)
        self.status_timer.timeout.connect(self.update_status)
        self.zh = QLocale.system().language() in (QLocale.Chinese, QLocale.C)
        try:
            self.config = read_config()
        except (OSError, UnicodeError, configparser.Error) as exc:
            QMessageBox.critical(
                self, self.t("请检查 config.ini", "Check config.ini"), str(exc)
            )
            raise SystemExit(1)
        self.settings = self.config["Settings"]
        if self.settings.get("language") in ("zh", "en"):
            self.zh = self.settings["language"] == "zh"
        self.proxy = self.config.get("Proxy", "https", fallback="")
        self.build()
        self.parse()
        for key, callback in (
            ("Ctrl+Return", self.start),
            ("Ctrl+Enter", self.start),
            ("Ctrl+O", self.import_file),
            ("Escape", self.cancel),
            ("Ctrl+L", self.show_logs),
        ):
            QShortcut(QKeySequence(key), self, activated=callback)

    def t(self, zh, en):
        return zh if self.zh else en

    def build(self):
        t = self.t
        root = QWidget()
        page = QVBoxLayout(root)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        header = QFrame()
        header.setObjectName("header")
        logo = label()
        logo.setPixmap(artwork(MARK, 36, 36, "40 40"))
        brand = label("ArtStation Downloader", "brand")
        brand.setToolTip(self.version)
        self.language = button(
            t("English", "简体中文"), self.switch_language, "globe", "quiet"
        )
        self.network = button(
            t("代理设置", "Proxy settings"), self.edit_proxy, "sliders", "quiet"
        )
        bar = row(logo, brand, None, self.language, self.network, gap=12)
        bar.setContentsMargins(28, 16, 24, 16)
        header.setLayout(bar)
        page.addWidget(header)
        content = QHBoxLayout()
        content.setContentsMargins(24, 22, 24, 24)
        content.setSpacing(18)
        content.addWidget(self.form_panel(), 48)
        content.addWidget(self.queue_panel(), 52)
        page.addLayout(content, 1)
        self.setCentralWidget(root)
        self.editor.setFocus()
        self.refresh()

    def form_panel(self):
        t = self.t
        frame, box = panel()
        self.import_button = button(
            t("导入 TXT", "Import TXT"), self.import_file, "file", "link"
        )
        self.import_button.setToolTip(
            QKeySequence("Ctrl+O").toString(QKeySequence.NativeText)
        )
        box.addLayout(
            row(
                label(t("新建下载", "New download"), "heading"),
                None,
                self.import_button,
            )
        )
        space(box, 20)
        self.editor = Editor()
        self.editor.setTabChangesFocus(True)
        self.editor.setAccessibleName(t("作者名或链接", "Artists or links"))
        self.editor.setPlaceholderText(
            t(
                "输入作者名、主页或作品链接\n多个目标用逗号或换行分隔，也可以拖入 TXT 文件",
                "Enter artist names, profiles or artwork links.\nSeparate with commas or new lines, or drop a TXT file.",
            )
        )
        self.editor.setPlainText(self.settings.get("default_username", ""))
        self.editor.moveCursor(QTextCursor.End)
        self.editor.setMinimumHeight(80)
        self.editor.textChanged.connect(self.schedule_preview)
        self.editor.dropped.connect(self.import_paths)
        box.addWidget(self.editor, 3)
        self.paste = button(t("粘贴", "Paste"), self.paste_targets, "paste", "quiet")
        self.clear = button(t("清空", "Clear"), self.editor.clear, None, "quiet")
        self.feedback = label("", "muted")
        self.feedback.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.feedback.setAlignment(Qt.AlignCenter)
        box.addSpacing(3)
        actions = row(self.paste, self.feedback, self.clear, gap=5)
        actions.setStretch(1, 1)
        box.addLayout(actions)
        space(box, 14)
        box.addWidget(label(t("媒体类型", "Media type"), "field"))
        box.addSpacing(9)
        self.media = QButtonGroup(frame)
        choices = row()
        for index, (key, title) in enumerate(
            zip(
                TYPES,
                t(
                    ("全部", "图片", "视频", "3D 模型"),
                    ("All", "Images", "Videos", "3D"),
                ),
            )
        ):
            item = button(title, self.media_icons, key, "segment")
            item.setCheckable(True)
            self.media.addButton(item, index)
            choices.addWidget(item, 1)
        default = self.settings.get("type", "all")
        self.media.button(TYPES.index(default) if default in TYPES else 0).setChecked(
            True
        )
        self.media_icons()
        box.addLayout(choices)
        space(box, 20)
        box.addWidget(label(t("保存位置", "Save to"), "field"))
        box.addSpacing(9)
        self.directory = QLineEdit(
            self.settings.get("root_path") or str(Path.home() / "ArtStation")
        )
        self.directory.setAccessibleName(t("保存位置", "Save to"))
        self.directory.setPlaceholderText(t("选择保存文件夹", "Choose a folder"))
        self.directory.textChanged.connect(self.path_changed)
        self.browse = button(t("选择", "Browse"), self.choose_directory, "folder")
        self.browse.setFixedHeight(39)
        box.addLayout(row(self.directory, self.browse))
        box.addSpacing(10)
        self.sorting = FolderCombo()
        self.sorting.setAccessibleName(t("目录结构", "Folder layout"))
        for mode, title in zip(
            DownloadSorting,
            t(
                ("作者 / 作品 / 文件", "作者 / 文件", "全部放在同一文件夹"),
                ("Artist / Project / File", "Artist / File", "All files in one folder"),
            ),
        ):
            self.sorting.addItem(icon("folder"), title, mode.name)
        self.sorting.setCurrentIndex(
            max(0, self.sorting.findData(self.settings.get("download_sorting", "")))
        )
        self.sorting.setCursor(Qt.PointingHandCursor)
        box.addWidget(self.sorting)
        space(box, 15)
        self.browser = Toggle(t("浏览器模式", "Browser mode"))
        self.browser.setChecked(self.settings.get("browser", "true").lower() == "true")
        self.browser.setCursor(Qt.PointingHandCursor)
        self.browser_info = label("", "muted")
        self.browser.toggled.connect(self.describe_browser)
        self.describe_browser()
        box.addLayout(row(self.browser, None, self.browser_info))
        space(box, 20)
        self.primary = button(
            t("开始下载", "Start download"), self.start, "download", "primary"
        )
        self.primary.setToolTip(
            QKeySequence("Ctrl+Return").toString(QKeySequence.NativeText)
        )
        self.stop = button(
            t("取消下载", "Cancel download"), self.cancel, "stop", "danger"
        )
        self.stop.hide()
        box.addWidget(self.primary)
        box.addWidget(self.stop)
        return frame

    def queue_panel(self):
        t = self.t
        frame, box = panel()
        self.count = label("0", "badge")
        self.count.setFixedHeight(26)
        self.clean = button(
            t("保留有效项", "Keep valid"), self.keep_valid, "check", "link"
        )
        self.retry = button(
            t("重试未完成项", "Retry unfinished"),
            self.retry_unfinished,
            "retry",
            "link",
        )
        box.addLayout(
            row(
                label(t("下载队列", "Download queue"), "heading"),
                self.count,
                None,
                self.clean,
                self.retry,
            )
        )
        box.addSpacing(16)
        box.addWidget(rule())
        self.pages = QStackedWidget()
        empty = QWidget()
        center = QVBoxLayout(empty)
        center.setSpacing(10)
        illustration = label()
        illustration.setPixmap(artwork(LANDSCAPE, 188, 120, "218 139"))
        center.addStretch(4)
        center.addWidget(illustration, 0, Qt.AlignHCenter)
        center.addSpacing(5)
        center.addWidget(
            label(t("队列为空", "Your queue is empty"), "field"), 0, Qt.AlignHCenter
        )
        help_text = label(
            t(
                "在左侧输入作者名或链接，即可预览下载任务。",
                "Enter artists or links on the left to preview your tasks.",
            ),
            "muted",
        )
        help_text.setWordWrap(True)
        help_text.setAlignment(Qt.AlignCenter)
        center.addWidget(help_text)
        center.addStretch(5)
        self.pages.addWidget(empty)
        self.queue = QListWidget()
        self.queue.setAccessibleName(t("下载队列", "Download queue"))
        self.queue.setMouseTracking(True)
        self.queue.setUniformItemSizes(True)
        self.queue.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.queue.setItemDelegate(TaskDelegate(self.queue, t))
        self.queue.itemActivated.connect(self.activate_task)
        self.queue.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue.customContextMenuRequested.connect(self.task_menu)
        self.pages.addWidget(self.queue)
        box.addWidget(self.pages, 1)
        self.summary = label("", "muted")
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        box.addSpacing(8)
        box.addWidget(self.progress)
        space(box, 14)
        box.addWidget(rule())
        box.addSpacing(16)
        self.open_dir = button(
            t("打开文件夹", "Open folder"), self.open_directory, "folder"
        )
        self.history = button(t("查看日志", "View log"), self.show_logs, "log", "quiet")
        box.addLayout(row(self.history, None, self.open_dir))
        return frame

    def media_icons(self):
        for index, key in enumerate(TYPES):
            item = self.media.button(index)
            item.setIcon(icon(key, BLUE if item.isChecked() else INK))

    def describe_browser(self):
        self.browser_info.setText(
            self.t("在 Chrome 或 Edge 中验证", "Verify in Chrome or Edge")
            if self.browser.isChecked()
            else self.t("直接连接，可能遇到 403", "Direct requests may return 403")
        )

    def paste_targets(self):
        value = self.qt.clipboard().text().strip()
        if value:
            self.editor.appendPlainText(value)
        self.editor.setFocus()

    def choose_directory(self):
        path = QFileDialog.getExistingDirectory(
            self, self.t("选择保存位置", "Choose destination"), self.directory.text()
        )
        if path:
            self.directory.setText(path)

    def path_changed(self):
        value = self.directory.text().strip()
        self.directory.setToolTip(value)
        try:
            exists = bool(value) and Path(value).expanduser().is_dir()
        except (ValueError, RuntimeError, OSError):
            exists = False
        self.open_dir.setEnabled(exists)

    def open_directory(self, path=None):
        path = path or Path(self.directory.text().strip()).expanduser()
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
            QMessageBox.warning(
                self, self.t("无法打开文件夹", "Cannot open folder"), str(path)
            )

    def import_file(self):
        if self.worker:
            return
        files, _ = QFileDialog.getOpenFileNames(
            self, self.t("导入下载列表", "Import lists"), "", "TXT (*.txt)"
        )
        self.import_paths([Path(name) for name in files])

    def import_paths(self, files):
        if self.worker:
            return
        for path in files:
            try:
                if path.suffix.lower() != ".txt":
                    raise ValueError(
                        self.t("仅支持 TXT 文件", "Only TXT files are supported")
                    )
                content = "\n".join(lines(path)).strip()
                if not preview(content)[0]:
                    raise ValueError(self.t("列表为空", "The list is empty"))
                self.editor.appendPlainText(content)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(
                    self, self.t("无法导入", "Cannot import"), f"{path.name}\n{exc}"
                )

    def schedule_preview(self):
        self.primary.setEnabled(False)
        self.retry.hide()
        self.clean.hide()
        self.timer.start()

    def keep_valid(self):
        # One undo operation restores the original input, including comments.
        valid = [task.raw for task in self.tasks.values() if task.kind != "invalid"]
        if not self.worker and valid:
            self.editor.selectAll()
            self.editor.insertPlainText("\n".join(valid))
            self.editor.setFocus()
            self.parse()

    def parse(self):
        self.timer.stop()
        self.tasks, self.duplicates = preview(self.editor.toPlainText())
        self.refresh()

    def refresh(self):
        self.queue.clear()
        self.items = {}
        for task in self.tasks.values():
            item = QListWidgetItem(self.queue)
            item.setData(Qt.UserRole, task)
            item.setText(task.name)
            item.setData(
                Qt.AccessibleTextRole, f"{task.name} {task.state} {task.reason}"
            )
            item.setToolTip(hint(task.reason, self.zh) if task.reason else task.raw)
            self.items[task.raw] = item
        self.pages.setCurrentIndex(int(bool(self.tasks)))
        self.count.setText(str(len(self.tasks)))
        self.clear.setEnabled(bool(self.editor.toPlainText()))
        self.path_changed()
        self.update_status()

    def task_menu(self, position):
        item = self.queue.itemAt(position)
        if not item:
            return
        task = item.data(Qt.UserRole)
        menu = QMenu(self)
        if task.folder:
            menu.addAction(
                self.t("打开所在文件夹", "Open containing folder"),
                lambda: self.open_directory(task.folder),
            )
        menu.addAction(
            self.t("复制输入", "Copy entry"),
            lambda: self.qt.clipboard().setText(task.raw),
        )
        if task.reason:
            menu.addAction(
                self.t("复制错误信息", "Copy error"),
                lambda: self.qt.clipboard().setText(task.reason),
            )
        if not self.worker:
            menu.addAction(
                self.t("定位输入行", "Edit source line"),
                lambda: self.select_line(task.line),
            )
        menu.exec(self.queue.viewport().mapToGlobal(position))
        menu.deleteLater()

    def activate_task(self, item):
        task = item.data(Qt.UserRole)
        if task.folder and task.folder.is_dir():
            self.open_directory(task.folder)
        elif not self.worker:
            self.select_line(task.line)

    def select_line(self, line):
        cursor = QTextCursor(self.editor.document().findBlockByNumber(line))
        cursor.select(QTextCursor.BlockUnderCursor)
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    def update_status(self):
        t = self.t
        tasks = self.tasks.values()
        invalid = sum(task.state == "invalid" for task in tasks)
        self.primary.setEnabled(bool(tasks) and not invalid and not self.worker)
        self.clean.setVisible(0 < invalid < len(self.tasks))
        self.retry.setVisible(
            not self.worker
            and any(task.state in ("failed", "cancelled") for task in tasks)
        )
        if not self.worker:
            self.feedback.setStyleSheet("color: #b53745" if invalid else "")
        if invalid:
            text = t(f"请检查 {invalid} 项输入", f"{invalid} invalid")
        elif self.duplicates:
            text = t(
                f"已忽略 {self.duplicates} 个重复项",
                f"{self.duplicates} ignored",
            )
        else:
            text = ""
        self.feedback.setText(text)
        self.feedback.setToolTip(text)
        show = bool(self.worker) or any(
            task.state not in ("ready", "invalid") for task in tasks
        )
        self.summary.setVisible(show or bool(invalid))
        self.progress.setVisible(show)
        if invalid:
            self.summary.setText(
                t(
                    "双击无效项可定位到对应输入行。",
                    "Double-click an invalid entry to edit its line.",
                )
            )
        if not show:
            return
        done = sum(task.state in ("done", "failed") for task in tasks)
        saved = sum(task.saved for task in tasks)
        skipped = sum(task.skipped for task in tasks)
        errors = sum(task.errors for task in tasks)
        if self.worker and self.worker.cancel.is_set():
            status = t("正在取消…", "Cancelling…")
        elif self.verifying:
            status = t(
                "请在两分钟内完成浏览器验证", "Verify in the browser within two minutes"
            )
        elif self.worker:
            status = t(
                f"下载中 · {len(self.tasks)} 项",
                f"Downloading · {len(self.tasks)} tasks",
            )
        elif any(task.state == "cancelled" for task in tasks):
            status = t("已取消", "Cancelled")
        elif errors:
            status = t("有任务失败", "Finished with errors")
        else:
            status = t("下载完成", "Finished")
        self.summary.setText(
            status
            if self.verifying
            else status
            + t(
                f"   ·   保存 {saved}   跳过 {skipped}   错误 {errors}",
                f"   ·   {saved} saved   {skipped} skipped   {errors} errors",
            )
        )
        if (
            self.worker
            and all(task.listed for task in tasks)
            and any(task.queued for task in tasks)
        ):
            self.progress.setRange(0, sum(task.queued for task in tasks))
            self.progress.setValue(sum(task.finished for task in tasks))
        elif self.worker and not done:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, len(self.tasks))
            self.progress.setValue(done)

    def persist(self):
        self.settings.update(
            language="zh" if self.zh else "en",
            default_username=self.editor.toPlainText(),
            type=TYPES[self.media.checkedId()],
            download_sorting=self.sorting.currentData(),
            root_path=self.directory.text().strip(),
            browser=str(self.browser.isChecked()),
        )
        if "Proxy" not in self.config:
            self.config.add_section("Proxy")
        self.config["Proxy"]["https"] = self.proxy
        try:
            save_config(self.config)
        except OSError as exc:
            QMessageBox.warning(
                self, self.t("无法保存设置", "Cannot save settings"), str(exc)
            )
            return False
        return True

    def switch_language(self):
        if self.worker:
            return
        if self.timer.isActive():
            self.parse()
        self.zh = not self.zh
        if not self.persist():
            self.zh = not self.zh
            return
        if self.logs:
            self.logs.close()
        self.build()

    def edit_proxy(self):
        t = self.t
        dialog = QDialog(self)
        dialog.setWindowTitle(t("代理设置", "Proxy settings"))
        dialog.setMinimumWidth(440)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        field = QLineEdit(self.proxy)
        field.setPlaceholderText("http://127.0.0.1:7890")
        field.setEchoMode(QLineEdit.Password)
        field.setClearButtonEnabled(True)
        show = Toggle(t("显示地址", "Show address"))
        show.toggled.connect(
            lambda visible: field.setEchoMode(
                QLineEdit.Normal if visible else QLineEdit.Password
            )
        )
        layout.addLayout(
            row(label(t("HTTPS 代理", "HTTPS proxy"), "field"), None, show)
        )
        layout.addWidget(field)
        info = label(
            t(
                "留空使用默认网络设置。代理地址会以明文保存到 config.ini，请勿分享包含凭据的文件。",
                "Leave blank for default network settings. Proxy URLs are saved in plain text in config.ini. Keep credentials private.",
            ),
            "muted",
        )
        info.setWordWrap(True)
        layout.addWidget(info)
        error = label("", "issue")
        layout.addWidget(error)

        def apply():
            value = field.text().strip()
            if not valid_proxy(value, self.browser.isChecked()):
                error.setText(
                    t(
                        "请检查代理协议、地址和端口。",
                        "Check the proxy scheme, address and port.",
                    )
                )
                field.setFocus()
                return
            previous = self.proxy
            self.proxy = value
            if self.persist():
                dialog.accept()
            else:
                self.proxy = previous

        save = button(t("保存", "Save"), apply, None, "primary")
        save.setDefault(True)
        layout.addLayout(row(None, button(t("取消", "Cancel"), dialog.reject), save))
        dialog.exec()
        dialog.deleteLater()

    def show_logs(self):
        t = self.t
        if self.logs:
            self.logs.raise_()
            self.logs.activateWindow()
            return
        dialog = self.logs = QDialog(self)
        dialog.setWindowTitle(t("下载日志", "Download log"))
        dialog.resize(720, 430)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 18, 18, 18)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(self.log.maxlen)
        self.only_errors = Toggle(t("只看错误", "Errors only"))
        self.only_errors.toggled.connect(self.populate_logs)
        copy = button(
            t("复制日志", "Copy log"),
            lambda: self.qt.clipboard().setText(self.output.toPlainText()),
            "copy",
        )
        layout.addLayout(row(self.only_errors, None, copy))
        layout.addWidget(self.output)
        self.populate_logs()
        dialog.finished.connect(self.logs_closed)
        dialog.show()

    def logs_closed(self):
        self.logs.deleteLater()
        self.logs = None

    def populate_logs(self):
        self.output.setPlainText(
            "\n".join(
                line
                for line in self.log
                if not self.only_errors.isChecked() or line.startswith("[Error]")
            )
        )
        self.output.moveCursor(QTextCursor.End)

    @Slot(str)
    def append_log(self, message):
        self.log.append(message)
        if self.logs and (
            not self.only_errors.isChecked() or message.startswith("[Error]")
        ):
            self.output.appendPlainText(message)

    def retry_unfinished(self):
        self.start(retry=True)

    def start(self, *, retry=False):
        if self.worker:
            return
        if self.timer.isActive():
            self.parse()
        if not self.tasks or any(
            task.kind == "invalid" for task in self.tasks.values()
        ):
            self.editor.setFocus()
            return
        selected = [
            task.raw
            for task in self.tasks.values()
            if not retry or task.state in ("failed", "cancelled")
        ]
        if not selected:
            return
        if not valid_proxy(self.proxy, self.browser.isChecked()):
            self.edit_proxy()
            if not valid_proxy(self.proxy, self.browser.isChecked()):
                return
        try:
            value = self.directory.text().strip()
            if not value:
                raise ValueError(
                    self.t("请选择保存文件夹。", "Choose a destination folder.")
                )
            path = Path(value).expanduser().resolve()
            path.mkdir(parents=True, exist_ok=True)
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(
                self, self.t("请检查保存位置", "Check destination"), str(exc)
            )
            self.directory.setFocus()
            return
        if not self.persist():
            return
        for raw in selected:
            old = self.tasks[raw]
            self.tasks[raw] = Task(raw, old.kind, old.name, old.line)
        self.worker = DownloadThread(
            selected,
            path,
            self.settings["type"],
            DownloadSorting[self.sorting.currentData()],
            self.browser.isChecked(),
        )
        self.worker.progress.connect(self.on_progress)
        self.worker.message.connect(self.append_log)
        self.worker.finished.connect(self.finish)
        self.append_log(self.t("—— 新批次 ——", "—— New batch ——"))
        self.refresh()
        self.set_busy(True)
        self.worker.start()

    def set_busy(self, busy):
        self.editor.setReadOnly(busy)
        for widget in [
            self.import_button,
            self.paste,
            self.clear,
            self.directory,
            self.browse,
            self.browser,
            self.sorting,
            self.network,
            self.language,
            *self.media.buttons(),
        ]:
            widget.setEnabled(not busy)
        self.primary.setVisible(not busy)
        self.stop.setVisible(busy)
        self.stop.setEnabled(busy)

    @Slot(str, str, str)
    def on_progress(self, raw, action, detail):
        if action in ("verify", "verified"):
            self.verifying = action == "verify"
        else:
            task = self.tasks[raw]
            task.update(action, detail)
            item = self.items[raw]
            item.setToolTip(hint(task.reason, self.zh) if task.reason else task.raw)
            item.setData(
                Qt.AccessibleTextRole, f"{task.name} {task.state} {task.reason}"
            )
            self.queue.update(self.queue.indexFromItem(item))
            if action == "started":
                self.queue.scrollToItem(item)
        if not self.status_timer.isActive():
            self.status_timer.start()

    @Slot()
    def finish(self):
        self.status_timer.stop()
        worker = self.worker
        self.worker = None
        self.verifying = False
        for raw in worker.targets:
            task = self.tasks[raw]
            if worker.error and task.state != "done":
                task.update("error", worker.error)
            task.finish(worker.cancel.is_set())
        worker.deleteLater()
        if self.closing:
            self.close()
            return
        self.set_busy(False)
        self.refresh()

    def cancel(self):
        if self.worker:
            self.worker.cancel.set()
            self.stop.setEnabled(False)
            self.update_status()

    def closeEvent(self, event):
        if self.worker:
            self.closing = True
            self.cancel()
            event.ignore()
            return
        if self.logs:
            self.logs.close()
        event.accept()

    def run(self):
        self.show()
        self.qt.exec()
