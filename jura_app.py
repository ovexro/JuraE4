"""
JURA Desktop Control — Premium coffee machine dashboard
"""

import datetime
import json
import logging
import sys
import os
import shutil
import time
from logging.handlers import RotatingFileHandler
from PyQt5.QtWidgets import (
    QProgressBar,
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QFrame, QStackedWidget,
    QActionGroup, QGraphicsDropShadowEffect, QDialog, QScrollArea, QLineEdit, QSystemTrayIcon, QMenu, QAction,
)
from PyQt5.QtCore import QPropertyAnimation, Qt, QTimer, QPointF, QRectF, QUrl, pyqtSignal, QLockFile, QProcess
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtGui import (
    QFont, QColor, QPainter, QPen, QPainterPath, QLinearGradient,
    QRadialGradient, QPalette, QIcon, QDesktopServices,
)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
from jura_protocol import E4_PRODUCTS, Product
from jura_wifi_v2 import WiFiV2Manager, MachineStatistics, DEFAULT_DONGLE_IP, DONGLE_PORT
from switchbot_power import BotPower, BotSetupDialog
from jura_dialogs import Dialog, ask, tell
from jura_i18n import LANGUAGES, set_language, tr, tr_msg
import jura_history
import jura_info

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

from jura_theme import (  # noqa: F401
    BG, BG_ELEVATED, BG_CARD, BG_CARD_HVR, BORDER, GOLD, GOLD_LIGHT, GOLD_DARK,
    GOLD_DIMMED, TEXT, TEXT_DIM, TEXT_MID, TEXT_DARK, GREEN, AMBER, RED,
)

# Brewing animation colors
COFFEE_DARK  = "#2c1810"
COFFEE_MID   = "#4a2c1a"
COFFEE_LIGHT = "#6b3a20"
CREMA        = "#c4956a"
CREMA_LIGHT  = "#d4a878"
CUP_WHITE    = "#e8e0d4"
CUP_SHADOW   = "#b8b0a4"
CUP_RIM      = "#f5f0e8"

FONT_FAMILY = '"Noto Sans", "Cantarell", "Ubuntu", "Segoe UI", sans-serif'

STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: {FONT_FAMILY};
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: {BG};
    width: 6px;
    margin: 0;
    border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER};
    min-height: 40px;
    border-radius: 3px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""


def make_font(size=13, weight=QFont.Normal, spacing=0):
    f = QFont()
    f.setPointSize(size)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


def card_shadow():
    s = QGraphicsDropShadowEffect()
    s.setBlurRadius(32)
    s.setOffset(0, 4)
    s.setColor(QColor(0, 0, 0, 90))
    return s


def tooltip_style():
    """Set on the widget itself: an ancestor's transparent background would
    otherwise leave the tooltip a dark, unreadable box."""
    return (f" QToolTip {{ color: {TEXT}; background-color: {BG_ELEVATED};"
            f" border: 1px solid {GOLD_DIMMED}; padding: 5px 9px; }}")


def clock_widget(alignment):
    label = QLabel()
    label.setFont(make_font(11))
    label.setStyleSheet(f"QLabel {{ color: {TEXT_MID}; background: transparent; border: none; }}"
                        + tooltip_style())
    label.setAlignment(alignment | Qt.AlignVCenter)
    label.setToolTip(jura_info.zone_name())
    return label


def weather_widget(alignment):
    button = QPushButton()
    button.setFont(make_font(11))
    button.setCursor(Qt.PointingHandCursor)
    side = "right" if alignment == Qt.AlignRight else "left"
    button.setStyleSheet(
        f"QPushButton {{ color: {TEXT_MID}; background: transparent; border: none;"
        f" text-align: {side}; }} QPushButton:hover {{ color: {GOLD_LIGHT}; }}" + tooltip_style())
    return button


# ---------------------------------------------------------------------------
# Custom Widgets
# ---------------------------------------------------------------------------

class CoffeeCupIcon(QWidget):
    """Hand-painted minimalist coffee cup."""

    def __init__(self, style="coffee", size=90, parent=None):
        super().__init__(parent)
        self._style = style
        self.setFixedSize(size, size)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        gold = QColor(GOLD)
        gold_faint = QColor(GOLD)
        gold_faint.setAlpha(50)

        # Cup dimensions per style
        ratios = {
            "ristretto": (0.44, 0.38),
            "espresso":  (0.50, 0.42),
            "coffee":    (0.58, 0.52),
        }
        ch_ratio, cw_ratio = ratios.get(self._style, (0.55, 0.48))
        cup_h = h * ch_ratio
        cup_w = w * cw_ratio
        cup_top = cy + h * 0.04
        cup_bot = cup_top + cup_h
        taper = cup_w * 0.07

        pen = QPen(gold, 2.2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)

        # Cup body
        body = QPainterPath()
        body.moveTo(cx - cup_w / 2, cup_top)
        body.lineTo(cx - cup_w / 2 + taper, cup_bot)
        body.quadTo(cx, cup_bot + cup_h * 0.09, cx + cup_w / 2 - taper, cup_bot)
        body.lineTo(cx + cup_w / 2, cup_top)
        p.drawPath(body)

        # Fill (coffee level)
        fill_top = cup_top + cup_h * 0.22
        fill = QPainterPath()
        inset = taper * (fill_top - cup_top) / cup_h
        left_at_fill = cx - cup_w / 2 + inset
        right_at_fill = cx + cup_w / 2 - inset
        fill.moveTo(left_at_fill, fill_top)
        fill.lineTo(cx - cup_w / 2 + taper, cup_bot)
        fill.quadTo(cx, cup_bot + cup_h * 0.09, cx + cup_w / 2 - taper, cup_bot)
        fill.lineTo(right_at_fill, fill_top)
        fill.closeSubpath()
        fill_grad = QLinearGradient(cx, fill_top, cx, cup_bot)
        fill_grad.setColorAt(0, QColor(200, 166, 98, 35))
        fill_grad.setColorAt(1, QColor(200, 166, 98, 60))
        p.setPen(Qt.NoPen)
        p.setBrush(fill_grad)
        p.drawPath(fill)

        # Handle
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        ht = cup_top + cup_h * 0.15
        hb = cup_top + cup_h * 0.70
        hr = cx + cup_w / 2 + cup_w * 0.28
        handle = QPainterPath()
        handle.moveTo(cx + cup_w / 2, ht)
        handle.cubicTo(hr, ht, hr, hb, cx + cup_w / 2, hb)
        p.drawPath(handle)

        # Saucer
        sy = cup_bot + cup_h * 0.09
        sw = cup_w * 0.95
        p.setPen(QPen(gold, 2.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx - sw / 2, sy), QPointF(cx + sw / 2, sy))

        # Steam
        steam_pen = QPen(QColor(GOLD_LIGHT), 1.4, Qt.SolidLine, Qt.RoundCap)
        for i, xoff in enumerate([-0.14, 0.02, 0.16]):
            alpha = 65 - i * 12
            sc = QColor(GOLD_LIGHT)
            sc.setAlpha(alpha)
            steam_pen.setColor(sc)
            p.setPen(steam_pen)
            sx = cx + cup_w * xoff
            sy_base = cup_top - 4
            steam = QPainterPath()
            steam.moveTo(sx, sy_base)
            a = 3.5 + i * 0.5
            steam.cubicTo(sx - a, sy_base - 11, sx + a, sy_base - 22, sx - 1, sy_base - 32)
            p.drawPath(steam)
        p.end()


class StrengthSelector(QWidget):
    """Row of clickable dots for coffee strength."""
    changed = pyqtSignal(int)

    def __init__(self, value=4, max_val=8, parent=None):
        super().__init__(parent)
        self._value = value
        self._max = max_val
        self._dot_r = 10
        self._gap = 9
        self.setFixedSize(self._max * (self._dot_r * 2 + self._gap), self._dot_r * 2 + 8)
        self.setCursor(Qt.PointingHandCursor)

    @property
    def value(self):
        return self._value

    def set_value(self, v):
        self._value = max(1, min(v, self._max))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self._dot_r
        step = r * 2 + self._gap
        y = self.height() / 2
        for i in range(self._max):
            x = r + i * step
            if i < self._value:
                grad = QRadialGradient(x, y, r)
                grad.setColorAt(0, QColor(GOLD_LIGHT))
                grad.setColorAt(1, QColor(GOLD))
                p.setBrush(grad)
                p.setPen(Qt.NoPen)
            else:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(GOLD_DIMMED), 1.8))
            p.drawEllipse(QPointF(x, y), r, r)
        p.end()

    def mousePressEvent(self, event):
        step = self._dot_r * 2 + self._gap
        idx = int(event.pos().x() / step) + 1
        self.set_value(idx)
        self.changed.emit(self._value)


class TempToggle(QWidget):
    """Low / Normal / High temperature toggle."""
    changed = pyqtSignal(int)

    def __init__(self, value=1, parent=None):
        super().__init__(parent)
        self._value = value
        self._buttons = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for label, val in [(tr("Low"), 0), (tr("Normal"), 1), (tr("High"), 2)]:
            btn = QPushButton(label)
            btn.setFixedHeight(38)
            btn.setFixedWidth(60)   # 3x60 + 2x4 gaps = 188 <= card's 192 px inner width
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, v=val: self._set(v))
            layout.addWidget(btn)
            self._buttons.append((btn, val))
        self._apply_style()

    @property
    def value(self):
        return self._value

    def _set(self, v):
        self._value = v
        self._apply_style()
        self.changed.emit(v)

    def _apply_style(self):
        active = f"""
            QPushButton {{
                background-color: {GOLD};
                color: {TEXT_DARK};
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 700;
            }}
        """
        inactive = f"""
            QPushButton {{
                background-color: {BG};
                color: {TEXT_MID};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 8px;
                font-size: 13px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                border-color: {GOLD_DIMMED};
                color: {GOLD_LIGHT};
            }}
        """
        for btn, val in self._buttons:
            btn.setStyleSheet(active if self._value == val else inactive)


