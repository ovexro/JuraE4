"""The dongle drops the session right as the machine gets ready: a drink
confirmed in those seconds must be brewed once, not lost. No hardware."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest
app = QApplication([])
import jura_app as J

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)
READY = [(13, "Coffee ready", "success")]
ORDER = (0x03, 1, 160, 5, 1)

def pills(w):
    return [getattr(p, "_text", None) or p.findChild(J.QLabel).text()
            for p in w._dashboard.findChildren(J.AlertPill) if not p.isHidden()]

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
w.show()

def drop():
    w._wifi._connected = True
    w._on_status(READY)
    w._wifi._connected = False
    with mock.patch.object(w, "_try_reconnect"):
        w._on_disconnected()
    app.processEvents(); QTest.qWait(20)

def back(alerts=READY):
    w._wifi._connected = True
    w._on_connected("JURA E4")
    w._on_status(alerts)
    QTest.qWait(30)

with mock.patch.object(w._wifi, "brew") as brew:
    drop()
    check("link down: 'Coffee ready' is gone", pills(w) == ["Reconnecting"], pills(w))
    w._on_brew(*ORDER)
    check("confirmed while reconnecting: held, not sent", not brew.called and w._queued_brew == ORDER)
    back()
    check("sent once after reconnect", brew.call_count == 1 and brew.call_args[0] == ORDER)
    w._on_status(READY); QTest.qWait(30)
    check("later statuses do not repeat it", brew.call_count == 1)

    brew.reset_mock(); drop(); w._on_brew(*ORDER); back([(1, "Fill water", "warning")])
    check("water ran out meanwhile: refused", not brew.called and w._queued_brew is None)

    brew.reset_mock(); w.BREW_WAIT_MS = 50; drop(); w._on_brew(*ORDER); QTest.qWait(120)
    back()
    check("link back too late: nothing brewed", not brew.called)

    w.BREW_WAIT_MS = 15000; drop(); w._on_brew(*ORDER)
    with mock.patch.object(w._wifi, "disconnect_machine"):
        w._on_disconnect()
    back()
    check("Disconnect cancels the waiting drink", not brew.called)

from unittest import mock
class Found:
    def __init__(s, ip): s.ip = ip
with mock.patch.object(J.JuraApp, "_auto_connect"):
    a = J.JuraApp()
    a._settings.set("dongle_ip", "10.0.0.5")
    a._reconnecting = True
    def look(answers):
        with mock.patch.object(a._net, "run", side_effect=lambda f, cb: cb(answers, None)):
            a._look_for_moved_dongle()
        return a._settings.get("dongle_ip")
    check("nothing answers: address kept", look([]) == "10.0.0.5")
    check("two dongles answer: address kept", look([Found("10.0.0.7"), Found("10.0.0.8")]) == "10.0.0.5")
    check("dongle moved: new address used", look([Found("10.0.0.9")]) == "10.0.0.9" and a._reconnect_timer.isActive())
    a._reconnect_timer.stop(); a._reconnecting = False
    with mock.patch.object(a, "_look_for_moved_dongle") as search:
        a._reconnecting = True
        for _ in range(14):
            a._on_connect_failed("x")
        check("searched on the 3rd retry, then every 10th", search.call_count == 2, search.call_count)
    a._reconnect_timer.stop()
