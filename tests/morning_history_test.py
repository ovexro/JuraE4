"""Morning coffee flow and the usage history. No hardware."""
import datetime, os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_app as J, jura_history as H

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)
A = lambda *bits: [(b, J.__dict__.get("x", "n%d" % b), "info") for b in bits]

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    w._settings.set("switchbot_address", "AA"); w._settings.set("dongle_ip", "h")
    with mock.patch.object(w._power, "switch", side_effect=lambda *a: setattr(w._power, "busy", True) or True) as switch:
        w._on_morning()
        check("machine off: powers on and waits", switch.call_count == 1 and switch.call_args[0][3] is True and w._morning)
    w._power.busy = False
    with mock.patch.object(w, "_offer_morning_cup") as offer, mock.patch.object(w, "_notify") as note:
        w._check_morning(A(47)); w._check_morning(A(12))
        check("standby / heating: not ready", not offer.called and w._morning)
        w._check_morning(A(13, 1)); w._check_morning(A(13, 1))
        check("no water: told once, keeps waiting", note.call_count == 1 and not offer.called and w._morning)
        w._check_morning(A(13))
        check("ready: asks for the cup once", offer.call_count == 1 and not w._morning)
        w._check_morning(A(13))
        check("later statuses do nothing", offer.call_count == 1)
    w._wifi._connected = True; w._status_on = True; w._last_alerts = []
    for code, brews in ((0, 0), (0x02, 1)):
        with mock.patch.object(J.Dialog, "exec_", return_value=code), \
             mock.patch.object(w, "_on_brew") as brew, mock.patch.object(w, "_tray_show"):
            w._offer_morning_cup()
        check("choice %s -> %d brew" % (code, brews), brew.call_count == brews)
    w._power.busy = False; w._morning = True; w._morning_pressed = False
    with mock.patch.object(w, "_on_power") as press:
        w._check_morning(A(47)); w._check_morning(A(47))
    check("found in standby after connecting: pressed exactly once", press.call_count == 1)
    w._end_morning()
    with mock.patch.object(w, "_offer_morning_cup"):
        w._status_on = False; w._power.busy = True
        w._on_morning(); w._on_morning()
        check("second click cancels", not w._morning and not w._morning_timer.isActive())

day = datetime.date(2026, 12, 1)
S = lambda total, desc=-1: J.MachineStatistics(total_products=total, descaling_pct=desc, cleaning_pct=10)
H.record(J.MachineStatistics()); check("failed read is not stored", H.load() == {})
H.record(S(100, 10), day); H.record(S(103, 10), day)
H.record(S(110, 20), day + datetime.timedelta(days=2))
data = H.load()
cups = dict(H.cups_per_day(data, 3, day + datetime.timedelta(days=2)))
check("a day that was not read is not a zero", list(cups.values())[1] is None, cups)
check("a gap's drinks are not put on the next day",
      H.cups_without_day(data, 3, day + datetime.timedelta(days=2)) == 7 and list(cups.values())[2] == 0, cups)
next_day = {"2026-01-01": {"first": 1, "total": 5}, "2026-01-02": {"first": 8, "total": 9}}
check("read on consecutive days: counted from yesterday",
      H.cups_per_day(next_day, 1, datetime.date(2026, 1, 2))[0][1] == 4)
check("estimate: 10 points per 7 drinks", H.cups_until_service(data, "descaling") == 56)
check("flat wear: no estimate", H.cups_until_service(data, "cleaning") is None)
H.record(S(120, 0), day + datetime.timedelta(days=3))
check("after a service: starts over", H.cups_until_service(H.load(), "descaling") is None)
w._stats_screen.show_history()
check("screen shows the history", "last 7 days" in w._stats_screen._history_label.text())