class StatusLED(QWidget):
    """Small connection indicator dot."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._color = QColor(TEXT_DIM)
        self.setFixedSize(12, 12)

    def set_connected(self):
        self._color = QColor(GREEN)
        self.update()

    def set_disconnected(self):
        self._color = QColor(TEXT_DIM)
        self.update()

    def set_warning(self):
        self._color = QColor(AMBER)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        glow = QRadialGradient(6, 6, 6)
        glow.setColorAt(0, self._color)
        c = QColor(self._color)
        c.setAlpha(0)
        glow.setColorAt(1, c)
        p.setBrush(glow)
        p.drawEllipse(0, 0, 12, 12)
        p.end()


class AlertPill(QFrame):
    """Colored status pill for alerts."""

    SEVERITY_COLORS = {
        "success": (GREEN, "#0a2010"),
        "warning": (AMBER, "#1a1400"),
        "error": (RED, "#1a0808"),
        "info": (TEXT_MID, BG_ELEVATED),
        "water": ("#4aa8e8", "#08182a"),
        "calm": ("#3fc1b0", "#06201d"),
        "gold": (GOLD, "#1c1608"),
    }
    # what a state means wins over the severity the protocol table gives it
    STATE_COLORS = {
        "Heating up": "error", "Rinsing": "water", "Coffee rinsing": "water",
        "System filling": "water", "Fill system": "water",
        "Please wait": "warning", "Machine busy": "warning",
        "Energy save": "calm", "Welcome": "gold", "Goodbye": "gold",
        "Enjoy your coffee": "success", "Finishing": "gold",
        "Grinding": "warning", "Preparing": "gold", "Pouring": "gold",
        "Open the tap": "water", "Close the tap": "water",
    }
    # things in progress get moving dots
    WORKING = ("Heating up", "Rinsing", "Coffee rinsing", "System filling",
               "Please wait", "Machine busy", "Reconnecting...", "Finishing",
               "Grinding", "Preparing", "Pouring", "Open the tap", "Close the tap")

    def __init__(self, text, severity="info", parent=None):
        super().__init__(parent)
        severity = self.STATE_COLORS.get(text, severity)
        working = text in self.WORKING
        text = tr(text)
        fg, bg = self.SEVERITY_COLORS.get(severity, (TEXT_DIM, BG_ELEVATED))
        # scoped by name: a bare "QFrame" rule also padded the label and cut it
        self.setObjectName("pill")
        self.setStyleSheet(f"""
            QFrame#pill {{ background-color: {bg}; border: 1px solid {fg};
                           border-radius: 15px; }}
        """)
        lbl = QLabel(text, self)
        lbl.setStyleSheet(f"color: {fg}; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 7, 16, 7)
        lay.addWidget(lbl, alignment=Qt.AlignCenter)
        if working:
            self._label, self._text, self._dots = lbl, text.rstrip(". \u2026"), 0
            self._colors = (fg, bg)
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._tick()
            self._timer.start(450)

    def _tick(self):
        """One more dot each time; the unlit ones keep the width steady."""
        self._dots = self._dots % 3 + 1
        fg, bg = self._colors
        self._label.setText(
            f'{self._text} <span style="color:{fg}">{"." * self._dots}</span>'
            f'<span style="color:{bg}">{"." * (3 - self._dots)}</span>')


# ---------------------------------------------------------------------------
# Brewing Animation
# ---------------------------------------------------------------------------

class BrewingAnimationWidget(QWidget):
    """Live brewing animation — cup fills with coffee, steam rises, progress ring."""
    finished = pyqtSignal()

    def __init__(self, volume_ml=120, style="coffee", parent=None):
        super().__init__(parent)
        self._volume_ml = volume_ml
        self._style = style
        self._progress = 0.0
        self._target_progress = 0.0  # live target from machine
        self._frame = 0
        self._active = False
        self._poured_ml = 0     # as counted by the machine
        self._live_mode = False  # True when driven by real machine data
        self._waiting = True  # True until the first live data
        self._stage = 0        # stage code the machine reports with its progress
        self._grinds = True    # False for hot water
        self._pour_start = None
        self._last_rise = 0.0
        self._show_enjoy = False  # True after 100% — shows completion message
        self._steam_particles = []
        self.setFixedSize(220, 280)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def _draw_working(self, painter, rect, word):
        """The word with one, two, three dots; the word itself stays put."""
        metrics = painter.fontMetrics()
        left = rect.x() + (rect.width() - metrics.horizontalAdvance(word + " ...")) / 2
        painter.drawText(QRectF(left, rect.y(), rect.width(), rect.height()),
                         Qt.AlignLeft | Qt.AlignVCenter,
                         word + " " + "." * (self._frame // 14 % 3 + 1))

    def start(self, volume_ml=None):
        if volume_ml is not None:
            self._volume_ml = volume_ml
        self._progress = 0.0
        self._target_progress = 0.0
        self._frame = 0
        self._poured_ml = 0
        self._active = True
        self._live_mode = False
        self._waiting = True
        self._stage = 0
        self._pour_start = None
        self._instruction = ""
        self._show_enjoy = False
        self._init_steam()
        self._timer.start()
        self.update()

    GRINDING = 0x39
    _instruction = ""       # something the user has to do at the machine

    def set_instruction(self, text):
        self._instruction = text
        self.update()

    def set_live_progress(self, percent: int, stage: int = 0):
        """Set progress from real machine data (0-100%). Switches to live mode."""
        self._live_mode = True
        self._waiting = False
        self._instruction = ""
        target = min(percent, 100) / 100.0
        if target > self._target_progress:
            self._last_rise = time.monotonic()
            if self._pour_start is None:
                self._pour_start = (self._last_rise, target)
        self._target_progress = target
        self._stage = stage
        if percent >= 100 and self._active and not self._show_enjoy:
            self._show_enjoy = True
            QTimer.singleShot(2500, self.stop)

    def set_poured(self, ml):
        self._poured_ml = ml
        self.update()

    def stop(self):
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        self.finished.emit()

    def _tick(self):
        self._frame += 1
        if self._live_mode:
            # Smoothly interpolate toward real target
            target = self._target_progress
            diff = target - self._progress
            if diff > 0.002 or target in (0.0, 1.0):
                self._progress += diff * 0.12
                if abs(diff) < 0.002:
                    self._progress = target
            elif self._pour_start is not None:
                # the machine reports every ~2 s: keep pouring at the pace
                # seen so far, never more than one step ahead of it
                since, first = self._pour_start
                took = self._last_rise - since
                rate = (target - first) / took if took > 0 and target > first else 0.04
                rate = min(max(rate, 0.02), 0.12)
                self._progress = min(self._progress + rate * 0.033,
                                     max(self._progress, min(target + 0.09, 0.99)))
        self._update_steam()
        self.update()

    # -- Steam particle system --

    def _init_steam(self):
        import random
        self._steam_particles = [self._new_particle(random.uniform(0, 0.8)) for _ in range(6)]

    def _new_particle(self, age=0.0):
        import random
        return {
            'x': random.uniform(-0.3, 0.3),
            'age': age,
            'max_age': random.uniform(0.6, 1.1),
            'speed': random.uniform(0.008, 0.014),
            'amp': random.uniform(2.0, 5.5),
            'phase': random.uniform(0, 6.28),
        }

    def _update_steam(self):
        import random
        for p in self._steam_particles:
            p['age'] += p['speed']
        self._steam_particles = [p for p in self._steam_particles if p['age'] < p['max_age']]
        target = int(3 + 7 * self._progress)
        while len(self._steam_particles) < target:
            self._steam_particles.append(self._new_particle())

    # -- Paint --

    def paintEvent(self, _event):
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx = w / 2

        cfg = {
            "ristretto": (70, 55, 110),
            "espresso": (80, 65, 100),
            "coffee": (95, 80, 85),
        }.get(self._style, (95, 80, 85))
        cup_w, cup_h, cup_top = cfg
        cup_bot = cup_top + cup_h
        taper = cup_w * 0.08

        # Progress ring (behind cup)
        ring_cx, ring_cy = cx, cup_top + cup_h / 2
        ring_r = max(cup_w, cup_h) / 2 + 22
        p.setPen(QPen(QColor(BORDER), 3))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(ring_cx, ring_cy), ring_r, ring_r)
        p.setPen(QPen(QColor(GOLD), 3, Qt.SolidLine, Qt.RoundCap))
        arc_rect = QRectF(ring_cx - ring_r, ring_cy - ring_r, ring_r * 2, ring_r * 2)
        span = -int(self._progress * 360 * 16)
        p.drawArc(arc_rect, 90 * 16, span)

        # Cup body (ceramic)
        cup_path = QPainterPath()
        cup_path.moveTo(cx - cup_w / 2, cup_top)
        cup_path.lineTo(cx - cup_w / 2 + taper, cup_bot)
        cup_path.quadTo(cx, cup_bot + cup_h * 0.1, cx + cup_w / 2 - taper, cup_bot)
        cup_path.lineTo(cx + cup_w / 2, cup_top)
        cup_path.closeSubpath()

        cup_grad = QLinearGradient(cx - cup_w / 2, cup_top, cx + cup_w / 2, cup_top)
        cup_grad.setColorAt(0.0, QColor(CUP_SHADOW))
        cup_grad.setColorAt(0.3, QColor(CUP_WHITE))
        cup_grad.setColorAt(0.7, QColor(CUP_WHITE))
        cup_grad.setColorAt(1.0, QColor(CUP_SHADOW))
        p.setPen(QPen(QColor(CUP_RIM), 1.5))
        p.setBrush(cup_grad)
        p.drawPath(cup_path)

        # Handle
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(CUP_SHADOW), 2.5, Qt.SolidLine, Qt.RoundCap))
        ht = cup_top + cup_h * 0.15
        hb = cup_top + cup_h * 0.75
        hr = cx + cup_w / 2 + cup_w * 0.22
        handle = QPainterPath()
        handle.moveTo(cx + cup_w / 2 - 1, ht)
        handle.cubicTo(hr, ht, hr, hb, cx + cup_w / 2 - 1, hb)
        p.drawPath(handle)

        # Saucer
        sy = cup_bot + cup_h * 0.10
        p.setPen(QPen(QColor(CUP_SHADOW), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx - cup_w * 0.6, sy), QPointF(cx + cup_w * 0.6, sy))

        # Coffee filling
        if self._progress > 0.01:
            fill_frac = self._progress
            fill_top = cup_bot - (cup_h * 0.85) * fill_frac
            fill_top = max(fill_top, cup_top + cup_h * 0.10)
            frac_from_top = (fill_top - cup_top) / cup_h
            left_f = (cx - cup_w / 2) + taper * frac_from_top
            right_f = (cx + cup_w / 2) - taper * frac_from_top

            fill_path = QPainterPath()
            fill_path.moveTo(left_f, fill_top)
            fill_path.lineTo(cx - cup_w / 2 + taper, cup_bot)
            fill_path.quadTo(cx, cup_bot + cup_h * 0.1, cx + cup_w / 2 - taper, cup_bot)
            fill_path.lineTo(right_f, fill_top)
            fill_path.closeSubpath()

            coffee_grad = QLinearGradient(cx, cup_bot, cx, fill_top)
            coffee_grad.setColorAt(0.0, QColor(COFFEE_DARK))
            coffee_grad.setColorAt(0.7, QColor(COFFEE_MID))
            coffee_grad.setColorAt(0.95, QColor(COFFEE_LIGHT))
            coffee_grad.setColorAt(1.0, QColor(CREMA))
            p.setPen(Qt.NoPen)
            p.setBrush(coffee_grad)
            p.save()
            p.setClipPath(cup_path)
            p.drawPath(fill_path)
            p.restore()

            # Crema line
            if fill_frac > 0.05:
                crema_w = right_f - left_f - 4
                cc = QColor(CREMA_LIGHT)
                cc.setAlpha(int(120 * min(1.0, fill_frac * 3)))
                p.setPen(Qt.NoPen)
                p.setBrush(cc)
                p.drawEllipse(QPointF(cx, fill_top + 1), crema_w / 2, 3)

        # Pouring stream
        if 0.02 < self._progress < 0.98:
            spout_y = cup_top - 30
            stream_bot = fill_top if self._progress > 0.01 else cup_top + cup_h * 0.15
            wobble = math.sin(self._frame * 0.15) * 1.2
            sc = QColor(COFFEE_DARK)
            sc.setAlpha(200)
            p.setPen(Qt.NoPen)
            p.setBrush(sc)
            p.drawRect(QRectF(cx - 1.75 + wobble, spout_y, 3.5, stream_bot - spout_y))
            # Splash droplets
            for i in range(3):
                dx = math.sin(self._frame * 0.2 + i * 2.1) * 8
                dy = math.cos(self._frame * 0.25 + i * 1.7) * 4
                dc = QColor(COFFEE_MID)
                dc.setAlpha(100)
                p.setBrush(dc)
                p.drawEllipse(QPointF(cx + dx, stream_bot + dy), 1.5, 1.5)

        # Steam particles
        for sp in self._steam_particles:
            alpha = 1.0 - (sp['age'] / sp['max_age'])
            alpha *= min(1.0, self._progress * 4)
            if alpha < 0.02:
                continue
            stc = QColor(CUP_WHITE)
            stc.setAlpha(int(alpha * 55))
            base_y = fill_top if self._progress > 0.01 else cup_top
            x = cx + sp['x'] * cup_w + math.sin(sp['phase'] + sp['age'] * 4) * sp['amp']
            y = base_y - sp['age'] * 50
            radius = 3 + sp['age'] * 8
            p.setPen(Qt.NoPen)
            p.setBrush(stc)
            p.drawEllipse(QPointF(x, y), radius, radius)

        # Percentage (above ring, always shown)
        p.setPen(QColor(GOLD))
        p.setFont(make_font(9))
        p.drawText(QRectF(ring_cx - 20, ring_cy - ring_r - 18, 40, 16),
                   Qt.AlignCenter, f"{int(self._progress * 100)}%")

        # Text baseline — always below both saucer and ring bottom
        text_base = max(sy, ring_cy + ring_r) + 4

        # Bottom text — four states: enjoy / waiting / heating / normal
        if self._show_enjoy:
            # Completion: "Enjoy your coffee!"
            p.setPen(QColor(GOLD))
            p.setFont(make_font(14, QFont.DemiBold, spacing=1))
            p.drawText(QRectF(0, text_base + 6, w, 30), Qt.AlignCenter,
                       tr("Enjoy your coffee!") if self._grinds else tr("Close the tap"))
        elif self._instruction:
            p.setPen(QColor("#4aa8e8"))
            p.setFont(make_font(13, QFont.DemiBold))
            self._draw_working(p, QRectF(0, text_base + 6, w, 24), tr(self._instruction))
        elif self._waiting and self._progress < 0.01:
            # Waiting for machine — pulsing "Preparing..."
            pulse = 0.5 + 0.5 * math.sin(self._frame * 0.06)
            wait_color = QColor(GOLD_LIGHT)
            wait_color.setAlpha(int(120 + 100 * pulse))
            p.setPen(wait_color)
            p.setFont(make_font(13, QFont.DemiBold))
            p.drawText(QRectF(0, text_base + 6, w, 24), Qt.AlignCenter,
                       tr("Preparing\u2026"))
        elif self._live_mode and self._target_progress == 0:
            # nothing in the cup yet
            grinding = self._grinds and self._stage == self.GRINDING
            pulse = 0.5 + 0.5 * math.sin(self._frame * 0.08)
            color = QColor(AMBER if grinding else GOLD_LIGHT)
            color.setAlpha(int(160 + 80 * pulse))
            p.setPen(color)
            p.setFont(make_font(13, QFont.DemiBold))
            self._draw_working(p, QRectF(0, text_base + 6, w, 24),
                               tr("Grinding") if grinding else tr("Preparing"))
        else:
            p.setPen(QColor(GOLD_LIGHT))
            p.setFont(make_font(11, QFont.DemiBold))
            p.drawText(QRectF(0, text_base + 6, w, 24), Qt.AlignCenter,
                       f"{self._poured_ml} / {self._volume_ml} ml")
            if self._live_mode:
                p.setPen(QColor(AMBER))
                p.setFont(make_font(9))
                self._draw_working(p, QRectF(0, text_base + 28, w, 18), tr("Pouring"))
        p.end()


# ---------------------------------------------------------------------------
# Product Card
# ---------------------------------------------------------------------------

class BrewButton(QPushButton):
    """BREW button. While the machine wraps up a drink it fills with gold, so
    one glance tells how long until the next one."""

    _since = None
    _length = 1.0

    def __init__(self, text):
        super().__init__(text)
        self._fill_timer = QTimer(self)
        self._fill_timer.setInterval(50)
        self._fill_timer.timeout.connect(self.update)

    def start_fill(self, ms):
        self._since, self._length = time.monotonic(), ms / 1000.0
        self._fill_timer.start()
        self.update()

    def stop_fill(self):
        self._since = None
        self._fill_timer.stop()
        self.update()

    @property
    def filling(self):
        return self._since is not None

    def paintEvent(self, event):
        if self._since is None:
            super().paintEvent(event)
            return
        done = min(1.0, (time.monotonic() - self._since) / self._length)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(shape)
        p.fillRect(self.rect(), QColor(BORDER))
        p.fillRect(QRectF(0, 0, self.width() * done, self.height()), QColor(GOLD_DARK))
        p.setPen(QColor(TEXT))
        p.setFont(make_font(10, QFont.Bold, spacing=1))
        p.drawText(self.rect(), Qt.AlignCenter, tr("FINISHING\u2026"))
        p.end()


class ProductCard(QFrame):
    brew_requested = pyqtSignal(int, int, int, int, int)  # code, strength, vol_ml, step, temp
    brew_anim_finished = pyqtSignal()  # emitted when this card's brew animation completes

    def __init__(self, product: Product, saved_prefs=None, parent=None):
        super().__init__(parent)
        self._product = product
        prefs = saved_prefs or {}
        self.setFixedWidth(240)
        self.setMinimumHeight(484)   # content (title/strength/volume/temp/BREW) needs ~470; less squeezes spacing
        self.setStyleSheet(f"""
            ProductCard {{
                background-color: {BG_CARD};
                border: 1px solid {BORDER};
                border-radius: 18px;
            }}
            ProductCard:hover {{
                background-color: {BG_CARD_HVR};
                border-color: {GOLD_DIMMED};
            }}
        """)
        self.setGraphicsEffect(card_shadow())

        # Stacked widget: page 0 = controls, page 1 = brewing animation
        card_layout = QVBoxLayout(self)
        card_layout.setContentsMargins(0, 0, 0, 0)
        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background: transparent; border: none;")
        card_layout.addWidget(self._stack)

        # Page 0: Controls
        controls = QWidget()
        controls.setStyleSheet("background: transparent; border: none;")
        layout = QVBoxLayout(controls)
        layout.setContentsMargins(24, 28, 24, 24)
        layout.setSpacing(0)

        # Page 1: Brewing animation
        self._brew_anim = BrewingAnimationWidget(product.volume_default, product.icon_style)
        self._brew_anim.finished.connect(self._on_anim_done)
        anim_page = QWidget()
        anim_page.setStyleSheet("background: transparent; border: none;")
        anim_layout = QVBoxLayout(anim_page)
        anim_layout.setContentsMargins(10, 10, 10, 10)
        anim_layout.addWidget(self._brew_anim, alignment=Qt.AlignCenter)

        self._stack.addWidget(controls)
        self._stack.addWidget(anim_page)

        # Coffee cup icon
        icon = CoffeeCupIcon(product.icon_style, size=90)
        layout.addWidget(icon, alignment=Qt.AlignCenter)
        layout.addSpacing(16)

        # Product name
        name = QLabel(tr(product.name).upper())
        name.setFont(make_font(16, QFont.DemiBold, spacing=3))
        name.setStyleSheet(f"color: {TEXT}; background: transparent; border: none;")
        name.setAlignment(Qt.AlignCenter)
        layout.addWidget(name)
        layout.addSpacing(22)

        # Strength (hidden for Hot Water where max=0)
        init_strength = prefs.get("strength", product.strength_default)
        self._strength = StrengthSelector(init_strength, max(product.strength_max, 1))
        if product.strength_max > 0:
            str_label = QLabel(tr("STRENGTH"))
            str_label.setFont(make_font(10, QFont.DemiBold, spacing=2))
            str_label.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
            layout.addWidget(str_label)
            layout.addSpacing(6)
            layout.addWidget(self._strength)
            layout.addSpacing(18)

        # Volume
        vol_label = QLabel(tr("VOLUME"))
        vol_label.setFont(make_font(10, QFont.DemiBold, spacing=2))
        vol_label.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
        layout.addWidget(vol_label)
        layout.addSpacing(6)

        vol_row = QHBoxLayout()
        vol_row.setSpacing(10)
        self._slider = QSlider(Qt.Horizontal)
        self._slider.setMinimum(product.volume_min)
        self._slider.setMaximum(product.volume_max)
        self._slider.setSingleStep(product.volume_step)
        self._slider.setPageStep(product.volume_step * 2)
        self._slider.setValue(prefs.get("volume", product.volume_default))
        self._slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{
                background: {BORDER};
                height: 8px;
                border-radius: 4px;
            }}
            QSlider::handle:horizontal {{
                background: {GOLD};
                width: 24px;
                height: 24px;
                margin: -8px 0;
                border-radius: 12px;
            }}
            QSlider::handle:horizontal:hover {{
                background: {GOLD_LIGHT};
            }}
            QSlider::sub-page:horizontal {{
                background: {GOLD_DARK};
                border-radius: 4px;
            }}
        """)
        self._slider.setFixedHeight(26)            # room for the whole 24px handle
        vol_row.addWidget(self._slider, stretch=1)
        init_vol = prefs.get("volume", product.volume_default)
        self._vol_label = QLabel(f"{self._snap_volume(init_vol)} ml")
        self._vol_label.setFixedWidth(70)
        self._vol_label.setFont(make_font(12, QFont.DemiBold))
        self._vol_label.setStyleSheet(f"color: {GOLD_LIGHT}; background: transparent; border: none;")
        self._vol_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        vol_row.addWidget(self._vol_label)
        layout.addLayout(vol_row)

        self._slider.valueChanged.connect(self._on_vol_changed)
        layout.addSpacing(18)

        # Temperature
        temp_label = QLabel(tr("TEMPERATURE"))
        temp_label.setFont(make_font(10, QFont.DemiBold, spacing=2))
        temp_label.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
        layout.addWidget(temp_label)
        layout.addSpacing(6)
        self._temp = TempToggle(prefs.get("temperature", product.temp_default))
        layout.addWidget(self._temp)

        layout.addStretch(1)
        layout.addSpacing(12)

        # Brew button
        self._brew_btn = BrewButton(tr("BREW"))
        self._brew_btn.setFixedHeight(54)
        self._brew_btn.setCursor(Qt.PointingHandCursor)
        self._brew_btn.setFont(make_font(12, QFont.Bold, spacing=3))
        self._brew_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {GOLD};
                color: {TEXT_DARK};
                border: none;
                border-radius: 12px;
            }}
            QPushButton:hover {{
                background-color: {GOLD_LIGHT};
            }}
            QPushButton:pressed {{
                background-color: {GOLD_DARK};
            }}
            QPushButton:disabled {{
                background-color: {BORDER};
                color: {TEXT_DIM};
            }}
        """)
        self._brew_btn.clicked.connect(self._on_brew)
        layout.addWidget(self._brew_btn)

    def _snap_volume(self, val):
        step = self._product.volume_step
        return round(val / step) * step

    def _on_vol_changed(self, val):
        snapped = self._snap_volume(val)
        self._vol_label.setText(f"{snapped} ml")

    def _on_brew(self):
        vol = self._snap_volume(self._slider.value())
        self.brew_requested.emit(
            self._product.code,
            self._strength.value,
            vol,
            self._product.volume_step,
            self._temp.value,
        )

    def set_brewing(self, active):
        if active:
            vol = self._snap_volume(self._slider.value())
            self._brew_anim._grinds = self._product.code != 0x0D
            self._brew_anim.start(volume_ml=vol)
            self._stack.setCurrentIndex(1)
            self._brew_btn.setEnabled(False)
        else:
            if self._brew_anim._active:
                self._brew_anim.stop()
            self._stack.setCurrentIndex(0)
            self._brew_btn.setText(tr("BREW"))
            self._brew_btn.setEnabled(True)

    def set_brew_locked(self, locked):
        """Disable/enable BREW button without showing animation (for non-active cards)."""
        self._brew_btn.setEnabled(not locked)

    def _on_anim_done(self):
        self._stack.setCurrentIndex(0)
        self._brew_btn.setText(tr("BREW"))
        self._brew_btn.setEnabled(True)
        self.brew_anim_finished.emit()


# ---------------------------------------------------------------------------
# Brew Confirmation Dialog
# ---------------------------------------------------------------------------

class BrewConfirmDialog(QDialog):
    def __init__(self, product_name, strength, volume_ml, temp, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(420, 260)

        container = QFrame(self)
        container.setGeometry(0, 0, 420, 260)
        container.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_CARD};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 20px;
            }}
        """)
        container.setGraphicsEffect(card_shadow())

        lay = QVBoxLayout(container)
        lay.setContentsMargins(32, 28, 32, 24)
        lay.setSpacing(0)

        title = QLabel(tr("Brew {}?").format(tr(product_name)))
        title.setFont(make_font(18, QFont.DemiBold, spacing=1))
        title.setStyleSheet(f"color: {TEXT}; background: transparent; border: none;")
        title.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)
        lay.addSpacing(20)

        temp_name = {0: tr("Low"), 1: tr("Normal"), 2: tr("High")}.get(temp, "Normal")
        strength_text = tr("Strength: {}/3").format(strength) + "    |    " if strength > 0 else ""
        details = QLabel(
            f"{strength_text}{volume_ml} ml    |    {temp_name}"
        )
        details.setFont(make_font(13))
        details.setStyleSheet(f"color: {TEXT_MID}; background: transparent; border: none;")
        details.setAlignment(Qt.AlignCenter)
        lay.addWidget(details)
        lay.addSpacing(30)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)
        cancel = QPushButton(tr("Cancel"))
        cancel.setFixedHeight(50)
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setFont(make_font(12, QFont.DemiBold, spacing=1))
        cancel.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {TEXT_MID};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 10px;
                padding: 0 18px;
            }}
            QPushButton:hover {{
                border-color: {GOLD};
                color: {TEXT};
            }}
        """)
        cancel.clicked.connect(self.reject)
        btn_row.addWidget(cancel)

        confirm = QPushButton(tr("BREW"))
        confirm.setFixedHeight(50)
        confirm.setCursor(Qt.PointingHandCursor)
        confirm.setFont(make_font(12, QFont.Bold, spacing=3))
        confirm.setStyleSheet(f"""
            QPushButton {{
                background-color: {GOLD};
                color: {TEXT_DARK};
                border: none;
                border-radius: 10px;
                padding: 0 18px;
            }}
            QPushButton:hover {{
                background-color: {GOLD_LIGHT};
            }}
        """)
        confirm.clicked.connect(self.accept)
        btn_row.addWidget(confirm)
        lay.addLayout(btn_row)


# ---------------------------------------------------------------------------
# First-Launch Setup Screen
# ---------------------------------------------------------------------------

PCAPDROID_URL = "https://github.com/emanuele-f/PCAPdroid"
GUIDE_URL = "https://github.com/ovexro/JuraE4#first-time-setup-auth-hash"


class SetupScreen(QWidget):
    """First launch: a short guide to pairing, then the key field.

    The dongle only accepts the one-time key the J.O.E. phone app created when
    it was paired with it. The user records J.O.E. connecting, reads the key
    from the recording with tools/extract_hash.py, and pastes it here."""
    hash_submitted = pyqtSignal(str)  # the 64-char hex hash

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        row = QHBoxLayout(page)
        row.addStretch(1)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 36, 0, 40)
        column = QWidget()
        column.setFixedWidth(640)
        column.setLayout(col)
        row.addWidget(column)
        row.addStretch(1)
        scroll.setWidget(page)

        brand = QLabel("JURA")
        brand.setFont(make_font(30, QFont.Light, spacing=14))
        brand.setStyleSheet(f"color: {GOLD}; border: none;")
        brand.setAlignment(Qt.AlignCenter)
        col.addWidget(brand)
        title = QLabel(tr("Pair with your coffee machine"))
        title.setFont(make_font(17, QFont.DemiBold))
        title.setStyleSheet(f"color: {TEXT}; border: none;")
        title.setAlignment(Qt.AlignCenter)
        col.addSpacing(10)
        col.addWidget(title)
        col.addSpacing(6)
        col.addWidget(self._text(
            tr("One-time setup, about 5 minutes. The WiFi Connect dongle only talks to a "
            "device that knows the key the J.O.E. phone app received when it was paired. "
            "You'll read that key from a short recording of J.O.E. connecting to your machine."),
            align=Qt.AlignCenter))
        col.addSpacing(18)

        col.addWidget(self._text(
            tr("<b>Before you start</b><br>"
            "\u2022 The machine is on, with the WiFi Connect (V2) dongle plugged in<br>"
            "\u2022 The J.O.E. app on your phone is already connected to it<br>"
            "\u2022 This computer is on the same home network"), color=TEXT))
        col.addSpacing(16)

        # -- Step 1: record on the phone --
        link = self._link_button(tr("Open the PCAPdroid page"), PCAPDROID_URL)
        col.addWidget(self._step(1, tr("Record J.O.E. connecting (on your phone)"), [
            self._text(
                tr("Install <b>PCAPdroid</b> (free, no root needed) from Google Play or F-Droid. "
                "Open it and choose <b>J.O.E.</b> as the app to capture, then tap <b>Start</b>.<br>"
                "Now open J.O.E. and wait until it shows your machine. Go back to PCAPdroid, "
                "tap <b>Stop</b> and save the capture as a <b>.pcap</b> file.")),
            link,
            self._text(tr("Wireshark or tcpdump on your router work too \u2014 see the full guide."), dim=True),
        ]))
        col.addSpacing(10)

        # -- Step 2: bring the file over --
        col.addWidget(self._step(2, tr("Copy the recording to this computer"), [
            self._text(tr("Send it to yourself (email, a messaging app, cloud drive or a USB cable) "
                       "and save it here, for example in your Downloads folder.")),
        ]))
        col.addSpacing(10)

        # -- Step 3: read the key --
        py = os.path.join(APP_DIR, ".venv", "bin", "python3")
        own_env = os.path.exists(py)
        py = py if own_env else "python3"
        tool = os.path.join(APP_DIR, "tools", "extract_hash.py")
        # Debian, Ubuntu and Mint refuse pip on the system Python
        self._cmd_install = (
            "sudo apt install --no-install-recommends python3-scapy"
            if not own_env and shutil.which("apt") else f'"{py}" -m pip install scapy')
        self._cmd_extract = f'"{py}" "{tool}" ~/Downloads/capture.pcap'
        col.addWidget(self._step(3, tr("Read the key from the recording"), [
            self._text(tr("In a terminal, run these two commands (the first one only once), "
                       "using the name of your file:")),
            self._command_box(self._cmd_install),
            self._command_box(self._cmd_extract),
            self._text(tr("It prints a 64-character <b>Auth hash</b>. Copy it."), dim=True),
        ]))
        col.addSpacing(10)

        # -- Step 4: paste --
        self._hash_input = QLineEdit()
        self._hash_input.setPlaceholderText(tr("Paste the 64-character key here (e.g. 0123456789AB...)"))
        self._hash_input.setFixedHeight(44)
        self._hash_input.setFont(make_font(11))
        self._hash_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {BG_ELEVATED};
                color: {GOLD_LIGHT};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 10px;
                padding: 0 14px;
                font-family: monospace;
            }}
            QLineEdit:focus {{ border-color: {GOLD}; }}
        """)
        self._hash_input.returnPressed.connect(self._on_submit)
        save_btn = QPushButton(tr("SAVE && CONNECT"))   # && = literal ampersand (a single & is a mnemonic marker)
        save_btn.setFixedHeight(50)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setFont(make_font(12, QFont.Bold, spacing=2))
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {GOLD};
                color: {TEXT_DARK};
                border: none;
                border-radius: 12px;
            }}
            QPushButton:hover {{ background-color: {GOLD_LIGHT}; }}
        """)
        save_btn.clicked.connect(self._on_submit)
        self._error_label = QLabel("")
        self._error_label.setFont(make_font(11))
        self._error_label.setStyleSheet(f"color: {RED}; border: none;")
        self._error_label.setWordWrap(True)
        self._error_label.hide()
        col.addWidget(self._step(4, tr("Paste the key and connect"), [
            self._hash_input, save_btn, self._error_label,
        ]))
        col.addSpacing(14)

        col.addWidget(self._link_button(tr("Open the full step-by-step guide"), GUIDE_URL), alignment=Qt.AlignCenter)
        col.addSpacing(6)
        col.addWidget(self._text(
            tr("The key is stored only on this computer, in your settings folder, readable by you alone."),
            dim=True, align=Qt.AlignCenter))
        # only offered when there is a key to go back to
        self.cancel_btn = self._link_button(tr("Cancel, keep the current key"), "")
        self.cancel_btn.clicked.disconnect()
        self.cancel_btn.hide()
        col.addSpacing(12)
        col.addWidget(self.cancel_btn, alignment=Qt.AlignCenter)
        col.addStretch(1)

    # -- building blocks --

    @staticmethod
    def _text(html, color=None, dim=False, align=None):
        lbl = QLabel(html)
        lbl.setTextFormat(Qt.RichText)
        lbl.setWordWrap(True)
        lbl.setFont(make_font(11))
        c = color or (TEXT_DIM if dim else TEXT_MID)
        lbl.setStyleSheet(f"color: {c}; background: transparent; border: none;")
        if align is not None:
            lbl.setAlignment(align)
        return lbl

    @staticmethod
    def _link_button(text, url):
        btn = QPushButton(text)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(36)
        btn.setFont(make_font(10, QFont.DemiBold))
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent; color: {GOLD};
                border: 1px solid {GOLD_DIMMED}; border-radius: 9px; padding: 0 16px;
            }}
            QPushButton:hover {{ border-color: {GOLD}; color: {GOLD_LIGHT}; }}
        """)
        btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(url)))
        return btn

    @staticmethod
    def _command_box(command):
        box = QFrame()
        box.setStyleSheet(f"background-color: {BG}; border: 1px solid {BORDER}; border-radius: 8px;")
        lay = QHBoxLayout(box)
        lay.setContentsMargins(12, 8, 8, 8)
        lbl = QLabel(command)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lbl.setStyleSheet(f"color: {GOLD_LIGHT}; font-family: monospace; font-size: 12px; border: none;")
        lay.addWidget(lbl, stretch=1)
        copy = QPushButton(tr("Copy"))
        copy.setCursor(Qt.PointingHandCursor)
        copy.setFixedSize(60, 30)
        copy.setStyleSheet(f"""
            QPushButton {{ background-color: transparent; color: {TEXT_MID};
                border: 1px solid {GOLD_DIMMED}; border-radius: 7px; font-size: 12px; }}
            QPushButton:hover {{ color: {GOLD_LIGHT}; border-color: {GOLD}; }}
        """)

        def do_copy():
            QApplication.clipboard().setText(command)
            copy.setText(tr("Copied"))
            QTimer.singleShot(1500, lambda: copy.setText(tr("Copy")))
        copy.clicked.connect(do_copy)
        lay.addWidget(copy, alignment=Qt.AlignTop)
        return box

    @staticmethod
    def _step(number, heading, widgets):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame#stepcard {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 14px; }}
        """)
        card.setObjectName("stepcard")
        lay = QHBoxLayout(card)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)
        badge = QLabel(str(number))
        badge.setFixedSize(32, 32)
        badge.setAlignment(Qt.AlignCenter)
        badge.setFont(make_font(12, QFont.Bold))
        badge.setStyleSheet(f"background-color: {GOLD}; color: {TEXT_DARK}; border: none; border-radius: 16px;")
        lay.addWidget(badge, alignment=Qt.AlignTop)
        body = QVBoxLayout()
        body.setSpacing(8)
        h = QLabel(heading)
        h.setFont(make_font(12, QFont.DemiBold))
        h.setStyleSheet(f"color: {TEXT}; background: transparent; border: none;")
        h.setWordWrap(True)
        body.addWidget(h)
        for w in widgets:
            body.addWidget(w)
        lay.addLayout(body, stretch=1)
        return card

    def _on_submit(self):
        raw = self._hash_input.text().strip()
        # Accept with or without spaces/colons
        cleaned = raw.replace(" ", "").replace(":", "").replace("-", "")
        if len(cleaned) != 64:
            self._error_label.setText(
                tr("The key must be exactly 64 hex characters (got {}).").format(len(cleaned))
            )
            self._error_label.show()
            return
        try:
            bytes.fromhex(cleaned)
        except ValueError:
            self._error_label.setText(tr("The key contains characters that are not hexadecimal (0-9, A-F)."))
            self._error_label.show()
            return
        self._error_label.setText("")
        self._error_label.hide()
        self.hash_submitted.emit(cleaned.upper())


# ---------------------------------------------------------------------------
# Connection Screen
# ---------------------------------------------------------------------------

class ConnectionScreen(QWidget):
    """Minimal connection splash — auto-connects on show, manual IP fallback."""
    manual_connect = pyqtSignal(str, int)   # (ip, port)
    retry_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        info_row = QHBoxLayout()
        info_row.setContentsMargins(32, 18, 32, 0)
        self.clock_label = clock_widget(Qt.AlignLeft)
        self.weather_btn = weather_widget(Qt.AlignRight)
        info_row.addWidget(self.clock_label)
        info_row.addStretch()
        info_row.addWidget(self.weather_btn)
        outer.addLayout(info_row)
        outer.addStretch(2)

        center = QVBoxLayout()
        center.setSpacing(0)
        center.setAlignment(Qt.AlignHCenter)

        # Logo
        brand = QLabel("JURA")
        brand.setFont(make_font(36, QFont.Light, spacing=14))
        brand.setStyleSheet(f"color: {GOLD}; border: none;")
        brand.setAlignment(Qt.AlignCenter)
        center.addWidget(brand)
        center.addSpacing(6)

        sub = QLabel(tr("DESKTOP CONTROL"))
        sub.setFont(make_font(11, QFont.Normal, spacing=4))
        sub.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        sub.setAlignment(Qt.AlignCenter)
        center.addWidget(sub)
        center.addSpacing(8)

        line = QFrame()
        line.setFixedSize(60, 2)
        line.setStyleSheet(f"background-color: {GOLD_DIMMED};")
        center.addWidget(line, alignment=Qt.AlignCenter)
        center.addSpacing(26)

        # Status message (shown during auto-connect)
        self._status = QLabel("")
        self._status.setFont(make_font(12))
        self._status.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        self._status.setAlignment(Qt.AlignCenter)
        self._status.setWordWrap(True)
        self._status.setFixedWidth(500)
        self._status.setMinimumHeight(80)
        center.addWidget(self._status, alignment=Qt.AlignCenter)
        center.addSpacing(20)

        # Fallback UI — individual widgets (no container to avoid Fusion phantom borders)
        ip_row = QHBoxLayout()
        ip_row.setContentsMargins(0, 0, 0, 0)
        ip_row.setSpacing(8)
        ip_row.setAlignment(Qt.AlignCenter)

        self._ip_input = QLineEdit()
        self._ip_input.setPlaceholderText(tr("Dongle IP  (e.g. {})").format("192.168.1.50"))
        self._ip_input.setFixedSize(230, 42)
        self._ip_input.setFont(make_font(12))
        self._ip_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {BG_ELEVATED};
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 10px;
                padding: 0 14px;
            }}
            QLineEdit:focus {{ border-color: {GOLD_DIMMED}; }}
        """)
        ip_row.addWidget(self._ip_input)

        self._connect_btn = QPushButton(tr("CONNECT"))
        self._connect_btn.setFixedSize(140, 42)
        self._connect_btn.setCursor(Qt.PointingHandCursor)
        self._connect_btn.setFont(make_font(11, QFont.Bold, spacing=1))
        self._connect_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {GOLD};
                color: {TEXT_DARK};
                border: none;
                border-radius: 10px;
            }}
            QPushButton:hover {{ background-color: {GOLD_LIGHT}; }}
        """)
        self._connect_btn.clicked.connect(self._on_manual_connect)
        ip_row.addWidget(self._connect_btn)

        center.addLayout(ip_row)
        center.addSpacing(12)

        self._retry_btn = QPushButton(tr("RETRY DISCOVERY"))
        self._retry_btn.setFixedSize(200, 38)
        self._retry_btn.setCursor(Qt.PointingHandCursor)
        self._retry_btn.setFont(make_font(10, QFont.DemiBold, spacing=1))
        self._retry_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {TEXT_MID};
                border: 1px solid {BORDER};
                border-radius: 10px;
            }}
            QPushButton:hover {{
                border-color: {GOLD_DIMMED};
                color: {GOLD_LIGHT};
            }}
        """)
        self._retry_btn.clicked.connect(self.retry_requested.emit)
        center.addWidget(self._retry_btn, alignment=Qt.AlignCenter)
        center.addSpacing(12)

        # Optional SwitchBot: power button (only once a Bot is configured)
        self.power_btn = QPushButton(tr("TURN ON VIA SWITCHBOT"))
        self.power_btn.setFixedSize(300, 42)
        self.power_btn.setCursor(Qt.PointingHandCursor)
        self.power_btn.setFont(make_font(11, QFont.Bold, spacing=1))
        self.power_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {GOLD};
                color: {TEXT_DARK};
                border: none;
                border-radius: 10px;
            }}
            QPushButton:hover {{ background-color: {GOLD_LIGHT}; }}
            QPushButton:disabled {{ background-color: {GOLD_DIMMED}; }}
        """)
        self.power_btn.hide()
        center.addWidget(self.power_btn, alignment=Qt.AlignCenter)
        center.addSpacing(10)

        self.morning_btn = QPushButton()
        self.morning_btn.setFixedSize(300, 38)
        self.morning_btn.setCursor(Qt.PointingHandCursor)
        self.morning_btn.setFont(make_font(10, QFont.DemiBold, spacing=1))
        self.morning_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {GOLD}; border: 1px solid {GOLD_DIMMED};"
            f" border-radius: 10px; }} QPushButton:hover {{ border-color: {GOLD}; }}")
        self.morning_btn.hide()
        center.addWidget(self.morning_btn, alignment=Qt.AlignCenter)
        center.addSpacing(18)

        self.bot_setup_btn = QPushButton(tr("SwitchBot setup (optional)"))
        self.bot_setup_btn.setCursor(Qt.PointingHandCursor)
        self.bot_setup_btn.setFont(make_font(10))
        self.bot_setup_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {TEXT_DIM}; }}"
            f"QPushButton:hover {{ color: {GOLD_LIGHT}; }}")
        links = QHBoxLayout()
        links.setSpacing(22)
        links.setAlignment(Qt.AlignCenter)
        links.addWidget(self.bot_setup_btn)

        self.change_key_btn = QPushButton(tr("Change pairing key"))
        self.change_key_btn.setCursor(Qt.PointingHandCursor)
        self.change_key_btn.setFont(make_font(10))
        self.change_key_btn.setStyleSheet(self.bot_setup_btn.styleSheet())
        links.addWidget(self.change_key_btn)

        self.language_btn = QPushButton("English / Română")
        self.language_btn.setCursor(Qt.PointingHandCursor)
        self.language_btn.setFont(make_font(10))
        self.language_btn.setStyleSheet(self.bot_setup_btn.styleSheet())
        links.addWidget(self.language_btn)
        center.addLayout(links)

        # Initially hidden
        self._fallback_widgets = [self._ip_input, self._connect_btn, self._retry_btn,
                                  self.bot_setup_btn, self.change_key_btn,
                                  self.language_btn]
        for w in self._fallback_widgets:
            w.hide()

        outer.addLayout(center)
        outer.addStretch(3)

        # Animated dots timer
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._animate_dots)
        self._dots = 0
        self._anim_base_text = ""

    def show_status(self, msg, color=TEXT_DIM):
        """Show status text (e.g. 'Discovering machine...'), hide fallback."""
        self._status.setText(msg)
        self._status.setMinimumHeight(80)
        self._status.setStyleSheet(f"color: {color}; border: none;")
        for w in self._fallback_widgets:
            w.hide()

    def start_animation(self, base_text=tr("Connecting")):
        self._anim_base_text = base_text
        self._dots = 0
        self._status.setText(base_text)
        self._status.setStyleSheet(f"color: {GOLD}; border: none;")
        for w in self._fallback_widgets:
            w.hide()
        self._anim_timer.start(400)

    def stop_animation(self):
        self._anim_timer.stop()

    def _animate_dots(self):
        self._dots = (self._dots + 1) % 4
        self._status.setText(self._anim_base_text + "." * self._dots)

    def show_fallback(self, error_msg, default_ip=""):
        """Show error and manual connection controls."""
        self.stop_animation()
        self._status.setText(error_msg)
        self._status.setStyleSheet(f"color: {AMBER}; border: none;")
        self._ip_input.setText(default_ip)
        self._status.setMinimumHeight(max(80, self._status.heightForWidth(500)))
        for w in self._fallback_widgets:
            w.show()

    def _on_manual_connect(self):
        ip = self._ip_input.text().strip()
        if not ip:
            self._status.setText(tr("Enter the dongle's IP address"))
            self._status.setStyleSheet(f"color: {RED}; border: none;")
            return
        self.start_animation(tr("Connecting"))
        self.manual_connect.emit(ip, DONGLE_PORT)


# ---------------------------------------------------------------------------
# Statistics & Maintenance Screen
# ---------------------------------------------------------------------------

class StatCounterCard(QFrame):
    """Product counter card for the statistics screen."""

    def __init__(self, product_name, icon_style="coffee", parent=None):
        super().__init__(parent)
        self._count = 0
        self.setFixedSize(200, 180)
        self.setStyleSheet(f"""
            StatCounterCard {{
                background-color: {BG_CARD};
                border: 1px solid {BORDER};
                border-radius: 16px;
            }}
        """)
        self.setGraphicsEffect(card_shadow())

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 16)
        lay.setSpacing(0)

        icon = CoffeeCupIcon(icon_style, size=52)
        lay.addWidget(icon, alignment=Qt.AlignCenter)
        lay.addSpacing(12)

        self._num = QLabel("\u2014")
        self._num.setFont(make_font(28, QFont.DemiBold))
        self._num.setStyleSheet(f"color: {GOLD}; background: transparent; border: none;")
        self._num.setAlignment(Qt.AlignCenter)
        lay.addWidget(self._num)
        lay.addSpacing(4)

        name = QLabel(tr(product_name).upper())
        name.setFont(make_font(9, QFont.DemiBold, spacing=2))
        name.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
        name.setAlignment(Qt.AlignCenter)
        lay.addWidget(name)

    def set_count(self, count):
        self._count = count
        self._num.setText(f"{count:,}")


class MaintenanceBar(QWidget):
    """Progress bar for maintenance status (cleaning, descaling, filter)."""

    def __init__(self, label, parent=None):
        super().__init__(parent)
        self._pct = -1
        self._count = 0
        self.setFixedHeight(56)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        # Top row: label + percentage + count
        top = QHBoxLayout()
        top.setSpacing(0)
        lbl = QLabel(tr(label))
        lbl.setFont(make_font(11, QFont.DemiBold))
        lbl.setStyleSheet(f"color: {TEXT}; border: none;")
        top.addWidget(lbl)
        top.addStretch()
        self._pct_label = QLabel("\u2014")
        self._pct_label.setFont(make_font(11, QFont.DemiBold))
        self._pct_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        top.addWidget(self._pct_label)
        top.addSpacing(16)
        self._count_label = QLabel("")
        self._count_label.setFont(make_font(10))
        self._count_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        self._count_label.setFixedWidth(80)
        self._count_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(self._count_label)
        lay.addLayout(top)

        # Bar
        self._bar = QWidget()
        self._bar.setFixedHeight(10)
        lay.addWidget(self._bar)

    def set_data(self, pct, count):
        self._pct = pct
        self._count = count
        if pct < 0:
            self._pct_label.setText(tr("N/A"))
            self._pct_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
            self._count_label.setText("")
            self._bar.setStyleSheet(f"""
                background-color: {BORDER};
                border-radius: 5px;
            """)
        else:
            # The machine reports WEAR toward the next service, not what is
            # left: 0% = just cleaned/descaled, 100% = service due (the
            # "Cleaning alert" status bit is raised at 100%). Verified against
            # the log: clean=100% with the alert active on 2026-08-31, and
            # clean=0%/descale=0% with no alert the day after a full service.
            due = pct >= 100
            color = RED if due else (AMBER if pct >= 75 else GREEN)
            self._pct_label.setText(tr("{}% — due").format(pct) if due else f"{pct}%")
            self._pct_label.setStyleSheet(f"color: {color}; border: none;")
            self._count_label.setText(tr("1 cycle") if count == 1 else tr("{} cycles").format(count))
            # Gradient stops must be non-decreasing: at low pct the old
            # `max(pct/100, 0.01)` fill stop landed AFTER the `pct/100 + 0.005`
            # border stop, which Qt renders as a smeared, nearly full bar.
            fill = min(max(pct / 100, 0.02), 1.0)
            if fill >= 0.999:
                # Full bar: duplicate stops at 1.0 collapse in Qt and fade the
                # fill toward the track colour, so use a solid colour instead.
                self._bar.setStyleSheet(f"""
                    background-color: {color};
                    border-radius: 5px;
                """)
            else:
                self._bar.setStyleSheet(f"""
                    background: qlineargradient(
                        x1:0, y1:0, x2:1, y2:0,
                        stop:0 {color}, stop:{fill:.3f} {color},
                        stop:{fill + 0.001:.3f} {BORDER}, stop:1 {BORDER}
                    );
                    border-radius: 5px;
                """)

    def paintEvent(self, event):
        super().paintEvent(event)


class HistoryChart(QWidget):
    """Drinks per day for the last two weeks."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._days = []
        self.setFixedSize(520, 130)

    def set_days(self, days):
        self._days = days
        self.update()

    def paintEvent(self, _):
        if not self._days:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(make_font(8))
        top = max(1, max(c or 0 for _, c in self._days))
        slot = self.width() / len(self._days)
        base = self.height() - 22
        for i, (date, cups) in enumerate(self._days):
            if cups is None:        # not read that day: no bar, not a zero
                p.setPen(QColor(TEXT_MID))
                p.drawText(QRectF(i * slot, base - 16, slot, 14), Qt.AlignCenter, "\u00b7")
                p.drawText(QRectF(i * slot, base + 4, slot, 16), Qt.AlignCenter, str(date.day))
                continue
            height = (base - 18) * cups / top
            x = i * slot + slot * 0.2
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(GOLD if cups else BORDER))
            p.drawRoundedRect(QRectF(x, base - max(height, 2), slot * 0.6, max(height, 2)), 3, 3)
            p.setPen(QColor(TEXT_MID))
            if cups:
                p.drawText(QRectF(i * slot, base - height - 16, slot, 14), Qt.AlignCenter, str(cups))
            p.drawText(QRectF(i * slot, base + 4, slot, 16), Qt.AlignCenter, str(date.day))
        p.end()


