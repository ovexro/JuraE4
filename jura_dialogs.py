"""Pop-ups in the app's own dark and gold look (instead of system message boxes)."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from jura_theme import (
    BG_CARD, BG_ELEVATED, BORDER, GOLD, GOLD_DIMMED, GOLD_LIGHT, TEXT, TEXT_DARK, TEXT_MID,
)

STYLE = f"""
QFrame#dialogCard {{ background: {BG_CARD}; border: 1px solid {GOLD_DIMMED}; border-radius: 18px; }}
QLabel {{ background: transparent; border: none; color: {TEXT_MID}; font-size: 14px; }}
QLabel#dialogTitle {{ color: {TEXT}; font-size: 20px; font-weight: 600; }}
QPushButton {{
    background: transparent; color: {TEXT_MID}; border: 1px solid {GOLD_DIMMED};
    border-radius: 10px; padding: 0 14px; min-height: 42px; font-size: 13px; font-weight: 600;
}}
QPushButton:hover {{ border-color: {GOLD}; color: {TEXT}; }}
QPushButton#primary {{ background: {GOLD}; color: {TEXT_DARK}; border: none; }}
QPushButton#primary:hover {{ background: {GOLD_LIGHT}; }}
QLineEdit, QComboBox {{
    background: {BG_ELEVATED}; color: {TEXT}; border: 1px solid {BORDER};
    border-radius: 10px; padding: 0 12px; min-height: 40px; font-size: 13px;
}}
QLineEdit:focus, QComboBox:focus {{ border-color: {GOLD_DIMMED}; }}
QComboBox QAbstractItemView {{
    background: {BG_CARD}; color: {TEXT};
    selection-background-color: {GOLD}; selection-color: {TEXT_DARK};
}}
"""


class Dialog(QDialog):
    """Frameless card: title, text, optional widgets in `body`, buttons below."""

    def __init__(self, title, text="", parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(title)
        self.setModal(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame(objectName="dialogCard")
        card.setStyleSheet(STYLE)
        card.setFixedWidth(500)
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(14)
        heading = QLabel(title, objectName="dialogTitle")
        heading.setAlignment(Qt.AlignCenter)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        if text:
            label = QLabel(text)
            label.setAlignment(Qt.AlignCenter)
            label.setWordWrap(True)
            layout.addWidget(label)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        layout.addLayout(self.body)
        layout.addSpacing(8)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(12)
        layout.addLayout(self.buttons)

    def add_button(self, text, result, primary=False):
        button = QPushButton(text)
        button.setCursor(Qt.PointingHandCursor)
        if primary:
            button.setObjectName("primary")
        button.setAutoDefault(primary)
        button.clicked.connect(lambda: self.done(result))
        self.buttons.addWidget(button)
        return button


def ask(parent, title, text, yes, no):
    dialog = Dialog(title, text, parent)
    dialog.add_button(no, QDialog.Rejected)
    dialog.add_button(yes, QDialog.Accepted, primary=True)
    return dialog.exec_() == QDialog.Accepted


def tell(parent, title, text, ok="OK"):
    dialog = Dialog(title, text, parent)
    dialog.add_button(ok, QDialog.Accepted, primary=True)
    dialog.exec_()
