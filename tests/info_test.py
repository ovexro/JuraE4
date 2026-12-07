"""Clock, coffee names and opt-in weather (no network used)."""
import datetime, os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_app as J, jura_info as N

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

names = {h: N.coffee_name(h) for h in (4, 5, 10, 11, 14, 18, 22)}
check("names follow the hour", list(names.values()) == [
    "Night coffee", "Morning coffee", "Morning coffee", "Noon coffee",
    "Afternoon coffee", "Evening coffee", "Night coffee"], names)
check("clock text", N.clock_text(datetime.datetime(2026, 12, 7, 9, 5)) == "09:05  ·  Mon, 7 Dec")
with mock.patch.object(N.urllib.request, "urlopen") as net, mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    check("no city: nothing is sent", not net.called and w._dashboard.weather_btn.text() == "Add weather…")
    with mock.patch.object(w._net, "run", side_effect=lambda f, cb: cb((-2, 3), None)):
        w._set_place({"name": "Testville", "lat": 1.0, "lon": 2.0})
    check("weather shown", w._conn_screen.weather_btn.text() == "☁ -2°C Cloudy · Testville",
          w._conn_screen.weather_btn.text())
    with mock.patch.object(w._net, "run", side_effect=lambda f, cb: cb(None, OSError("x"))):
        w._fetch_weather()
    check("failure drops the stale reading", w._dashboard.weather_btn.text() == "Weather unavailable")
    check("failure: retried in a minute, not in half an hour",
          w._weather_retry.isActive() and w._weather_retry.interval() == J.WEATHER_RETRY_MS)
    with mock.patch.object(w._net, "run", side_effect=lambda f, cb: cb((4, 0), None)):
        w._fetch_weather()
    check("success: no more retries", not w._weather_retry.isActive())
    w._set_place(None)
    check("removed", w._dashboard.weather_btn.text() == "Add weather…")
