"""Desktop controls shared by the batch editor and queue."""

from pathlib import Path
from PySide6.QtCore import Qt, QRect, QSize, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QPlainTextEdit,
    QStyledItemDelegate,
    QStyle,
)

from appearance import BLUE, GREEN, INK, MUTED, RED, icon
from tasks import hint


class Toggle(QCheckBox):
    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 46, 24)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(0.58)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(BLUE if self.isChecked() else "#a6b4c8"))
        y = (self.height() - 18) // 2
        painter.drawRoundedRect(2, y, 32, 18, 9, 9)
        painter.setBrush(QColor("white"))
        painter.drawEllipse(18 if self.isChecked() else 4, y + 2, 14, 14)
        painter.setPen(QColor(INK))
        painter.drawText(
            self.rect().adjusted(42, 0, 0, 0), Qt.AlignVCenter, self.text()
        )
        if self.hasFocus():
            painter.setPen(QColor(BLUE))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(0, y - 2, 36, 22, 11, 11)


class Editor(QPlainTextEdit):
    dropped = Signal(list)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            if not self.isReadOnly():
                event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if self.isReadOnly():
            return
        urls = event.mimeData().urls()
        if urls and any(url.isLocalFile() for url in urls):
            self.dropped.emit(
                [Path(url.toLocalFile()) for url in urls if url.isLocalFile()]
            )
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class FolderCombo(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        icon("down").paint(
            painter, self.width() - 26, (self.height() - 18) // 2, 18, 18
        )


class TaskDelegate(QStyledItemDelegate):
    def __init__(self, parent, text):
        super().__init__(parent)
        self.t = text

    def sizeHint(self, option, index):
        return QSize(140, 72)

    def describe(self, task):
        t = self.t
        if task.reason:
            return hint(task.reason, t(True, False))
        if task.state == "ready":
            return {
                "user": t("作者作品集", "Artist portfolio"),
                "project": t("单个作品", "Artwork"),
                "preview": t("商品预览", "Marketplace preview"),
            }[task.kind]
        if task.state == "active" and task.queued:
            return t(
                f"已处理 {task.finished} / {task.queued} 个文件",
                f"{task.finished} of {task.queued} files processed",
            )
        if task.state == "active" and not task.queued:
            return t("正在读取作品", "Reading projects") + " " + task.project
        return t(
            f"已保存 {task.saved}  ·  已跳过 {task.skipped}",
            f"{task.saved} saved  ·  {task.skipped} skipped",
        )

    def paint(self, painter, option, index):
        task = index.data(Qt.UserRole)
        t = self.t
        state, color, bg = {
            "ready": (t("待下载", "Ready"), MUTED, "#eef2f8"),
            "active": (t("下载中", "Running"), BLUE, "#eaf0ff"),
            "failed": (t("失败", "Failed"), RED, "#fff0f1"),
            "invalid": (t("请检查", "Invalid"), RED, "#fff0f1"),
            "done": (t("已完成", "Done"), GREEN, "#e4f7ef"),
            "cancelled": (t("已取消", "Cancelled"), MUTED, "#eef2f8"),
        }[task.state]
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        r = option.rect
        painter.setPen(Qt.NoPen)
        if option.state & (QStyle.State_Selected | QStyle.State_MouseOver):
            painter.setBrush(QColor("#f3f6fd"))
            painter.drawRoundedRect(r.adjusted(0, 2, 0, -2), 8, 8)
        box = QRect(r.x() + 7, r.y() + 16, 40, 40)
        painter.setBrush(QColor("#fff0f1" if task.kind == "invalid" else "#edf2ff"))
        painter.drawRoundedRect(box, 11, 11)
        glyph = "image" if task.kind == "project" else task.kind
        icon(glyph, RED if task.kind == "invalid" else BLUE, 21).paint(
            painter, box.adjusted(9, 9, -9, -9)
        )
        font = QFont(option.font)
        font.setPixelSize(12)
        font.setWeight(QFont.Medium)
        painter.setFont(font)
        w = painter.fontMetrics().horizontalAdvance(state) + 18
        badge = QRect(r.right() - w - 6, r.top() + 23, w, 25)
        painter.setBrush(QColor(bg))
        painter.drawRoundedRect(badge, 8, 8)
        painter.setPen(QColor(color))
        painter.drawText(badge, Qt.AlignCenter, state)
        x = box.right() + 13
        for title, text, top, ink in [
            (True, task.name, 13, INK),
            (False, self.describe(task), 37, RED if task.reason else MUTED),
        ]:
            font.setPixelSize(14 if title else 13)
            font.setWeight(QFont.DemiBold if title else QFont.Normal)
            painter.setFont(font)
            painter.setPen(QColor(ink))
            width = badge.left() - x - 9
            painter.drawText(
                QRect(x, r.top() + top, width, 21),
                Qt.AlignVCenter,
                painter.fontMetrics().elidedText(text, Qt.ElideRight, width),
            )
        painter.setPen(QPen(QColor("#e9edf5")))
        painter.drawLine(r.bottomLeft(), r.bottomRight())
        painter.restore()
