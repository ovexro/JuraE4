"""Fixes from the 2026-12-07 review."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_app as J

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

with mock.patch.object(J.JuraApp, "_auto_connect"), mock.patch.object(J.QTimer, "singleShot") as later:
    w = J.JuraApp(); w._wifi._auth_hash = "k"
    w._stack.setCurrentWidget(w._conn_screen)
    connects = lambda: sum(1 for c in later.call_args_list if c[0][0] == 3000)
    w._on_machine_state(True)
    check("already on at first look: no extra connect", connects() == 0)
    w._on_machine_state(False); w._on_machine_state(True)
    check("switched on later: connects", connects() == 1)
    w._offline_by_user = True; w._on_machine_state(False); w._on_machine_state(True)
    check("after Disconnect: stays offline", connects() == 1)

    w._reconnecting = True; w._conn_screen.change_key_btn.click()
    check("change key opens setup, stops reconnecting",
          w._stack.currentWidget() is w._setup_screen and not w._reconnecting
          and not w._setup_screen.cancel_btn.isHidden())
    w._setup_screen.cancel_btn.click()
    check("cancel returns", w._stack.currentWidget() is w._conn_screen)

    w._stats_screen.show_loading(); w._stats_screen.update_statistics(J.MachineStatistics())
    check("empty read is reported", "Could not read" in w._stats_screen._status_label.text()
          and w._stats_screen._refresh_btn.isEnabled())

    w._tray = mock.Mock()
    from PyQt5.QtGui import QCloseEvent
    w.closeEvent(QCloseEvent()); w.closeEvent(QCloseEvent())
    check("background balloon only once", w._tray.showMessage.call_count == 1)
