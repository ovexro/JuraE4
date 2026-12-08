"""No network is not "machine off"; old weather is not shown as current."""
import os, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import switchbot_power as P
import jura_app as J

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

for code, want in ((0, True), (1, False), (2, None)):
    with mock.patch.object(P.subprocess, "run", return_value=mock.Mock(returncode=code)):
        check("ping exit %d" % code, P.ping("192.0.2.1") is want)

new, _ = J.new_alert_notifications([(8, "Fill system", "info"), (30, "Machine error", "error")], set())
check("fill system and machine error are announced", len(new) == 2, new)

with mock.patch.object(J.JuraApp, "_auto_connect"), mock.patch.object(J.JuraApp, "_fetch_weather") as fetch:
    w = J.JuraApp()
    fetch.reset_mock()
    w._weather, w._weather_at = (4, 2), time.time()
    w._tick_clock()
    check("fresh weather stays", w._weather == (4, 2) and not fetch.called)
    w._weather_at -= J.WEATHER_STALE_S + 1
    w._tick_clock()
    check("old weather is dropped and read again", w._weather is None and fetch.call_count == 1)
