"""Shared visual assets for the desktop app, drawn at the display's pixel ratio."""

from functools import lru_cache

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

BLUE = "#305ce8"
INK = "#182540"
MUTED = "#66758e"
RED = "#b53745"
GREEN = "#157859"

PATHS = {
    "download": "M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
    "folder": "M3 18V6q0-2 2-2h5l3 3h6q2 0 2 2v9q0 2-2 2H5q-2 0-2-2ZM3 10h18",
    "file": "M5 3h9l5 5v13H5ZM14 3v6h5M8 13h8m-8 4h6",
    "globe": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM3 12h18M12 3q-8 9 0 18 8-9 0-18Z",
    "sliders": "M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM17 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0Z",
    "image": "M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM3 17l5-5 5 5 3-3 5 5M17 9a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0Z",
    "video": "M3 7q0-2 2-2h10q2 0 2 2v10q0 2-2 2H5q-2 0-2-2ZM17 10l5-3v10l-5-3Z",
    "mview": "M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5M12 12v10M8 5l8 5",
    "all": "M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3ZM14 14h7v7h-7Z",
    "user": "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21v-2q0-5 8-5t8 5v2",
    "preview": "M3 8h18l-1 13H4ZM8 10V6a4 4 0 1 1 8 0v4",
    "log": "M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM6 9l3 3-3 3m6 0h5",
    "retry": "M4 5v6h6M4 11a8 8 0 1 1 1 6",
    "stop": "M5 5h14v14H5Z",
    "invalid": "M12 3 2 21h20ZM12 10v4m0 3v.1",
    "copy": "M8 8h12v13H8ZM4 16V3h11",
    "paste": "M8 5H4v16h16V5h-4M8 3h8v5H8ZM8 12h8m-8 4h6",
    "down": "M6 9l6 6 6-6",
    "check": "M4 12l5 5L20 6",
    "clear": "M6 6l12 12M6 18 18 6",
}

MARK = """<defs><linearGradient id="b" x2="0.9" y2="1">
<stop stop-color="#5888ff"/><stop offset="1" stop-color="#2645d5"/></linearGradient></defs>
<rect x="0" y="0" width="40" height="40" rx="11" fill="url(#b)"/>
<path fill="white" d="M9 10h6l5 9 5-9h6L20 29z"/>
<path d="M9 26l11 6 11-6" fill="none" stroke="#abcfff" stroke-width="2.5" stroke-linecap="round"/>"""

LANDSCAPE = """<defs>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#95baff"/><stop offset="1" stop-color="#e7eeff"/></linearGradient>
<linearGradient id="hill" x2="1" y2="0.6"><stop stop-color="#526fda"/><stop offset="1" stop-color="#3452bd"/></linearGradient>
<clipPath id="scene"><rect x="50" y="29" width="112" height="76" rx="8"/></clipPath></defs>
<ellipse cx="108" cy="126" rx="81" ry="5" fill="#f0f4fc"/>
<path fill="#edf3ff" d="M28 83a29 29 0 0 1 21-50q20-28 66-25t58 41q38 5 13 52H34Z"/>
<g transform="rotate(-12 108 74)"><rect x="36" y="26" width="123" height="87" rx="11" fill="#d1dfff" stroke="#bbccf8"/></g>
<g transform="rotate(8 108 74)"><rect x="56" y="19" width="119" height="88" rx="11" fill="#ebf1ff" stroke="#c7d6fb"/></g>
<rect x="44" y="24" width="124" height="92" rx="12" fill="#d9e5fd"/>
<rect x="44" y="23" width="124" height="90" rx="12" fill="white" stroke="#ccdaff"/>
<g clip-path="url(#scene)"><path d="M50 29h112v76H50z" fill="url(#sky)"/>
<circle cx="129" cy="48" r="10" fill="#fff3cf"/>
<path fill="#8ca7f3" d="M50 88l37-39 25 26 10-9 40 29v10H50Z"/>
<path fill="#edf5ff" d="M71 66l16-17 16 17-13-7-5 6-3-4Z"/>
<path fill="#758fef" d="M50 86l22-13 21 12 43-24 26 15v32H50Z"/>
<path fill="url(#hill)" d="M50 71q24 1 55 21l57-16v30H50Z"/>
<path fill="#2844ad" d="M51 105q34-16 77-13l34-9v22Z"/></g>
<circle cx="159" cy="100" r="24" fill="#3560ea" stroke="white" stroke-width="4"/>
<path d="M159 89v20m-8-8 8 8 8-8" fill="none" stroke="white" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M22 48v10m-5-5h10m158-26v12m-6-6h12" stroke="#859ff5" stroke-width="2.5" stroke-linecap="round"/>
<circle cx="197" cy="73" r="3" fill="#b0c7ff"/><circle cx="18" cy="93" r="2.5" fill="#6c8ef4"/>"""


