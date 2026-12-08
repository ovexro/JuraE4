"""One drink from order to done, as logged on the real machine. No hardware."""
import os, sys, tempfile, time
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
CLEARING = [(-3, "Finishing", "info")]
ORDER = (0x03, 1, 160, 5, 1)

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
w.show()
w._wifi._connected = True
w._on_status(READY)
d = w._dashboard
card = next(c for c in d._cards if c._product.code == 0x03)
anim = card._brew_anim
enabled = lambda: [c._brew_btn.isEnabled() for c in d._cards]

d.begin_brew_request(0x03)
w._on_brew_started()
w._on_brew_progress(0, 0x39)
QTest.qWait(100)
def footer():
    return [getattr(p, "_text", None) or p.findChild(J.QLabel).text()
            for p in d.findChildren(J.AlertPill) if not p.isHidden()]
check("footer repeats neither the stage nor Coffee ready", footer() == [], footer())
check("grinding stage, nothing poured", anim._stage == anim.GRINDING and anim._progress == 0)
w._on_brew_progress(0, 0x3C)
QTest.qWait(300)
check("preparing: the cup does not run ahead", anim._progress == 0, anim._progress)
w._on_brew_progress(10, 0x3C)
QTest.qWait(1000)
w._on_brew_progress(20, 0x3C)
QTest.qWait(1500)
check("footer does not repeat Pouring", footer() == [], footer())
check("keeps pouring between reports", anim._progress > 0.22, anim._progress)
QTest.qWait(2500)
check("but never more than one step ahead", anim._progress <= 0.2901, anim._progress)

with mock.patch.object(w, "_window_in_use", return_value=True):
    w._on_brew_progress(100, 0x3C)
QTest.qWait(3500)
check("after 100 %: buttons wait", enabled() == [False] * 3 and w._finishing, enabled())
check("and fill while they wait", all(c._brew_btn.filling for c in d._cards))
with mock.patch.object(w._wifi, "brew") as brew:
    w._on_brew(*ORDER)
    check("an order now is refused, not lost", not brew.called)
w._on_status(READY)
check("first poll without the marker keeps waiting", w._finishing)
w._on_status(CLEARING); w._on_status(CLEARING)
check("machine still clearing up", w._finishing and enabled() == [False] * 3)
w._on_status(READY)
check("done when the machine says so", not w._finishing and enabled() == [True] * 3, enabled())
check("the fill is gone", not any(c._brew_btn.filling for c in d._cards))

w._start_finishing()
w._wifi._connected = False
with mock.patch.object(w, "_try_reconnect"):
    w._on_disconnected()
w._wifi._connected = True
w._on_connected("JURA E4"); w._on_status(READY)
check("the session drop after a drink ends it too", not w._finishing and enabled() == [True] * 3)

w.FINISH_MAX_MS = 60
w._start_finishing(); QTest.qWait(150)
check("never stays locked", not w._finishing and enabled() == [True] * 3)