class StatisticsScreen(QWidget):
    """Full-screen statistics and maintenance view."""
    back_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stats = None

        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        # Header
        header = QFrame()
        header.setFixedHeight(72)
        header.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_ELEVATED};
                border-bottom: 1px solid {BORDER};
            }}
        """)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(24, 0, 32, 0)

        back_btn = QPushButton("\u2190")
        back_btn.setFixedSize(46, 40)
        back_btn.setCursor(Qt.PointingHandCursor)
        back_btn.setFont(make_font(18))
        back_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {GOLD};
                border: 1px solid {BORDER};
                border-radius: 8px;
            }}
            QPushButton:hover {{
                border-color: {GOLD};
                background-color: {BG_CARD};
            }}
        """)
        back_btn.clicked.connect(self.back_requested.emit)
        h_lay.addWidget(back_btn)
        h_lay.addSpacing(16)

        brand = QLabel("JURA")
        brand.setFont(make_font(20, QFont.Light, spacing=8))
        brand.setStyleSheet(f"color: {GOLD}; background: transparent; border: none;")
        h_lay.addWidget(brand)
        h_lay.addSpacing(12)

        title = QLabel(tr("STATISTICS & MAINTENANCE"))
        title.setFont(make_font(11, QFont.Normal, spacing=3))
        title.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
        h_lay.addWidget(title)
        h_lay.addStretch()

        self._refresh_btn = QPushButton(tr("REFRESH"))
        self._refresh_btn.setFixedHeight(40)
        self._refresh_btn.setCursor(Qt.PointingHandCursor)
        self._refresh_btn.setFont(make_font(11, QFont.DemiBold, spacing=1))
        self._refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {GOLD};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 10px;
                padding: 0 20px;
            }}
            QPushButton:hover {{
                border-color: {GOLD};
                color: {GOLD};
            }}
        """)
        h_lay.addWidget(self._refresh_btn)

        main.addWidget(header)

        # Scrollable content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        content = QWidget()
        content.setStyleSheet("border: none;")
        c_lay = QVBoxLayout(content)
        c_lay.setContentsMargins(48, 36, 48, 40)
        c_lay.setSpacing(0)

        # -- Beverages section --
        bev_label = QLabel(tr("B E V E R A G E S"))
        bev_label.setFont(make_font(10, QFont.DemiBold, spacing=4))
        bev_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        bev_label.setAlignment(Qt.AlignCenter)
        c_lay.addWidget(bev_label)
        c_lay.addSpacing(24)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(24)
        cards_row.setAlignment(Qt.AlignCenter)

        self._espresso_card = StatCounterCard("Espresso", "espresso")
        self._coffee_card = StatCounterCard("Coffee", "coffee")
        self._hotwater_card = StatCounterCard("Hot Water", "coffee")
        cards_row.addWidget(self._espresso_card)
        cards_row.addWidget(self._coffee_card)
        cards_row.addWidget(self._hotwater_card)
        c_lay.addLayout(cards_row)
        c_lay.addSpacing(16)

        self._total_label = QLabel("")
        self._total_label.setFont(make_font(12))
        self._total_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        self._total_label.setAlignment(Qt.AlignCenter)
        c_lay.addWidget(self._total_label)
        c_lay.addSpacing(36)

        # Divider
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background-color: {BORDER};")
        c_lay.addWidget(divider)
        c_lay.addSpacing(36)

        # -- Maintenance section --
        maint_label = QLabel(tr("M A I N T E N A N C E"))
        maint_label.setFont(make_font(10, QFont.DemiBold, spacing=4))
        maint_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        maint_label.setAlignment(Qt.AlignCenter)
        c_lay.addWidget(maint_label)
        c_lay.addSpacing(28)

        bars_container = QWidget()
        bars_container.setFixedWidth(520)
        bars_lay = QVBoxLayout(bars_container)
        bars_lay.setContentsMargins(0, 0, 0, 0)
        bars_lay.setSpacing(16)

        self._clean_bar = MaintenanceBar(tr("Cleaning"))
        self._descale_bar = MaintenanceBar(tr("Descaling"))
        self._filter_bar = MaintenanceBar(tr("Filter"))
        bars_lay.addWidget(self._clean_bar)
        bars_lay.addWidget(self._descale_bar)
        bars_lay.addWidget(self._filter_bar)

        c_lay.addWidget(bars_container, alignment=Qt.AlignCenter)
        c_lay.addSpacing(36)

        # -- History section --
        history_label = QLabel(tr("H I S T O R Y"))
        history_label.setFont(make_font(11, QFont.DemiBold, spacing=2))
        history_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        history_label.setAlignment(Qt.AlignCenter)
        c_lay.addSpacing(24)
        c_lay.addWidget(history_label)
        c_lay.addSpacing(14)
        self._chart = HistoryChart()
        c_lay.addWidget(self._chart, alignment=Qt.AlignCenter)
        c_lay.addSpacing(12)
        self._history_label = QLabel("")
        self._history_label.setFont(make_font(11))
        self._history_label.setStyleSheet(f"color: {TEXT_MID}; border: none;")
        self._history_label.setAlignment(Qt.AlignCenter)
        c_lay.addWidget(self._history_label)
        c_lay.addSpacing(10)
        self._machine_label = QLabel("")
        self._machine_label.setFont(make_font(11))
        self._machine_label.setStyleSheet(f"color: {TEXT_MID}; border: none;")
        self._machine_label.setAlignment(Qt.AlignCenter)
        c_lay.addWidget(self._machine_label)
        c_lay.addSpacing(14)

        # Status line
        self._status_label = QLabel("")
        self._status_label.setFont(make_font(10))
        self._status_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")
        self._status_label.setAlignment(Qt.AlignCenter)
        c_lay.addWidget(self._status_label)

        c_lay.addStretch()

        scroll.setWidget(content)
        main.addWidget(scroll, stretch=1)

        # Loading animation
        self._load_timer = QTimer(self)
        self._load_timer.timeout.connect(self._animate_loading)
        self._load_dots = 0

    def set_refresh_handler(self, handler):
        self._refresh_btn.clicked.connect(handler)

    def show_loading(self):
        self._status_label.setText(tr("Loading statistics"))
        self._status_label.setStyleSheet(f"color: {GOLD}; border: none;")
        self._refresh_btn.setEnabled(False)
        self._load_dots = 0
        self._load_timer.start(400)

    def show_message(self, text, color=None):
        """Replace the loading spinner with a plain message (e.g. why a
        refresh could not run) and re-enable Refresh."""
        self._load_timer.stop()
        self._refresh_btn.setEnabled(True)
        self._status_label.setText(text)
        self._status_label.setStyleSheet(f"color: {color or AMBER}; border: none;")

    def _animate_loading(self):
        self._load_dots = (self._load_dots + 1) % 4
        self._status_label.setText(tr("Loading statistics") + "." * self._load_dots)

    def show_history(self):
        data = jura_history.load()
        days = jura_history.cups_per_day(data)
        self._chart.set_days(days)
        lines = [tr("Today: {}   ·   last 7 days: {}").format(
            tr("no data") if days[-1][1] is None else days[-1][1],
            sum(c or 0 for _, c in days[-7:]))]
        gap = jura_history.cups_without_day(data)
        if gap:
            lines.append(tr("Not shown by day: {} (made while the app was not reading)").format(gap))
        for key, name in (("descaling", tr("Descaling")), ("cleaning", tr("Cleaning"))):
            left = jura_history.cups_until_service(data, key)
            lines.append(tr("{}: in about {} drinks").format(name, left) if left is not None
                         else tr("{}: not enough history yet").format(name))
        self._history_label.setText("\n".join(lines))

    def update_statistics(self, stats: MachineStatistics):
        if stats.total_products == 0:     # counters not read: never show them as 0
            self.show_message(tr("Could not read the statistics. Try Refresh."))
            return
        self._stats = stats
        self._load_timer.stop()
        said = []
        if stats.auto_off_min:
            said.append(tr("Switches off after {} min").format(stats.auto_off_min))
        if stats.hardness_dh:
            said.append(tr("Water hardness set to {} °dH").format(stats.hardness_dh))
        self._machine_label.setText("   ·   ".join(said))
        self._refresh_btn.setEnabled(True)

        # Product counters
        self._espresso_card.set_count(stats.espresso_count)
        self._coffee_card.set_count(stats.coffee_count)
        self._hotwater_card.set_count(stats.hotwater_count)
        self._total_label.setText(
            tr("Total: {} beverages").format(f"{stats.total_products:,}")
            if stats.total_products > 0
            else tr("Total: \u2014")
        )

        # Maintenance bars
        self._clean_bar.set_data(stats.cleaning_pct, stats.cleaning_count)
        self._descale_bar.set_data(stats.descaling_pct, stats.descaling_count)
        self._filter_bar.set_data(stats.filter_pct, stats.filter_count)

        import datetime
        now = datetime.datetime.now().strftime("%H:%M")
        self._status_label.setText(tr("Last refreshed at {}").format(now))
        self._status_label.setStyleSheet(f"color: {TEXT_DIM}; border: none;")


# ---------------------------------------------------------------------------
# Dashboard Screen
# ---------------------------------------------------------------------------

class DashboardScreen(QWidget):
    brew_requested = pyqtSignal(int, int, int, int, int)
    stats_requested = pyqtSignal()

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._cards = []
        self._alert_pills = []
        self._brewing_card_idx = None  # index of the card currently brewing
        self._pending_brew_code = None  # product the user confirmed, awaiting the machine's ack

        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        # Header
        header = QFrame()
        header.setFixedHeight(72)
        header.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_ELEVATED};
                border-bottom: 1px solid {BORDER};
            }}
        """)
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(32, 0, 32, 0)

        brand = QLabel("JURA")
        brand.setFont(make_font(20, QFont.Light, spacing=8))
        brand.setStyleSheet(f"color: {GOLD}; background: transparent; border: none;")
        h_lay.addWidget(brand)
        h_lay.addSpacing(12)

        self._machine_label = QLabel("E4")
        self._machine_label.setFont(make_font(13, QFont.Normal, spacing=1))
        self._machine_label.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
        h_lay.addWidget(self._machine_label)
        h_lay.addStretch()

        self._led = StatusLED()
        h_lay.addWidget(self._led)
        h_lay.addSpacing(8)
        self._conn_label = QLabel(tr("Connected"))
        self._conn_label.setFont(make_font(11))
        self._conn_label.setStyleSheet(f"color: {GREEN}; background: transparent; border: none;")
        h_lay.addWidget(self._conn_label)
        h_lay.addSpacing(12)

        stats_btn = QPushButton(tr("Statistics"))
        stats_btn.setFixedHeight(40)
        stats_btn.setCursor(Qt.PointingHandCursor)
        stats_btn.setFont(make_font(11, QFont.DemiBold))
        stats_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {GOLD};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 10px;
                padding: 0 20px;
            }}
            QPushButton:hover {{
                border-color: {GOLD};
                background-color: {BG_CARD};
                color: {GOLD_LIGHT};
            }}
        """)
        stats_btn.clicked.connect(self.stats_requested.emit)
        h_lay.addWidget(stats_btn)
        h_lay.addSpacing(8)

        self.power_btn = QPushButton(tr("Turn off"))
        self.power_btn.setFixedHeight(40)
        self.power_btn.setCursor(Qt.PointingHandCursor)
        self.power_btn.setFont(make_font(11, QFont.DemiBold))
        self.power_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {GOLD};
                border: 1px solid {GOLD_DIMMED};
                border-radius: 10px;
                padding: 0 20px;
            }}
            QPushButton:hover {{ border-color: {GOLD}; color: {GOLD_LIGHT}; }}
            QPushButton:disabled {{ color: {TEXT_DIM}; border-color: {BORDER}; }}
        """)
        self.power_btn.hide()
        h_lay.addWidget(self.power_btn)
        h_lay.addSpacing(8)

        disc_btn = QPushButton(tr("Disconnect"))
        disc_btn.setFixedHeight(40)
        disc_btn.setCursor(Qt.PointingHandCursor)
        disc_btn.setFont(make_font(11, QFont.DemiBold))
        disc_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {TEXT_MID};
                border: 1px solid {TEXT_DIM};
                border-radius: 10px;
                padding: 0 20px;
            }}
            QPushButton:hover {{
                border-color: {RED};
                color: {RED};
            }}
        """)
        disc_btn.setObjectName("disconnectBtn")
        h_lay.addWidget(disc_btn)
        self._disconnect_btn = disc_btn

        main.addWidget(header)

        # Product cards area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent; border: none;")
        scroll_lay = QVBoxLayout(scroll_content)
        scroll_lay.setContentsMargins(0, 12, 0, 6)

        # one click: power on, wait until ready, ask for the cup
        self.morning_btn = QPushButton()
        self.morning_btn.setFixedHeight(38)
        self.morning_btn.setCursor(Qt.PointingHandCursor)
        self.morning_btn.setFont(make_font(11, QFont.DemiBold, spacing=1))
        self.morning_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {GOLD}; border: 1px solid {GOLD_DIMMED};
                           border-radius: 10px; padding: 0 24px; }}
            QPushButton:hover {{ border-color: {GOLD}; color: {GOLD_LIGHT}; }}
        """)
        self.morning_btn.hide()
        info_row = QHBoxLayout()
        info_row.setContentsMargins(32, 0, 32, 0)
        self.clock_label = clock_widget(Qt.AlignLeft)
        self.weather_btn = weather_widget(Qt.AlignRight)
        info_row.addWidget(self.clock_label, stretch=1)
        info_row.addWidget(self.morning_btn)
        info_row.addWidget(self.weather_btn, stretch=1)
        scroll_lay.addStretch(1)        # same air above and below the coffee row
        scroll_lay.addLayout(info_row)
        scroll_lay.addSpacing(12)

        self._cards_layout = QHBoxLayout()
        self._cards_layout.setSpacing(28)
        self._cards_layout.setAlignment(Qt.AlignCenter)

        for product in E4_PRODUCTS:
            saved = settings.get_product(product.name) if settings else {}
            card = ProductCard(product, saved)
            card.brew_requested.connect(self._on_card_brew)
            card.brew_anim_finished.connect(self._on_brew_anim_finished)
            self._cards.append(card)
            self._cards_layout.addWidget(card)

        scroll_lay.addStretch(1)
        scroll_lay.addLayout(self._cards_layout)
        scroll_lay.addStretch(1)
        scroll.setWidget(scroll_content)
        main.addWidget(scroll, stretch=1)

        # Status / alert bar
        self._alert_bar = QFrame()
        self._alert_bar.setMinimumHeight(52)
        self._alert_bar.setStyleSheet(f"""
            QFrame {{
                background-color: {BG_ELEVATED};
                border-top: 1px solid {BORDER};
            }}
        """)
        self._alert_layout = QHBoxLayout(self._alert_bar)
        self._alert_layout.setContentsMargins(32, 8, 32, 8)
        self._alert_layout.setSpacing(8)

        status_icon = QLabel(tr("STATUS"))
        status_icon.setFont(make_font(9, QFont.DemiBold, spacing=2))
        status_icon.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")
        self._alert_layout.addWidget(status_icon)
        self._alert_layout.addSpacing(8)
        self._alert_layout.addStretch()

        # Live progress of what the machine is doing on its own (rinsing...)
        self._progress = QProgressBar(self)     # floats: nothing moves under it
        self._progress.setRange(0, 1000)
        self._progress.setFixedHeight(22)
        self._progress.setAlignment(Qt.AlignCenter)
        self._progress_what = ""
        self._progress_percent = 0
        self._progress_dots = 0
        self._dots_timer = QTimer(self)
        self._dots_timer.setInterval(450)
        self._dots_timer.timeout.connect(self._tick_progress)
        self._progress.hide()
        self._progress_anim = QPropertyAnimation(self._progress, b"value", self)
        self._progress_anim.setDuration(3500)       # about one status poll

        main.addWidget(self._alert_bar)

        # Toast area
        self._toast = QLabel("")
        self._toast.setFixedHeight(0)
        self._toast.setAlignment(Qt.AlignCenter)
        self._toast.setStyleSheet(f"""
            background-color: {GREEN};
            color: {TEXT_DARK};
            font-size: 12px;
            font-weight: 700;
            border: none;
        """)
        main.addWidget(self._toast)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._hide_toast)

    def _on_card_brew(self, code, strength, vol_ml, step, temp):
        product_name = next(
            (p.name for p in E4_PRODUCTS if p.code == code), tr("Coffee")
        )
        dlg = BrewConfirmDialog(product_name, strength, vol_ml, temp, self)
        dlg.move(
            self.mapToGlobal(self.rect().center()) - dlg.rect().center()
        )
        if dlg.exec_() == QDialog.Accepted:
            # Lock first, then emit: a rejection (cooldown, not connected,
            # alert pre-check) fires on_brew_error synchronously from inside
            # the emit and unlocks everything -- nothing left to undo after.
            # The animation itself starts in on_brew_started(), i.e. only once
            # the machine has actually acknowledged the brew.
            self.begin_brew_request(code)
            self.brew_requested.emit(code, strength, vol_ml, step, temp)

    def _place_progress(self):
        """Over the empty strip just above the status bar."""
        self._progress.setGeometry(0, self._alert_bar.y() - self._progress.height(),
                                   self.width(), self._progress.height())
        self._progress.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._place_progress)

    def set_machine_progress(self, what, percent):
        self._progress_anim.stop()
        if percent < 0:
            self._progress.hide()
            self._dots_timer.stop()
            return
        target = percent * 10
        start = self._progress.value() if not self._progress.isHidden() else target
        chunk = "#2f6f9f" if what == "Rinsing" else GOLD_DARK
        self._progress.setStyleSheet(f"""
            QProgressBar {{ background: {BG_ELEVATED}; border: none; color: {TEXT};
                            font-size: 12px; font-weight: 700; }}
            QProgressBar::chunk {{ background: {chunk}; }}
        """)
        self._progress_what, self._progress_percent = what, percent
        self._tick_progress()
        self._dots_timer.start()
        self._progress.setValue(max(0, min(start, target)))
        self._place_progress()
        self._progress.show()
        self._progress_anim.setStartValue(self._progress.value())
        self._progress_anim.setEndValue(target)
        self._progress_anim.start()

    def _tick_progress(self):
        self._progress_dots = self._progress_dots % 3 + 1
        dots = " ." * self._progress_dots + "  " * (3 - self._progress_dots)
        self._progress.setFormat(
            f"{tr(self._progress_what)}{dots}   {self._progress_percent}%")

    def show_waiting(self):
        self._show_toast(tr("Reconnecting \u2014 your drink starts in a moment\u2026"), AMBER)

    def begin_brew_request(self, code):
        """User confirmed a brew: lock every BREW button at once (no
        double-submit while waiting for the machine) and remember which card
        to animate when the machine accepts."""
        self._pending_brew_code = code
        self._brewing_card_idx = None
        for card in self._cards:
            card.set_brew_locked(True)
        self._show_toast(tr("Sending to machine\u2026"), AMBER)

    def show_error(self, msg):
        """Toast an error WITHOUT touching card state (use when a brew is
        legitimately still running, so its animation must not be reset)."""
        self._show_toast(tr_msg(msg), RED)

    def set_machine_info(self, info):
        # "JURA" is already next to it, and a long line gets cut off
        short = info.replace("JURA ", "", 1).replace(" — WiFi V2 (", " · ").rstrip(")")
        self._machine_label.setText(short[:40])
        self._machine_label.setToolTip(info)
        self._machine_label.setStyleSheet(
            f"QLabel {{ color: {TEXT_DIM}; background: transparent; border: none; }}"
            + tooltip_style())

    def set_connected(self):
        self._led.set_connected()
        self._conn_label.setText(tr("Connected"))
        self._conn_label.setStyleSheet(f"color: {GREEN}; background: transparent; border: none;")

    def set_disconnected(self):
        self._led.set_disconnected()
        self._conn_label.setText(tr("Disconnected"))
        self._conn_label.setStyleSheet(f"color: {TEXT_DIM}; background: transparent; border: none;")

    def set_standby(self, standby):
        if not standby:
            self.set_connected()
            return
        self._led.set_disconnected()
        self._conn_label.setText(tr("Machine off"))
        self._conn_label.setStyleSheet(f"color: {TEXT_MID}; background: transparent; border: none;")

    def set_reconnecting(self, attempt=0):
        self._led.set_warning()
        self._conn_label.setText(
            tr("Reconnecting...") if attempt < 3
            else tr("Unreachable (retry {})").format(attempt)
        )
        self._conn_label.setStyleSheet(f"color: {AMBER}; background: transparent; border: none;")

    def _shown_elsewhere(self, bit, name):
        """The status bar does not repeat what the screen already says."""
        if bit == -4:                       # a drink's stage: on its card
            return True
        if bit == -3:                       # on the BREW buttons
            return self._finishing
        if not self._progress.isHidden():   # in the progress bar
            return bit == -2 or name == self._progress_what
        return False

    def update_alerts(self, alerts):
        # A poll every ~4 s usually repeats the same alerts: skip the teardown/
        # rebuild of the pill widgets unless something actually changed.
        shown = [a for a in alerts if not self._shown_elsewhere(a[0], a[1])]
        key = (tuple(tuple(a) for a in alerts), tuple(tuple(a) for a in shown))
        if key == getattr(self, "_alerts_key", None):
            return
        self._alerts_key = key
        # what the screen says (here or elsewhere), next to what the machine sent
        logging.getLogger("jura_ui").info(
            "status bar: %s", ", ".join(name for _, name, _ in alerts) or "All clear")
        # Clear old pills (keep the STATUS label and spacer)
        while self._alert_layout.count() > 3:
            item = self._alert_layout.takeAt(2)
            if item.widget():
                item.widget().deleteLater()

        if not alerts:      # not when everything is merely shown elsewhere
            pill = AlertPill(tr("All clear"), "success")
            self._alert_layout.insertWidget(2, pill)
        else:
            for _, name, severity in shown:
                pill = AlertPill(name, severity)
                self._alert_layout.insertWidget(self._alert_layout.count() - 1, pill)

    def on_brew_started(self):
        """The machine acknowledged the brew: animate ONLY the requested card
        (the others stay locked)."""
        code, self._pending_brew_code = self._pending_brew_code, None
        self._brewing_card_idx = None
        for i, card in enumerate(self._cards):
            if code is not None and card._product.code == code:
                card.set_brewing(True)
                self._brewing_card_idx = i
        self._show_toast(tr("Brewing started!"), GREEN)

    def on_brew_progress(self, percent, temperature):
        """Forward live brew progress to the active card's animation only."""
        if self._brewing_card_idx is not None:
            card = self._cards[self._brewing_card_idx]
            card._brew_anim.set_live_progress(percent, temperature)

    def on_brew_volume(self, ml):
        if self._brewing_card_idx is not None:
            self._cards[self._brewing_card_idx]._brew_anim.set_poured(ml)

    def on_brew_step(self, text):
        if self._brewing_card_idx is not None:
            self._cards[self._brewing_card_idx]._brew_anim.set_instruction(text)

    def on_brew_error(self, msg):
        self._show_toast(tr("Brew failed: {}").format(tr_msg(msg)), RED)
        self._pending_brew_code = None
        self._brewing_card_idx = None
        for card in self._cards:
            card.set_brewing(False)
            card.set_brew_locked(self._finishing or self._unavailable)

    _finishing = False
    _unavailable = False    # off, or busy with its own program

    def set_unavailable(self, active):
        if active == self._unavailable:
            return
        self._unavailable = active
        if self._brewing_card_idx is None and self._pending_brew_code is None:
            for card in self._cards:
                card.set_brew_locked(active or self._finishing)

    def set_finishing(self, active, ms=0):
        self._finishing = active
        for card in self._cards:
            if active:
                card._brew_btn.start_fill(ms)
            else:
                card._brew_btn.stop_fill()
        if active:
            self.update_alerts([(-3, "Finishing", "info")])
        elif self._brewing_card_idx is None and self._pending_brew_code is None:
            for card in self._cards:
                card.set_brew_locked(self._unavailable)

    def on_brew_status_clear(self):
        """Safety clear — resets all cards (idempotent with _on_brew_anim_finished)."""
        self._pending_brew_code = None
        self._brewing_card_idx = None
        for card in self._cards:
            card.set_brewing(False)
            card.set_brew_locked(self._finishing or self._unavailable)

    def _on_brew_anim_finished(self):
        """Active card's animation completed — show enjoy toast, unlock other cards."""
        card = self._cards[self._brewing_card_idx] if self._brewing_card_idx is not None else None
        water = card is not None and card._product.code == 0x0D
        if water:       # "Enjoy your coffee!" is already on the card
            self._show_toast(tr("Close the tap"), GOLD)
        self._brewing_card_idx = None
        for card in self._cards:
            card.set_brew_locked(self._finishing or self._unavailable)

    def _show_toast(self, text, color):
        self._toast.setText(text)
        self._toast.setFixedHeight(36)
        self._toast.setStyleSheet(f"""
            background-color: {color};
            color: {TEXT_DARK};
            font-size: 12px;
            font-weight: 700;
            border: none;
        """)
        self._toast_timer.start(3000)

    def _hide_toast(self):
        self._toast.setFixedHeight(0)
        self._toast.setText("")


