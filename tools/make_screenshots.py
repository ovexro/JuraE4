#!/usr/bin/env python3
"""Render the README screenshots straight from the app's own widgets.

Offscreen, with fixed sample data: no coffee machine, no network, no desktop
clutter, and nothing from your own settings. Re-run after any design change:

    python3 tools/make_screenshots.py            # writes docs/screenshots/*.png
"""
import datetime
import os
import site
import subprocess
import sys
import tempfile
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "docs", "screenshots")
LANG = sys.argv[1] if len(sys.argv) > 1 else "en"

USER_BASE = site.getuserbase()           # packages stay findable after HOME moves

# a throw-away home, so real settings and history are never read or written
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
os.environ["LC_ALL"] = os.environ["LANG"] = "ro_RO.UTF-8" if LANG == "ro" else "en_US.UTF-8"
os.environ["LANGUAGE"] = LANG
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"                      # crisp on high-DPI screens
sys.path.insert(0, ROOT)

from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPalette, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
app = QApplication([])
app.setStyle("Fusion")
import jura_app as J
import jura_history
import jura_info
from jura_wifi_v2 import MachineStatistics

pal = QPalette()
for role, col in ((QPalette.Window, J.BG), (QPalette.WindowText, J.TEXT), (QPalette.Base, J.BG_ELEVATED),
                  (QPalette.AlternateBase, J.BG_CARD), (QPalette.Text, J.TEXT), (QPalette.Button, J.BG_CARD),
                  (QPalette.ButtonText, J.TEXT), (QPalette.Highlight, J.GOLD), (QPalette.HighlightedText, J.TEXT_DARK)):
    pal.setColor(role, QColor(col))
app.setPalette(pal)

# the same picture whenever it is rendered: a Monday morning
MORNING = datetime.datetime(2026, 12, 7, 7, 42)
_clock, _coffee = jura_info.clock_text, jura_info.coffee_name
jura_info.clock_text = lambda now=None: _clock(MORNING)
jura_info.coffee_name = lambda hour: _coffee(MORNING.hour)
J.APP_DIR = "/opt/jura-desktop"                          # the .deb layout, in the setup guide

with mock.patch.object(J.JuraApp, "_auto_connect"), mock.patch.object(J.JuraApp, "_fetch_weather"):
    window = J.JuraApp()
window._settings.set("switchbot_address", "AA:BB:CC:DD:EE:FF")
window._settings.set("weather_place", {"name": "Zürich", "lat": 47.4, "lon": 8.5})
window._weather = (4, 2)
window._weather_at = float("inf")
window._show_weather()
window._tick_clock()


def rounded(pixmap, radius=14):
    ratio = pixmap.devicePixelRatio()
    result = QPixmap(pixmap.size())
    result.setDevicePixelRatio(ratio)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, pixmap.width() / ratio, pixmap.height() / ratio), radius, radius)
    painter.setClipPath(clip)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()
    return result


def write(pixmap, name):
    os.makedirs(OUT, exist_ok=True)
    pixmap.save(os.path.join(OUT, name))
    print("wrote", "docs/screenshots/" + name)


def save(screen, name, size=(1060, 740), wait=300):
    window._stack.setCurrentWidget(screen)
    window.resize(*size)
    window.show()
    QTest.qWait(wait)
    write(rounded(window.grab()), name)


def dashboard(alerts=((13, "Coffee ready", "success"), (36, "Energy save", "info"))):
    window._wifi._connected = True
    window._status_on = True
    window._dashboard.set_connected()
    window._dashboard.set_machine_info("JURA E4 — WiFi V2 (192.168.1.50)")
    window._refresh_power(True)
    window._dashboard.update_alerts(list(alerts))
    return window._dashboard


if LANG == "ro":
    save(dashboard(), "dashboard-ro.png")
    sys.exit(0)

save(dashboard(), "dashboard.png")

d = dashboard()                      # mid-brew: Espresso animating, the other cards locked
d.begin_brew_request(0x02)
d.on_brew_started()
d.on_brew_progress(60, 60)
QTest.qWait(1800)                    # let the fill animation ease toward 60 %
save(d, "brewing.png", wait=200)


def grab_dialog(dialog):
    dialog.show()
    QTest.qWait(300)
    write(dialog.grab(), "ready.png")
    dialog.hide()
    return 0


with mock.patch.object(J.Dialog, "exec_", grab_dialog), mock.patch.object(window, "_tray_show"):
    window._offer_morning_cup()

today = datetime.date.today()
cups = (3, 4, 2, 5, 3, 1, 2, 4, 3, 5, 4, 3, 6, 2)
total = 1240
for index, made in enumerate(cups):
    reading = MachineStatistics(total_products=total + made, descaling_pct=30 + index,
                                cleaning_pct=44 + index)
    day = today - datetime.timedelta(days=len(cups) - 1 - index)
    jura_history.record(MachineStatistics(total_products=total, descaling_pct=30 + index,
                                          cleaning_pct=44 + index), day)
    jura_history.record(reading, day)
    total += made
window._on_statistics_ready(MachineStatistics(
    total_products=total, espresso_count=778, coffee_count=total - 778 - 63, hotwater_count=63,
    cleaning_pct=57, descaling_pct=43, cleaning_count=7, descaling_count=3))
save(window._stats_screen, "statistics.png", size=(1060, 1120))

window._wifi._connected = False
window._conn_screen.show_fallback(
    "No JURA machine found on the network.\nIs it switched on?", default_ip="192.168.1.50")
window._refresh_power(False)
save(window._conn_screen, "connect.png")

save(window._setup_screen, "setup.png", size=(1060, 1190), wait=400)

# the interface is chosen at start-up, so Romanian needs its own process
subprocess.run([sys.executable, os.path.abspath(__file__), "ro"], check=True,
               env=dict(os.environ, PYTHONUSERBASE=USER_BASE))