def artwork(content, width, height, viewbox):
    ratio = max(2, QApplication.instance().devicePixelRatio())
    pixmap = QPixmap(round(width * ratio), round(height * ratio))
    pixmap.fill(Qt.transparent)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {viewbox}">{content}</svg>'
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


@lru_cache(maxsize=96)
def icon(name, color=MUTED, size=18):
    path = f'<path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>'
    img = artwork(path, size, size, "24 24")
    result = QIcon(img)
    result.addPixmap(img, QIcon.Disabled)
    return result


def button(text, action, glyph=None, role="secondary"):
    btn = QPushButton(text)
    btn.setObjectName(role)
    btn.setCursor(Qt.PointingHandCursor)
    btn.setAutoDefault(False)
    if glyph:
        color = {"primary": "#ffffff", "link": BLUE, "danger": RED}.get(role, INK)
        btn.setIcon(icon(glyph, color))
        btn.setIconSize(QSize(18, 18))
    btn.clicked.connect(action)
    return btn


def label(text="", role=""):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setObjectName(role)
    return item


STYLE = """
QMenu {background: white; padding: 5px; border: 1px solid #d6ddea;}
QMenu::item {padding: 5px 14px;}
QMenu::item:selected {background: #edf2ff;}
QWidget {color: #182540; font-size: 14px;}
QMainWindow, QDialog {background: #f4f6fb;}
QFrame#header {background: #fff; border-bottom: 1px solid #dfe5ef;}
QFrame#panel {background: #fff; border: 1px solid #dee4ef; border-radius: 16px;}
QLabel {background: transparent;}
QLabel#brand {font-size: 19px; font-weight: 700;}
QLabel#heading {font-size: 19px; font-weight: 650; min-height: 32px;}
QLabel#field {font-weight: 600;}
QLabel#muted, QLabel#issue {font-size: 13px; color: #60708a;}
QLabel#issue {color: #b53745;}
QLabel#badge {font-size: 13px; font-weight: 600; border-radius: 9px; color: #305ce8; background: #ebf0ff; padding: 2px 9px;}
QFrame#rule {background: #e6ebf3;}
QPushButton {background: white; border: 1px solid #d6ddea; border-radius: 8px; padding: 0 13px; min-height: 34px; font-weight: 500;}
QPushButton:hover {background: #f3f6fe; border-color: #a1b3df;}
QPushButton:pressed {background: #e3ebff;}
QPushButton#link, QPushButton#quiet {border-color: transparent; background: transparent; padding: 0px 7px; min-height: 30px;}
QPushButton#link {color: #305ce8;}
QPushButton#link:hover, QPushButton#quiet:hover {background: #eff3ff;}
QPushButton#segment {padding: 0 4px; min-height: 38px;}
QPushButton#segment:checked {border: 1px solid #4269eb; color: #274eca; background: #eef3ff; font-weight: 600;}
QPushButton#primary, QPushButton#danger {min-height: 44px; font-weight: 600; font-size: 15px; border-radius: 10px;}
QPushButton#primary {color: white; background: #305ce8; border-color: #305ce8;}
QPushButton#primary:hover {background: #224dd9;}
QPushButton#primary:pressed {background: #1c40b4;}
QPushButton#danger {background: #fff2f3; border-color: #efc3c7; color: #b53745;}
QPushButton#danger:hover {background: #ffe7ea;}
QPushButton:disabled, QPushButton#link:disabled, QPushButton#quiet:disabled {color: #93a0b6;}
QPushButton#primary:disabled {color: white; background: #96aef6; border-color: #96aef6;}
QPushButton:focus, QPushButton#link:focus, QPushButton#quiet:focus, QPushButton#segment:focus {border-color: #456fea;}
QPlainTextEdit, QLineEdit, QComboBox {background: #fafbfe; border: 1px solid #d3dceb; border-radius: 9px; padding: 8px 10px; selection-background-color: #305ce8; selection-color: white;}
QLineEdit, QComboBox {min-height: 21px;}
QComboBox::drop-down {border: none; width: 28px;}
QPlainTextEdit:focus, QLineEdit:focus, QComboBox:focus {background: white; border-color: #4269eb;}
QPlainTextEdit:disabled, QLineEdit:disabled, QComboBox:disabled {color: #6b7791; background: #f3f5fa;}
QComboBox QAbstractItemView {background: white; selection-background-color: #eaf0ff; selection-color: #224dd9;}
QCheckBox {spacing: 8px; background: transparent;}
QCheckBox::indicator {width: 17px; height: 17px;}
QListView {background: transparent; border: none; outline: none;}
QProgressBar {border: none; background: #e8edf7; border-radius: 3px; max-height: 6px;}
QProgressBar::chunk {background: #3867f1; border-radius: 3px;}
QScrollBar:vertical {width: 8px; background: transparent;}
QScrollBar::handle:vertical {background: #cdd6e8; border-radius: 4px; min-height: 24px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height: 0;}
QToolTip {background: #182540; color: white; padding: 5px; border: none;}
"""