# ---------------------------------------------------------------------------
# Settings Persistence
# ---------------------------------------------------------------------------

SETTINGS_DIR = os.path.expanduser("~/.config/jura-desktop")
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")


class Settings:
    """Persists user preferences across sessions."""

    def __init__(self):
        self._data = {}
        self._load()

    def _load(self):
        try:
            with open(SETTINGS_FILE) as f:
                self._data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self._data = {}

    def save(self):
        # The file can hold the dongle auth hash (a durable pairing secret), so
        # it is created owner-only (0600) in an owner-only (0700) directory.
        os.makedirs(SETTINGS_DIR, mode=0o700, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(self._data, f, indent=2)
        os.replace(tmp, SETTINGS_FILE)
        os.chmod(SETTINGS_FILE, 0o600)   # also tightens a file written by an older version

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value

    def get_product(self, product_name):
        """Get saved preferences for a product (strength, volume, temperature)."""
        return self._data.get(f"product_{product_name.lower()}", {})

    def set_product(self, product_name, strength, volume, temperature):
        self._data[f"product_{product_name.lower()}"] = {
            "strength": strength,
            "volume": volume,
            "temperature": temperature,
        }


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Single instance + start at login
# ---------------------------------------------------------------------------

class SingleInstance:
    """Only one app may talk to the dongle (it serves ONE TCP connection), so a
    second launch must not start a second window that then fights the first for
    it. The first instance holds a QLockFile (stale locks left by a crashed
    process are detected by PID) and listens on a local socket; a later launch
    sends "show" over that socket -- raising the running window, even when it is
    hidden in the tray -- and exits."""

    def __init__(self, lock_path=None, name=None):
        # per user: the socket lives in the shared /tmp
        self._name = name or f"jura-desktop-single-instance-{os.getuid()}"
        self._lock_path = lock_path or os.path.join(SETTINGS_DIR, "app.lock")
        self._lock = QLockFile(self._lock_path)
        self._server = None
        self._on_show = None

    def acquire(self):
        """True if this process is now THE instance."""
        os.makedirs(os.path.dirname(self._lock_path), exist_ok=True)
        if not self._lock.tryLock(200):
            return False
        QLocalServer.removeServer(self._name)   # stale socket from a crash
        self._server = QLocalServer()
        self._server.newConnection.connect(self._on_connection)
        self._server.listen(self._name)
        return True

    def notify_running(self, timeout_ms=1500):
        """Ask the running instance to show its window. True if it answered."""
        sock = QLocalSocket()
        sock.connectToServer(self._name)
        if not sock.waitForConnected(timeout_ms):
            return False
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(timeout_ms)
        sock.disconnectFromServer()
        return True

    def on_show(self, callback):
        self._on_show = callback

    def _on_connection(self):
        conn = self._server.nextPendingConnection()
        if conn is None:
            return
        conn.waitForReadyRead(300)
        conn.readAll()
        conn.disconnectFromServer()
        if self._on_show:
            self._on_show()

    def release(self):
        if self._server:
            self._server.close()
        self._lock.unlock()


def autostart_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "autostart", "jura-desktop.desktop")


