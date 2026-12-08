"""Hot water is poured through a tap the user opens by hand. Messages as logged
on the real machine, 2026-12-07 18:39-18:42. No hardware."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_app as J, jura_wifi_v2 as W

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

m = W.WiFiV2Manager()
steps, progress = [], []
m.brew_step.connect(steps.append); m.brew_progress.connect(lambda p, s: progress.append(p))
check("'open the tap' is not the end", not any(m._process_brew_push("@TV:0D0D") for _ in range(5)))
check("the instruction is sent once", steps == ["Open the tap"] and progress == [], steps)
check("pouring is followed", not m._process_brew_push("@TV:410DFFFF060CFFFFFFFF11FFFFFF32FF") and progress == [50], progress)
check("100% ends it", m._process_brew_push("@TV:410DFFFF0C0CFFFFFFFF11FFFFFF64FF"))
check("'close the tap' also ends it", m._process_brew_push("@TV:0C0D"))
check("coffee end unchanged", m._process_brew_push("@TV:3E02"))
del progress[:]
check("coffee at 100% is still dripping",
      not m._process_brew_push("@TV:3C0302023030FFFFFFFF11FFFF1164FF") and progress == [99], progress)

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    w._wifi._connected = True
    w._dashboard.begin_brew_request(0x0D); w._dashboard.on_brew_started()
    w._brew_name = "Hot Water"
    with mock.patch.object(w, "_notify") as note, mock.patch.object(w, "_window_in_use", return_value=False):
        w._on_brew_step("Open the tap")
        card = next(c for c in w._dashboard._cards if c._product.code == 0x0D)
        check("card asks to open the tap", card._brew_anim._instruction == "Open the tap")
        check("notified when the window is not in front", note.call_args[0][1] == "Open the tap")
        w._on_brew_progress(50, 0x41)
        check("pouring replaces the instruction", card._brew_anim._instruction == "")
        w._on_brew_progress(100, 0x41)
        check("ready: says to close the tap", note.call_args[0][1] == "Close the tap", note.call_args[0])
    volume = []
    w._wifi.brew_volume.connect(volume.append)
    w._wifi._process_brew_push("@TV:410DFFFF060CFFFFFFFF11FFFFFF32FF")
    check("the millilitres are the machine's own count",
          volume == [30] and card._brew_anim._poured_ml == 30, volume)
    w._end_finishing()
    for bit in (3, 8, 30, 40):
        w._on_status([(bit, "x", "warning")])
        check("alert %d blocks a coffee" % bit, w._brew_blockers(0x02) == ["x"])
    w._on_status([(-5, "Please wait", "info")])
    check("state unknown: no 'Coffee ready', orders wait",
          w._brew_blockers(0x02) == ["wait until it finishes"])
