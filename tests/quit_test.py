"""Quitting disconnects on purpose: no reconnect on the way out (seen in the
log 2026-12-07 18:55). No hardware."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_app as J

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    with mock.patch.object(w._wifi, "connect_machine") as connect, \
         mock.patch.object(w._wifi, "disconnect_and_wait", lambda: w._on_disconnected()), \
         mock.patch.object(w._wifi, "shutdown"):
        w._tray_quit()
        check("quit does not reconnect", not connect.called and not w._lost_timer.isActive())
    w._quitting = False
    with mock.patch.object(w._wifi, "connect_machine") as connect:
        w._on_disconnected()
        check("a real drop still reconnects", connect.called)