def autostart_enabled():
    return os.path.exists(autostart_path())


def set_autostart(on):
    """Create/remove the freedesktop autostart entry. Launches run.sh with
    --minimized so the app comes up in the tray without a window."""
    path = autostart_path()
    if not on:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # sys.executable + this file's own path works for every install method
    # (the venv install's run.sh, or a system Python with no venv at all for
    # a .deb/system install) -- unlike hard-coding run.sh, which a .deb
    # install does not have.
    exec_line = " ".join(f'"{p}"' for p in (sys.executable, os.path.abspath(__file__))) + " --minimized"
    with open(path, "w") as f:
        f.write(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=JURA Desktop Control\n"
            "Comment=Control the JURA E4 coffee machine\n"
            f"Exec={exec_line}\n"
            f"Icon={os.path.join(APP_DIR, 'icon_256.png')}\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )


# Alerts worth a desktop notification the moment they first appear, with the
# action the user has to take. (Informational ones -- "Coffee ready", "Energy
# save", "Keys locked" -- are deliberately absent.)
NOTIFY_ALERTS = {
    0: "Insert the drip tray",
    1: "Fill the water tank",
    2: "Empty the grounds container",
    3: "Empty the drip tray",
    4: "Insert the coffee bin",
    5: "Outlet missing",
    6: "Rear cover missing",
    8: "Fill the water system",
    10: "Refill the beans",
    30: "The machine reports an error",
    32: "Filter needs changing",
    33: "Descaling needed",
    34: "Cleaning needed",
}
NOTIFY_LOST_AFTER_MS = 15_000   # a drop must last this long before we announce it
ALERT_SETTLE_S = 20             # right after connecting the status can be partial
WEATHER_RETRY_MS = 60_000
WEATHER_STALE_S = 35 * 60       # refreshed every 30 min


def new_alert_notifications(alerts, already):
    """Messages for notable alerts that have JUST appeared, plus the set of
    notable bits active now. Pass the returned set back in as `already` next
    time: an alert is announced once when it appears, again only after it went
    away and came back (no repeat every 4 s poll)."""
    current = {bit for bit, _, _ in alerts if bit in NOTIFY_ALERTS}
    return [tr(NOTIFY_ALERTS[b]) for b in sorted(current - already)], current


# Auto-reconnect never gives up (the machine may simply be switched off or
# auto-off'd for hours; when it comes back the app should be live again with
# no click). Pauses grow, then repeat at the last value.
RECONNECT_DELAYS_MS = (2000, 5000, 10000, 20000, 30000)


class JuraApp(QMainWindow):
    _power = None            # optional SwitchBot controller
    _switched_off = False    # we turned it off: losing the link is expected
    _machine_on = None       # last ping of the dongle while not connected
    _told_background = False
    _status_on = None        # what the connected machine reports: on / standby
    _connected_at = float("-inf")
    _machine_busy = False    # running its own program (rinse...)
    _morning = False         # waiting for the machine to be ready for "morning coffee"
    _morning_blockers = None
    _morning_pressed = False  # the toggle is pressed at most once per morning coffee

    def __init__(self):
        super().__init__()
        self.setWindowTitle("JURA Desktop Control")
        self.setMinimumSize(900, 696)
        self.resize(1060, 740)
        self.setStyleSheet(STYLESHEET)

        self._settings = Settings()
        set_language(self._settings.get("language", "auto"))
        self._wifi = WiFiV2Manager()
        self._user_disconnect = False
        self._reconnecting = False
        self._reconnect_attempts = 0
        self._tried_scan = False
        self._last_alerts = None  # latest status poll; None until the first one
        self._last_connect_error = None  # why the last initial connect failed (shown if the scan finds nothing)
        self._offline_by_user = False  # user pressed Disconnect: no auto (re)connects
        self._notified_bits = set()    # notable alerts already announced (cleared when they go away)
        self._lost_notified = False    # "lost connection" was announced -> announce "back online"
        self._brew_notified = False
        self._brew_name = None

        # Apply saved auth hash (overrides the module default)
        saved_hash = self._settings.get("auth_hash")
        if saved_hash:
            self._wifi._auth_hash = saved_hash

        # Stacked views
        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)

        self._setup_screen = SetupScreen()
        self._conn_screen = ConnectionScreen()
        self._dashboard = DashboardScreen(self._settings)
        self._stats_screen = StatisticsScreen()
        self._stack.addWidget(self._setup_screen)   # index 0
        self._stack.addWidget(self._conn_screen)    # index 1
        self._stack.addWidget(self._dashboard)      # index 2
        self._stack.addWidget(self._stats_screen)   # index 3

        # Wire up setup screen
        self._setup_screen.hash_submitted.connect(self._on_hash_submitted)

        # Wire up connection screen
        self._conn_screen.manual_connect.connect(self._on_manual_connect)
        self._conn_screen.retry_requested.connect(self._on_retry)
        self._conn_screen.change_key_btn.clicked.connect(self._on_change_key)
        self._conn_screen.language_btn.clicked.connect(self._on_language_link)
        self._setup_screen.cancel_btn.clicked.connect(
            lambda: self._stack.setCurrentWidget(self._conn_screen))

        # Wire up dashboard
        self._dashboard._disconnect_btn.clicked.connect(self._on_disconnect)
        self._dashboard.brew_requested.connect(self._on_brew)
        self._dashboard.stats_requested.connect(self._on_show_stats)

        # Wire up statistics screen
        self._stats_screen.back_requested.connect(self._on_stats_back)
        self._stats_screen.set_refresh_handler(self._on_stats_refresh)

        # Wire up WiFi V2 signals
        self._wifi.scan_finished.connect(self._on_scan_finished)
        self._wifi.connect_ok.connect(self._on_connected)
        self._wifi.connect_fail.connect(self._on_connect_failed)
        self._wifi.disconnected.connect(self._on_disconnected)
        self._wifi.status_update.connect(self._on_status)
        self._wifi.machine_progress.connect(self._dashboard.set_machine_progress)
        self._wifi.brew_started.connect(self._on_brew_started)
        self._wifi.brew_progress.connect(self._on_brew_progress)
        self._wifi.brew_volume.connect(self._dashboard.on_brew_volume)
        self._wifi.brew_step.connect(self._on_brew_step)
        self._wifi.brew_error.connect(self._on_brew_error)
        self._wifi.error.connect(self._on_error)
        self._wifi.statistics_ready.connect(self._on_statistics_ready)

        # Brew completion timer
        self._brew_timer = QTimer(self)
        self._brew_timer.setSingleShot(True)
        self._brew_timer.timeout.connect(self._on_brew_stale_alert_timeout)

        # Brew safety timeout (120s max brew time)
        self._brew_safety_timer = QTimer(self)
        self._brew_safety_timer.setSingleShot(True)
        self._brew_safety_timer.timeout.connect(self._on_brew_timeout)

        # Reconnect timer
        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.timeout.connect(self._try_reconnect)

        # Announce a connection loss only if it lasts (a post-brew session
        # reset heals in ~2.5 s and must not spam)
        self._lost_timer = QTimer(self)
        self._lost_timer.setSingleShot(True)
        self._lost_timer.timeout.connect(self._on_lost_timeout)

        # Clock, time-of-day coffee name and (opt-in) weather
        self._net = jura_info.Net(self)
        self._weather = None                    # (temperature, code) once fetched
        self._weather_failed = False
        for screen in (self._conn_screen, self._dashboard):
            screen.weather_btn.clicked.connect(self._on_set_city)
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._tick_clock)
        self._clock_timer.start(5_000)
        self._weather_timer = QTimer(self)
        self._weather_timer.timeout.connect(self._fetch_weather)
        self._weather_timer.start(30 * 60_000)
        self._weather_retry = QTimer(self)
        self._weather_retry.setSingleShot(True)
        self._weather_retry.timeout.connect(self._fetch_weather)

        # Optional SwitchBot power control
        self._power = BotPower(
            lambda host: WiFiV2Manager._udp_discover(
                targets=[host] + WiFiV2Manager._broadcast_targets()), self)
        self._power.finished.connect(self._on_power_finished)
        self._power.state.connect(self._on_machine_state)
        # while there is no connection, ping tells "off" from "on, not connected"
        self._state_timer = QTimer(self)
        self._state_timer.timeout.connect(self._check_machine_state)
        self._state_timer.start(20_000)
        QTimer.singleShot(1000, self._check_machine_state)
        self._conn_screen.power_btn.clicked.connect(self._on_power)
        self._conn_screen.morning_btn.clicked.connect(self._on_morning)
        self._dashboard.morning_btn.clicked.connect(self._on_morning)
        self._morning_timer = QTimer(self)
        self._morning_timer.setSingleShot(True)
        self._morning_timer.timeout.connect(self._on_morning_timeout)
        self._dashboard.power_btn.clicked.connect(self._on_power)
        self._conn_screen.bot_setup_btn.clicked.connect(self._on_bot_setup)

        # System tray
        self._quitting = False
        self._setup_tray()
        self._refresh_power()
        self._tick_clock()
        self._show_weather()
        self._fetch_weather()

        # Launch: setup screen if no hash, otherwise auto-connect
        if self._wifi._auth_hash:
            self._stack.setCurrentWidget(self._conn_screen)
            QTimer.singleShot(300, self._auto_connect)
        else:
            self._stack.setCurrentWidget(self._setup_screen)

    # ======================================================================
    # System tray
    # ======================================================================

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray = None
            return

        self._tray = QSystemTrayIcon(self)
        icon_path = os.path.join(APP_DIR, "icon_256.png")
        if os.path.exists(icon_path):
            self._tray.setIcon(QIcon(icon_path))
        self._tray.setToolTip("JURA Desktop Control")
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.messageClicked.connect(self._tray_show)    # click a notification

        menu = QMenu()
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {BG_CARD};
                color: {TEXT};
                border: 1px solid {BORDER};
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 24px 6px 12px;
            }}
            QMenu::item:selected {{
                background-color: {GOLD_DARK};
                color: {TEXT_DARK};
            }}
            QMenu::separator {{
                height: 1px;
                background: {BORDER};
                margin: 4px 8px;
            }}
        """)

        show_action = QAction(tr("Show Window"), self)
        show_action.triggered.connect(self._tray_show)
        menu.addAction(show_action)
        menu.addSeparator()

        self._tray_power = QAction("Turn machine on", self)
        self._tray_power.triggered.connect(self._on_power)
        self._tray_power.setVisible(False)
        menu.addAction(self._tray_power)

        self._tray_morning = QAction(jura_info.coffee_name(datetime.datetime.now().hour), self)
        self._tray_morning.triggered.connect(self._on_morning)
        self._tray_morning.setVisible(False)
        menu.addAction(self._tray_morning)

        self._tray_espresso = QAction(tr("Brew Espresso"), self)
        self._tray_espresso.triggered.connect(lambda: self._tray_brew(0x02))
        menu.addAction(self._tray_espresso)

        self._tray_coffee = QAction(tr("Brew Coffee"), self)
        self._tray_coffee.triggered.connect(lambda: self._tray_brew(0x03))
        menu.addAction(self._tray_coffee)

        self._tray_hotwater = QAction(tr("Brew Hot Water"), self)
        self._tray_hotwater.triggered.connect(lambda: self._tray_brew(0x0D))
        menu.addAction(self._tray_hotwater)

        menu.addSeparator()
        self._tray_notify = QAction(tr("Notifications"), self)
        self._tray_notify.setCheckable(True)
        self._tray_notify.setChecked(self._notifications_enabled())
        self._tray_notify.toggled.connect(self._on_notify_toggled)
        menu.addAction(self._tray_notify)
        self._tray_autostart = QAction(tr("Start at login"), self)
        self._tray_autostart.setCheckable(True)
        self._tray_autostart.setChecked(autostart_enabled())
        self._tray_autostart.toggled.connect(set_autostart)
        menu.addAction(self._tray_autostart)
        language_menu = menu.addMenu(tr("Language"))
        current = self._settings.get("language", "auto")
        group = QActionGroup(language_menu)          # only one ticked
        self._language_actions = {}
        for code, name in LANGUAGES:
            choice = language_menu.addAction(name)
            choice.setCheckable(True)
            group.addAction(choice)
            self._language_actions[code] = choice
            choice.setChecked(code == current)
            choice.triggered.connect(lambda _, c=code: self._on_language(c))
        bot_setup = QAction(tr("SwitchBot setup..."), self)
        bot_setup.triggered.connect(self._on_bot_setup)
        menu.addAction(bot_setup)
        self._tray_status = QAction(tr("Not connected"), self)
        self._tray_status.setEnabled(False)
        menu.addAction(self._tray_status)
        menu.addSeparator()

        quit_action = QAction(tr("Quit"), self)
        quit_action.triggered.connect(self._tray_quit)
        menu.addAction(quit_action)

        self._tray.setContextMenu(menu)
        self._tray.show()
        self._update_tray_brew_actions(self._wifi.is_connected)

    # -- Desktop notifications (system tray balloons) --

    def _notifications_enabled(self):
        return bool(self._settings.get("notifications", True))

    def _on_notify_toggled(self, on):
        self._settings.set("notifications", bool(on))
        self._settings.save()

    def _notify(self, title, text, icon=None):
        logging.getLogger("jura_ui").info("notify: %s | %s", title, text.replace("\n", ", "))
        if not self._tray or not self._notifications_enabled():
            return
        self._tray.showMessage(
            title, text,
            QSystemTrayIcon.Information if icon is None else icon, 8000,
        )

    def _window_in_use(self):
        """True when the user is looking at the window (no balloon needed)."""
        return self.isVisible() and not self.isMinimized() and self.isActiveWindow()

    def _on_lost_timeout(self):
        if (self._reconnecting and not self._offline_by_user
                and not self._switched_off):
            self._lost_notified = True
            self._notify(
                tr("Lost connection to the machine"),
                tr("It may be switched off or out of range. Still trying to reconnect."),
                QSystemTrayIcon.Warning,
            )

    def _update_tray_brew_actions(self, connected):
        self._refresh_power(connected)
        if not self._tray:
            return
        for action in (self._tray_espresso, self._tray_coffee, self._tray_hotwater):
            action.setEnabled(connected and self._status_on is not False
                              and not self._machine_busy)
        if self._power is None:
            self._tray_status.setText(tr("Connected") if connected else tr("Not connected"))
        else:
            self._update_tooltip(connected)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._tray_show()

    def _tray_show(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _tray_brew(self, product_code):
        """Quick-brew from tray with saved preferences."""
        if not self._wifi.is_connected or self._wifi.is_brewing:
            return
        self._tray_show()
        product = next((p for p in E4_PRODUCTS if p.code == product_code), None)
        if not product:
            return
        saved = self._settings.get_product(product.name)
        strength = saved.get("strength", product.strength_default)
        volume = saved.get("volume", product.volume_default)
        temp = saved.get("temperature", product.temp_default)
        # Show confirmation dialog (safety — don't brew without user seeing it)
        dlg = BrewConfirmDialog(product.name, strength, volume, temp, self)
        dlg.move(self.mapToGlobal(self.rect().center()) - dlg.rect().center())
        if dlg.exec_() == QDialog.Accepted:
            self._stack.setCurrentWidget(self._dashboard)
            self._dashboard.begin_brew_request(product_code)
            self._on_brew(product_code, strength, volume, product.volume_step, temp)

    def _tray_quit(self):
        self._quitting = True
        self.close()

    # ======================================================================
    # SwitchBot power (optional)
    # ======================================================================

    def _reported_on(self):
        """True/False as the connected machine says, None without a live status."""
        return self._status_on if self._wifi.is_connected else None

    def _refresh_power(self, connected=None):
        power = self._power
        if power is None:
            return
        if connected is None:
            connected = self._wifi.is_connected
        configured = bool(self._settings.get("switchbot_address"))
        turn_on = power.target_on if power.busy else (
            not connected or self._status_on is False)
        verb = "on" if turn_on else "off"
        # just connected, no status yet: on and standby look the same
        unsure = connected and self._status_on is None
        if power.busy:
            busy = tr("Turning on...") if turn_on else tr("Turning off...")
            labels = (tr(busy).upper(), tr(busy), tr(busy))
        else:
            labels = (tr(f"TURN {verb.upper()} VIA SWITCHBOT"), tr(f"Turn {verb} (SwitchBot)"),
                      tr(f"Turn machine {verb} (SwitchBot)"))
        self._conn_screen.power_btn.setText(labels[0])
        self._dashboard.power_btn.setText(labels[1])
        text = labels[2]
        for button in (self._conn_screen.power_btn, self._dashboard.power_btn):
            button.setVisible(configured)
            button.setEnabled(not power.busy and not unsure)
        label = (tr("Waiting for the machine… (cancel)") if self._morning
                 else jura_info.coffee_name(datetime.datetime.now().hour))
        for button in (self._conn_screen.morning_btn, self._dashboard.morning_btn):
            button.setText("☕  " + label)
            button.setVisible(configured)
        morning = getattr(self, "_tray_morning", None)
        if morning is not None:
            morning.setText(label)
            morning.setVisible(configured)
        action = getattr(self, "_tray_power", None)
        if action is not None:
            action.setText(text)
            action.setVisible(configured)
            action.setEnabled(not power.busy and not unsure)
        self._update_tooltip(connected)

    def _check_machine_state(self):
        host = self._settings.get("dongle_ip")
        if host and not self._wifi.is_connected:
            self._power.check_state(host)

    def _on_machine_state(self, is_on):
        was_on, self._machine_on = self._machine_on, is_on
        self._update_tooltip()
        # The first connect gave up while the machine was off; it has just
        # been switched on (by hand, J.O.E., ...): connect without a click.
        if (is_on and was_on is False and not self._power.busy
                and not self._wifi.is_connected and not self._reconnecting
                and not self._offline_by_user and self._wifi._auth_hash
                and self._stack.currentWidget() is self._conn_screen):
            self._conn_screen.start_animation(tr("Connecting"))
            QTimer.singleShot(3000, self._auto_connect)

    def _update_tooltip(self, connected=None):
        """Hovering the tray icon says whether the machine is on."""
        if self._power is None or not getattr(self, "_tray", None):
            return
        if connected is None:
            connected = self._wifi.is_connected
        if self._power.busy:
            state = tr("Turning on...") if self._power.target_on else tr("Turning off...")
            lines = [state]
        elif connected and self._status_on is False:
            lines = [tr("Machine: OFF (standby)")]
        elif connected:
            lines = [tr("Machine: ON (connected)")]
            lines += [tr(name) for _, name, _ in self._last_alerts or []]
        elif self._machine_on is None:
            lines = [tr("Machine: checking...")]
        else:
            lines = [tr("Machine: not connected") if self._machine_on else tr("Machine: not answering (probably off)")]
        self._tray.setToolTip("\n".join(["JURA E4"] + lines))
        self._tray_status.setText(lines[0])

    def _on_power(self, *_):
        address = self._settings.get("switchbot_address")
        if not address or self._power.busy:
            return
        turn_on = not self._wifi.is_connected or self._status_on is False
        host = self._settings.get("dongle_ip")
        if not host:
            self._tray_show()
            tell(
                self, "SwitchBot",
                tr("Connect to the machine once first, so the app can tell whether it is on."))
            return
        if not turn_on:
            if self._wifi.is_brewing:
                self._dashboard.show_error(tr("Wait for the brew to finish"))
                return
            self._tray_show()
            if not ask(self, tr("Turn the machine off?"), tr("The SwitchBot will press the power button."),
                       tr("Turn off"), tr("Cancel")):
                return
            if self._wifi.is_brewing or self._power.busy:
                return
        if self._power.switch(address, self._settings.get("switchbot_password", ""),
                              host, turn_on, self._reported_on):
            self._switched_off = not turn_on
            self._refresh_power()

    def _on_power_finished(self, outcome, detail):
        if outcome in ("turned_on", "already_on"):
            self._machine_on = True
        elif outcome in ("turned_off", "already_off"):
            self._machine_on = False
        self._refresh_power()
        if outcome == "unknown":
            # reachable but no status yet: connect, then the button knows
            self._switched_off = False
            self._connect_after_power_on()
            if self._morning:
                self._morning_pressed = False   # nothing was pressed yet
                return
            self._notify("SwitchBot", tr("Checking the machine first. Try again once connected."))
        if outcome in ("turned_on", "already_on"):
            self._switched_off = False
            self._connect_after_power_on()
        if outcome in ("error", "no_response") and self._morning:
            self._end_morning()
        if outcome in ("error", "no_response"):
            self._switched_off = False
            text = tr_msg(detail) if detail else tr("The Bot pressed, but the machine did not change state.")
            if self._window_in_use():
                tell(self, "SwitchBot", text)
            else:
                self._notify("SwitchBot", text, QSystemTrayIcon.Warning)
        elif outcome in ("turned_on", "turned_off") and not self._window_in_use():
            self._notify("SwitchBot", tr("Machine switched " + outcome.rsplit("_", 1)[1] + "."))

    def _connect_after_power_on(self):
        self._offline_by_user = False
        if self._wifi.is_connected:
            return
        if self._reconnecting:
            # a retry is already scheduled or in flight: just make it come soon
            self._reconnect_attempts = 0
            if self._reconnect_timer.isActive():
                self._reconnect_timer.start(3000)
            return
        self._stack.setCurrentWidget(self._conn_screen)
        self._conn_screen.start_animation(tr("Connecting"))
        QTimer.singleShot(3000, self._auto_connect)   # the dongle needs a moment

    # -- clock and weather --

    _weather_at = 0.0

    def _tick_clock(self):
        # timers stand still while the computer sleeps; the wall clock does not
        if self._weather and time.time() - self._weather_at > WEATHER_STALE_S:
            self._weather = None
            self._show_weather()
            self._fetch_weather()
        text = jura_info.clock_text()
        if text != self._conn_screen.clock_label.text():
            self._conn_screen.clock_label.setText(text)
            self._dashboard.clock_label.setText(text)
            self._refresh_power()               # the coffee's name follows the hour

    def _show_weather(self):
        place = self._settings.get("weather_place")
        if not place:
            text = tr("Add weather…")
        elif self._weather:
            symbol, words = jura_info.describe(self._weather[1])
            text = f"{symbol} {self._weather[0]}°C {words} · {place['name']}"
        else:
            text = (tr("Weather unavailable") if self._weather_failed else place["name"] + " …")
        for screen in (self._conn_screen, self._dashboard):
            screen.weather_btn.setText(text)
            screen.weather_btn.setToolTip(
                tr("Weather data: Open-Meteo.com. Click to change the city."))

    def _fetch_weather(self):
        place = self._settings.get("weather_place")
        if not place:
            return

        def done(result, error):
            if place != self._settings.get("weather_place"):
                return
            self._weather_failed = error is not None
            self._weather = result              # never show a stale reading as current
            self._weather_at = time.time()
            self._show_weather()
            if error is not None:               # e.g. no network yet at login
                self._weather_retry.start(WEATHER_RETRY_MS)
            else:
                self._weather_retry.stop()

        self._net.run(lambda: jura_info.current_weather(place), done)

    def _on_set_city(self, *_):
        place = self._settings.get("weather_place") or {}
        dialog = Dialog(tr("Weather"),
                        tr("Type your city. Only this name and its coordinates are sent "
                           "to Open-Meteo.com. Leave empty to turn weather off."), self)
        field = QLineEdit(place.get("name", ""))
        field.setPlaceholderText(tr("City"))
        dialog.body.addWidget(field)
        dialog.add_button(tr("Cancel"), 0)
        dialog.add_button(tr("Save"), 1, primary=True)
        if dialog.exec_() != 1:
            return
        name = field.text().strip()
        if not name:
            self._set_place(None)
            return
        language = "ro" if tr("Quit") != "Quit" else "en"

        def done(found, error):
            if found is None:
                tell(self, tr("Weather"), tr("Could not reach the weather service.") if error
                     else tr("City not found."))
                return
            self._set_place(found)

        self._net.run(lambda: jura_info.find_city(name, language), done)

    def _set_place(self, place):
        self._settings.set("weather_place", place)
        self._settings.save()
        self._weather, self._weather_failed = None, False
        self._show_weather()
        self._fetch_weather()

    # -- morning coffee: power on -> wait until ready -> cup? -> brew --

    def _on_morning(self, *_):
        if self._morning:                      # second click cancels the waiting
            self._end_morning()
            return
        if self._wifi.is_brewing:
            return
        self._morning, self._morning_blockers, self._morning_pressed = True, None, False
        self._morning_timer.start(5 * 60_000)
        self._refresh_power()
        if self._wifi.is_connected and self._status_on:
            self._check_morning(self._last_alerts or [])
        elif self._wifi.is_connected and self._status_on is None:
            pass                               # the first status decides
        elif not self._power.busy:
            self._on_power()
            self._morning_pressed = self._power.busy
            if not self._power.busy:           # could not even start
                self._end_morning()

    def _end_morning(self):
        self._morning = False
        self._morning_timer.stop()
        self._refresh_power()

    def _on_morning_timeout(self):
        self._end_morning()
        self._notify(jura_info.coffee_name(datetime.datetime.now().hour), tr("The machine did not get ready in time."),
                     QSystemTrayIcon.Warning)

    def _check_morning(self, alerts):
        """Called with each status while waiting."""
        bits = {bit for bit, _, _ in alerts}
        if not self._morning:
            return
        if 47 in bits:
            # connected only now and it turns out to be in standby
            if not self._morning_pressed and not self._power.busy:
                self._morning_pressed = True
                self._on_power()
            return
        blockers = [name for bit, name, _ in alerts if bit in self._BREW_BLOCKERS_COFFEE]
        if blockers:
            if blockers != self._morning_blockers:
                self._morning_blockers = blockers
                self._notify(jura_info.coffee_name(datetime.datetime.now().hour),
                             tr("Fix first: {}").format(", ".join(tr(b) for b in blockers)),
                             QSystemTrayIcon.Warning)
            return
        if 13 not in bits:                     # still heating or rinsing
            return
        self._end_morning()
        self._offer_morning_cup()

    def _offer_morning_cup(self):
        self._tray_show()
        self._stack.setCurrentWidget(self._dashboard)
        dialog = Dialog(tr("The machine is ready"),
                        tr("Wait for any rinsing to stop, put your cup under the spout, "
                           "then choose."), self)
        dialog.add_button(tr("Cancel"), 0)
        products = [p for p in E4_PRODUCTS if p.code != 0x0D]
        for product in products:
            saved = self._settings.get_product(product.name)
            volume = saved.get("volume", product.volume_default)
            dialog.add_button(f"{tr(product.name)} · {volume} ml", product.code, primary=True)
        # Enter must not brew by accident
        for button in dialog.findChildren(QPushButton):
            button.setAutoDefault(False)
        code = dialog.exec_()
        product = next((p for p in products if p.code == code), None)
        if product is None or self._wifi.is_brewing or not (
                self._wifi.is_connected or self._reconnecting):
            return
        saved = self._settings.get_product(product.name)
        self._dashboard.begin_brew_request(product.code)
        self._on_brew(product.code,
                      saved.get("strength", product.strength_default),
                      saved.get("volume", product.volume_default),
                      product.volume_step,
                      saved.get("temperature", product.temp_default))

    def _on_bot_setup(self, *_):
        self._tray_show()
        dialog = BotSetupDialog(self._power,
                                self._settings.get("switchbot_address", ""),
                                self._settings.get("switchbot_password", ""), self)
        if dialog.exec_() == QDialog.Accepted:
            address, password = dialog.values()
            self._settings.set("switchbot_address", address)
            self._settings.set("switchbot_password", password)
            self._settings.save()
            self._refresh_power()

    # ======================================================================
    # Setup
    # ======================================================================

    def _on_language_link(self, *_):
        self._on_language("en" if tr("Quit") != "Quit" else "ro")

    def _on_language(self, code):
        self._settings.set("language", code)
        self._settings.save()
        if code in getattr(self, "_language_actions", {}):   # chosen by the link
            self._language_actions[code].setChecked(True)
        self._tray_show()
        if ask(self, "JURA", tr("Restart the app to apply the language?"),
               tr("Restart"), tr("Later")):
            # started after the single-instance lock has been released
            QApplication.instance().aboutToQuit.connect(
                lambda: QProcess.startDetached(sys.executable, [os.path.abspath(__file__)]))
            self._tray_quit()
            QApplication.instance().quit()

    def _on_change_key(self, *_):
        self._reconnecting = False
        self._reconnect_timer.stop()
        self._setup_screen.cancel_btn.show()
        self._stack.setCurrentWidget(self._setup_screen)

    def _on_hash_submitted(self, auth_hash):
        self._settings.set("auth_hash", auth_hash)
        self._settings.save()
        self._wifi._auth_hash = auth_hash
        self._stack.setCurrentWidget(self._conn_screen)
        QTimer.singleShot(300, self._auto_connect)

    # ======================================================================
    # Auto-connect flow
    # ======================================================================

    def _auto_connect(self):
        """Try saved IP first, fall back to UDP discovery."""
        self._offline_by_user = False
        self._tried_scan = False
        saved_ip = self._settings.get("dongle_ip")
        if saved_ip:
            self._conn_screen.start_animation(tr("Connecting"))
            self._wifi.connect_machine(saved_ip)
        else:
            self._conn_screen.start_animation(tr("Discovering machine"))
            self._wifi.scan()

    def _on_scan_finished(self, devices):
        if self._offline_by_user:
            return
        if devices:
            dev = devices[0]
            self._conn_screen.start_animation(tr("Connecting"))
            self._wifi.connect_machine(dev.ip, dev.port)
        else:
            text = (
                tr("No JURA machine found on the network.\n"
                "Make sure the WiFi Connect dongle is plugged in\n"
                "and the machine is powered on.")
            )
            err = self._last_connect_error
            if err:
                text += "\n\n" + tr("Last connection attempt: {}").format(tr_msg(err))
            self._conn_screen.show_fallback(
                text, self._settings.get("dongle_ip", "")
            )

    def _on_manual_connect(self, ip, port):
        self._offline_by_user = False
        self._wifi.connect_machine(ip, port)

    def _on_retry(self):
        self._offline_by_user = False
        self._conn_screen.start_animation(tr("Discovering machine"))
        self._wifi.scan()

    # ======================================================================
    # Connection callbacks
    # ======================================================================

    def _on_connected(self, info):
        if self._offline_by_user:
            # A connect that was already in flight finished after the user
            # pressed Disconnect -- honour the Disconnect.
            self._user_disconnect = True
            self._wifi.disconnect_machine()
            return
        self._reconnecting = False
        self._reconnect_attempts = 0
        self._switched_off = False
        self._connected_at = time.monotonic()
        self._lost_timer.stop()
        self._conn_screen.stop_animation()

        # Save the working IP for next launch
        if self._wifi._dongle_ip:
            self._settings.set("dongle_ip", self._wifi._dongle_ip)
            self._settings.save()

        if self._power is not None:
            QTimer.singleShot(6000, self._snapshot_counters)
        self._dashboard.set_machine_info(info)
        self._dashboard.set_connected()
        self._stack.setCurrentWidget(self._dashboard)
        self._update_tray_brew_actions(True)

    def _on_connect_failed(self, msg):
        # During reconnect — retry after delay
        if self._reconnecting:
            self._reconnect_attempts += 1
            delay = RECONNECT_DELAYS_MS[
                min(self._reconnect_attempts - 1, len(RECONNECT_DELAYS_MS) - 1)
            ]
            self._dashboard.set_reconnecting(self._reconnect_attempts)
            self._reconnect_timer.start(delay)
            if self._reconnect_attempts % 10 == 3:     # then about every 5 min
                self._look_for_moved_dongle()
            return

        # During initial connect — try scan as fallback (remember why this
        # attempt failed: it is the most useful thing to show if the scan
        # finds nothing either, e.g. the "Close J.O.E. first" hint)
        if not self._tried_scan:
            self._last_connect_error = msg
            self._tried_scan = True
            self._conn_screen.start_animation(tr("Discovering machine"))
            self._wifi.scan()
            return

        # All attempts exhausted — show manual fallback
        self._conn_screen.show_fallback(
            tr("Connection failed: {}").format(tr_msg(msg)),
            self._settings.get("dongle_ip", ""),
        )

    _net = None

    def _look_for_moved_dongle(self):
        """The router may have given the dongle a new address."""
        if self._net is None:
            return

        def done(found, error):
            # only when the answer is unambiguous
            if not self._reconnecting or not found or len(found) != 1:
                return
            if found[0].ip != self._settings.get("dongle_ip"):
                logging.getLogger("jura_ui").info("dongle found at a new address: %s", found[0].ip)
                self._settings.set("dongle_ip", found[0].ip)
                self._settings.save()
                self._reconnect_timer.start(1000)

        self._net.run(lambda: self._wifi._udp_discover(3.0), done)

    _quitting = False

    def _on_disconnected(self):
        if self._quitting:
            return              # our own goodbye: nothing to reconnect
        self._last_alerts = None
        if self._status_on is False:
            # it said it was in standby: the dongle going away next is expected
            self._switched_off = True
        self._status_on = None
        self._machine_busy = False
        # off: stay locked. A short drop: unlocked, the order is held for it
        self._dashboard.set_unavailable(self._switched_off)
        self._end_finishing()           # the drop after a drink is its end
        if self._power is not None:
            self._machine_on = None
            QTimer.singleShot(2000, self._check_machine_state)
        self._brew_safety_timer.stop()
        self._dashboard.on_brew_status_clear()
        self._dashboard.set_machine_progress("", -1)
        # no stale "Coffee ready" while the link is down
        self._dashboard.update_alerts([(-1, "Reconnecting...", "warning")])
        self._update_tray_brew_actions(False)

        if self._user_disconnect:
            self._user_disconnect = False
            self._lost_timer.stop()
            self._lost_notified = False
            self._dashboard.set_disconnected()
            self._stack.setCurrentWidget(self._conn_screen)
            self._conn_screen.show_status(tr("Disconnected"), AMBER)
            for w in self._conn_screen._fallback_widgets:
                w.show()
            self._conn_screen._ip_input.setText(
                self._settings.get("dongle_ip", "")
            )
            return

        # Unexpected disconnect — auto-reconnect
        self._lost_timer.start(NOTIFY_LOST_AFTER_MS)
        self._reconnecting = True
        self._reconnect_attempts = 0
        self._dashboard.set_reconnecting()
        self._try_reconnect()

    def _try_reconnect(self):
        if self._offline_by_user or not self._reconnecting:
            return
        ip = self._settings.get("dongle_ip", DEFAULT_DONGLE_IP)
        self._wifi.connect_machine(ip)

    # ======================================================================
    # User actions
    # ======================================================================

    def _on_disconnect(self):
        self._user_disconnect = True
        self._offline_by_user = True
        self._reconnecting = False
        self._queued_brew = None
        self._reconnect_timer.stop()
        was_connected = self._wifi.is_connected
        self._wifi.disconnect_machine()
        if not was_connected:
            # Pressed while reconnecting: there is no live link to tear down,
            # so the backend emits no `disconnected` signal -- finish the UI
            # transition here (the button used to do nothing in that state).
            self._on_disconnected()

    # The dongle ends the session on its own (right after warm-up, and after a
    # drink); a drink confirmed during those few seconds is sent afterwards.
    BREW_WAIT_MS = 15_000
    _queued_brew = None
    _reconnecting = False
    _offline_by_user = False

    def _expire_queued_brew(self, request):
        if self._queued_brew is request:
            self._queued_brew = None
            self._dashboard.on_brew_error("Not connected - nothing was brewed")

    def _on_brew(self, code, strength, vol_ml, step, temp):
        if (self._reconnecting and not self._offline_by_user
                and not self._wifi.is_connected):
            request = (code, strength, vol_ml, step, temp)
            self._queued_brew = request
            self._dashboard.show_waiting()
            QTimer.singleShot(self.BREW_WAIT_MS,
                              lambda: self._expire_queued_brew(request))
            return
        self._queued_brew = None            # never two drinks for one wish
        if self._wifi.is_brewing:
            # Toast only: on_brew_error would reset the running brew's card.
            self._dashboard.show_error(tr("A brew is already in progress"))
            return
        blockers = self._brew_blockers(code)
        if blockers:
            self._dashboard.on_brew_error(tr("Fix first: {}").format(", ".join(tr(b) for b in blockers)))
            return
        self._brew_timer.stop()  # Cancel any stale brew-clear from old status polls
        # Save preferences
        product = next((p for p in E4_PRODUCTS if p.code == code), None)
        self._brew_name = product.name if product else tr("Coffee")
        self._brew_notified = False
        if product:
            self._settings.set_product(product.name, strength, vol_ml, temp)
            self._settings.save()
        self._wifi.brew(code, strength, vol_ml, step, temp)

    # ======================================================================
    # Status & brew callbacks
    # ======================================================================

    # Alert bits that stop a brew from working, per product class. Checked
    # against the latest status poll BEFORE sending @TP so the user gets the
    # reason at once instead of a silent no-op / 120 s timeout. Hot water needs
    # no beans or grounds container, so those bits don't block it.
    _BREW_BLOCKERS_COFFEE = frozenset({0, 1, 2, 3, 4, 5, 6, 8, 10, 17, 29, 30, 40})
    _BREW_BLOCKERS_WATER = frozenset({0, 1, 3, 5, 6, 8, 17, 29, 30, 40})

    def _brew_blockers(self, code):
        """Names of active alerts that would prevent brewing `code`."""
        if self._finishing:
            return ["wait until it finishes"]
        if not self._last_alerts:
            return []
        if any(bit == 47 for bit, _, _ in self._last_alerts):
            return ["Machine is off"]
        if any(bit in (-2, -5) for bit, _, _ in self._last_alerts):
            return ["wait until it finishes"]
        bits = self._BREW_BLOCKERS_WATER if code == 0x0D else self._BREW_BLOCKERS_COFFEE
        return [name for bit, name, _ in self._last_alerts if bit in bits]

    def _on_status(self, alerts):
        if self._finishing:
            if any(bit == -3 for bit, _, _ in alerts):
                self._finishing_seen = True
            elif self._finishing_seen:
                self._end_finishing()
            else:
                alerts = [x for x in alerts if x[0] != 13] + [(-3, "Finishing", "info")]
        self._last_alerts = alerts
        if self._queued_brew is not None and not any(bit == -5 for bit, _, _ in alerts):
            # checked against this fresh status, like any other brew
            request, self._queued_brew = self._queued_brew, None
            QTimer.singleShot(0, lambda: self._on_brew(*request))
        was_on, self._status_on = self._status_on, not any(bit == 47 for bit, _, _ in alerts)
        if self._power is not None and was_on != self._status_on:
            self._refresh_power(True)
            self._dashboard.set_standby(not self._status_on)
            self._update_tray_brew_actions(True)
        msgs, current = new_alert_notifications(alerts, self._notified_bits)
        # a machine that is off, or a status made up only of our own progress
        # entries, says nothing about which warnings are gone
        if self._status_on and any(bit >= 0 for bit, _, _ in alerts):
            if time.monotonic() - self._connected_at < ALERT_SETTLE_S:
                current |= self._notified_bits      # do not announce twice
            self._notified_bits = current
        if self._status_on and self._lost_notified:
            self._lost_notified = False
            self._notify(tr("Machine back online"), tr("Connection to the JURA E4 restored."))
        if msgs and self._status_on:   # nothing to fix on a machine that is off
            self._notify(tr("Machine needs attention"), "\n".join(msgs), QSystemTrayIcon.Warning)
        self._dashboard.update_alerts(alerts)
        busy = any(bit in (-2, -5) for bit, _, _ in alerts)
        self._dashboard.set_unavailable(busy or not self._status_on)
        if busy != self._machine_busy:
            self._machine_busy = busy
            self._update_tray_brew_actions(True)
        self._update_tooltip(True)
        if self._morning:
            # outside this signal handler: the dialog runs its own event loop
            QTimer.singleShot(0, lambda: self._check_morning(alerts))
        if any(bit == 31 for bit, _, _ in alerts):
            # Bit 31 ("Enjoy your coffee") is a fallback safety net for the
            # rare case where the machine's own @TV completion push was
            # somehow missed -- it must NOT be treated as "this brew just
            # finished" while the backend itself still considers a brew in
            # flight. Bit 31 can legitimately persist on the machine's own
            # status from a PREVIOUS brew while a brand new one is actively
            # pouring; gating only on "is some card showing an animation"
            # (the old check) couldn't tell those two cases apart and could
            # snap a genuinely in-progress brew's overlay shut early.
            if self._dashboard._brewing_card_idx is not None and not self._wifi.is_brewing:
                self._brew_timer.start(3000)
                self._brew_safety_timer.stop()

    def _on_brew_started(self):
        self._brew_timer.stop()  # Cancel any stale brew-clear from old status polls
        self._dashboard.on_brew_started()
        self._show_brew_stage("Preparing")
        self._brew_safety_timer.start(120_000)

    # After 100 % the machine is busy for another ~10 s; an order sent then
    # is lost, so the buttons wait. Ends with the machine's session drop (or
    # its own report), at the latest after FINISH_MAX_MS. The fill only
    # paces the wait (~11 s measured) and stays full if the end is late.
    FINISH_MAX_MS = 20_000
    FINISH_FILL_MS = 11_000
    _finishing = False
    _finishing_seen = False
    _finish_round = 0

    _last_alerts = None

    def _show_brew_stage(self, name):
        """The status bar follows the drink: no polls arrive while it pours,
        so "Coffee ready" would otherwise sit there the whole time."""
        keep = [x for x in (self._last_alerts or []) if x[0] >= 0 and x[0] != 13]
        self._dashboard.update_alerts([(-4, name, "info")] + keep)

    def _start_finishing(self):
        self._finishing, self._finishing_seen = True, False
        self._finish_round += 1
        this = self._finish_round
        QTimer.singleShot(self.FINISH_MAX_MS,
                          lambda: this == self._finish_round and self._end_finishing())
        self._dashboard.set_finishing(True, self.FINISH_FILL_MS)

    def _end_finishing(self):
        if self._finishing:
            self._finishing = False
            self._dashboard.set_finishing(False)

    def _on_brew_step(self, step):
        """Hot water: nothing flows until the tap on the machine is opened."""
        self._brew_safety_timer.start(310_000)
        self._dashboard.on_brew_step(step)
        self._show_brew_stage(step)
        if not self._window_in_use():
            self._notify(tr(self._brew_name or "Hot Water"), tr(step))

    def _on_brew_progress(self, percent, stage):
        self._dashboard.on_brew_progress(percent, stage)
        if percent < 100:
            grinding = (percent == 0 and stage == BrewingAnimationWidget.GRINDING
                        and self._brew_name != "Hot Water")
            self._show_brew_stage("Grinding" if grinding else
                                  "Preparing" if percent == 0 else "Pouring")
        if percent >= 100:
            self._brew_safety_timer.stop()
            self._brew_timer.start(3000)
            if not self._brew_notified:   # 100% can arrive twice (full + short @TV)
                self._brew_notified = True
                self._start_finishing()
                if not self._window_in_use():
                    self._notify(tr("{} is ready").format(tr(self._brew_name or tr("Coffee"))),
                                 tr("Close the tap") if self._brew_name == "Hot Water"
                                 else tr("Enjoy your coffee!"))

    def _on_brew_error(self, msg):
        self._dashboard.on_brew_error(msg)
        self._brew_safety_timer.stop()
        if not self._window_in_use():
            self._notify(tr("Brew failed"), tr_msg(msg), QSystemTrayIcon.Warning)

    def _on_brew_timeout(self):
        self._dashboard.on_brew_error(tr("Brew timed out (120s)"))
        self._dashboard.on_brew_status_clear()

    def _on_brew_stale_alert_timeout(self):
        """Fires 3s after a lingering 'Enjoy your coffee' status alert with
        no backend brew in flight -- meaning the primary @TV completion
        push was likely missed. Drive the same graceful completion path a
        real 100% progress update would (2.5s 'Enjoy' animation, then the
        toast + unlock), instead of silently snapping the UI back to
        controls with no explanation. A no-op if nothing is showing as
        brewing by the time this fires."""
        self._dashboard.on_brew_progress(100, 0)

    def _on_error(self, msg):
        if self._stack.currentWidget() == self._conn_screen:
            self._conn_screen.show_fallback(
                msg, self._settings.get("dongle_ip", "")
            )

    # ======================================================================
    # Statistics
    # ======================================================================

    def _stats_unavailable_reason(self):
        """Why statistics can't be read right now, or None. The backend
        silently no-ops while brewing/disconnected, which used to leave the
        screen on "Loading statistics..." forever."""
        if self._wifi.is_brewing:
            return tr("Cannot read statistics while brewing")
        if self._finishing:
            return tr("Cannot read statistics while finishing")
        if not self._wifi.is_connected:
            return tr("Not connected to the machine")
        return None

    def _on_show_stats(self):
        reason = self._stats_unavailable_reason()
        if reason:
            self._dashboard.show_error(reason)
            return
        self._stats_screen.show_loading()
        self._stats_screen.show_history()
        self._stack.setCurrentWidget(self._stats_screen)
        self._wifi.read_statistics()

    def _on_stats_back(self):
        self._stack.setCurrentWidget(self._dashboard)

    def _on_stats_refresh(self):
        reason = self._stats_unavailable_reason()
        if reason:
            self._stats_screen.show_message(reason)
            return
        self._stats_screen.show_loading()
        self._wifi.read_statistics()

    def _on_statistics_ready(self, stats):
        try:
            jura_history.record(stats)
        except OSError as e:
            logging.getLogger(__name__).warning("history not saved: %s", e)
        self._stats_screen.update_statistics(stats)
        self._stats_screen.show_history()

    def _snapshot_counters(self):
        """Read the counters quietly after connecting, for the history."""
        if self._wifi.is_connected and not self._wifi.is_brewing:
            self._wifi.read_statistics()

    def closeEvent(self, event):
        # Minimize to tray instead of quitting (if tray is available)
        if self._tray and not self._quitting:
            event.ignore()
            self.hide()
            if not self._told_background:
                self._told_background = True
                self._notify("JURA Desktop Control",
                             tr("Running in the background. Right-click the tray icon for options."))
            return
        # Actually quitting
        self._quitting = True
        self._reconnect_timer.stop()
        if self._tray:
            self._tray.hide()
        self._wifi.disconnect_and_wait()
        self._wifi.shutdown()
        event.accept()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _setup_logging():
    """Route every logger.debug/info/warning call (brew progress percent/
    temp, connection state, protocol errors, etc.) to a rotating file --
    without this, nothing configures a handler and it all goes nowhere,
    making any brew/connection issue impossible to diagnose after the
    fact."""
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    log_file = os.path.join(SETTINGS_DIR, "jura.log")
    handler = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=2)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
    ))
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)


def wait_for_tray(window, tries=15, delay_ms=2000):
    """At login the panel may load after us: keep trying for ~30 s, and only
    then fall back to a visible window."""
    def attempt(left):
        window._setup_tray()
        if window._tray:
            return
        if left > 1:
            QTimer.singleShot(delay_ms, lambda: attempt(left - 1))
        else:
            window.show()

    QTimer.singleShot(delay_ms, lambda: attempt(tries))


def main():
    _setup_logging()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(BG))
    palette.setColor(QPalette.WindowText, QColor(TEXT))
    palette.setColor(QPalette.Base, QColor(BG_ELEVATED))
    palette.setColor(QPalette.AlternateBase, QColor(BG_CARD))
    palette.setColor(QPalette.Text, QColor(TEXT))
    palette.setColor(QPalette.Button, QColor(BG_CARD))
    palette.setColor(QPalette.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.Highlight, QColor(GOLD))
    palette.setColor(QPalette.HighlightedText, QColor(TEXT_DARK))
    app.setPalette(palette)

    icon_path = os.path.join(APP_DIR, "icon_256.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    guard = SingleInstance()
    if not guard.acquire():
        # Already running: raise that window instead of opening a second one
        # that would fight it for the dongle's single connection.
        shown = guard.notify_running()
        print("JURA Desktop Control is already running"
              + (" -- brought it to the front." if shown else "."))
        sys.exit(0)

    window = JuraApp()
    guard.on_show(window._tray_show)
    app.aboutToQuit.connect(guard.release)
    # --minimized (used by "Start at login"): come up in the tray, no window --
    # but only when a tray exists, otherwise the app would be unreachable.
    if "--minimized" not in sys.argv[1:]:
        window.show()
    elif not window._tray:
        wait_for_tray(window)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
