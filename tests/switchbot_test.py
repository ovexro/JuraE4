"""Optional SwitchBot power control, and the late-tray fallback. No hardware."""
import asyncio, os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_app as J, switchbot_ble, switchbot_power as P

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

def run(turn_on, pings, found=(), says=(None,)):
    power = P.BotPower(lambda host: list(found))
    async def go():
        with mock.patch.object(P, "ping", side_effect=pings), \
             mock.patch.object(P, "POLL_SECONDS", 0), \
             mock.patch.object(switchbot_ble, "send", mock.AsyncMock()) as send:
            seq = list(says)
            probe = lambda: seq.pop(0) if len(seq) > 1 else seq[0]
            outcome, _ = await power.run_switch("AA", "", "h", turn_on, probe)
        return outcome, send.await_count
    return asyncio.run(go())

check("unreachable, on: presses once, waits for the dongle", run(True, [False, False, True]) == ("turned_on", 1))
check("reachable but no status: never presses blind", run(True, [True]) == ("unknown", 0)
      and run(False, [True]) == ("unknown", 0))
check("no ping but discovery answers: no press", run(True, [False], ["dongle"]) == ("unknown", 0))
check("machine says on: no press for 'on'", run(True, [], says=[True]) == ("already_on", 0))
check("machine says standby: no press for 'off'", run(False, [], says=[False]) == ("already_off", 0))
check("standby (dongle alive): turn on presses", run(True, [], says=[False, False, False, True]) == ("turned_on", 1))
check("off confirmed by standby while dongle stays", run(False, [], says=[True, True, True, False]) == ("turned_off", 1))
check("off confirmed by the dongle vanishing", run(False, [False], says=[True, True, None]) == ("turned_off", 1))
check("no ping tool: never presses", run(True, [None]) == ("error", 0))
check("no state change: reported", run(True, [False] * 100) == ("no_response", 1))

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    check("without a Bot nothing is shown",
          w._conn_screen.power_btn.isHidden() and w._dashboard.power_btn.isHidden())
    w._settings.set("switchbot_address", "AA"); w._refresh_power()
    check("with a Bot, offline: turn on",
          not w._conn_screen.power_btn.isHidden() and w._dashboard.power_btn.text() == "Turn on (SwitchBot)")
    w._refresh_power(True)
    check("connected: turn off", w._dashboard.power_btn.text() == "Turn off (SwitchBot)")
    with mock.patch.object(w._power, "switch") as switch, \
         mock.patch.object(J, "tell"):
        w._settings.set("dongle_ip", None); w._on_power()
        check("unknown dongle address: no press", not switch.called)
        w._settings.set("dongle_ip", "h"); w._on_power()
        check("known address: asks to turn on", switch.call_args[0][3] is True)
    w._switched_off, w._reconnecting, w._lost_notified = True, True, False
    w._on_lost_timeout()
    check("no 'lost connection' after turning off on purpose", not w._lost_notified)

    class Tray:
        tip = ""
        def setToolTip(s, t): s.tip = t
    class Line:
        def setText(s, t): s.text = t
    w._tray, w._tray_status, w._tray_power = Tray(), Line(), None
    w._tray_espresso = w._tray_coffee = w._tray_hotwater = mock.Mock()
    w._on_machine_state(False)
    check("hover: machine OFF", w._tray.tip == "JURA E4\nMachine: not answering (probably off)", w._tray.tip)
    w._on_machine_state(True)
    check("hover: reachable, not connected", "not connected" in w._tray.tip)
    w._wifi._connected = True
    w._on_status([(47, "Standby", "info")])
    check("standby: OFF, button turns on, brew blocked",
          "OFF (standby)" in w._tray.tip and w._dashboard.power_btn.text() == "Turn on (SwitchBot)"
          and w._brew_blockers(0x02) == ["Machine is off"], w._tray.tip)
    w._on_status([(13, "Coffee ready", "success")]); w._wifi._connected = False
    w._last_alerts = [(1, "Fill water", "warning")]; w._update_tooltip(True)
    check("hover: connected, with alerts", w._tray.tip.endswith("ON (connected)\nFill water"), w._tray.tip)

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    w._settings.set("switchbot_address", "AA"); w._settings.set("dongle_ip", "h")
    w._wifi._connected, w._status_on = True, None
    w._refresh_power()
    check("connected, no status yet: power button waits", not w._dashboard.power_btn.isEnabled())
    with mock.patch.object(w, "_on_power") as press:
        w._on_morning()
        check("coffee button before the first status: waits, asks nothing",
              w._morning and not press.called)
    w._on_status([(13, "Coffee ready", "success")])
    check("first status: power button usable", w._dashboard.power_btn.isEnabled())
    w._end_morning()
    for language_text in ("Aparat oprit", "Inaccesibil (încercarea 12)"):
        w._dashboard.set_machine_info("JURA E4 — WiFi V2 (192.168.100.105)")
        w._dashboard._conn_label.setText(language_text)
        w._dashboard.power_btn.setText("Pornește (SwitchBot)")
        w._stack.setCurrentWidget(w._dashboard)
        w.resize(1060, 740); w.show(); app.processEvents()
        label = w._dashboard._machine_label
        check("header address not cut: " + language_text,
              label.width() >= label.sizeHint().width(), f"{label.width()}/{label.sizeHint().width()}")
        w.hide()

with mock.patch.object(J.JuraApp, "_auto_connect"):
    for status, expected, name in (
            ((47, "Standby", "info"), False, "dongle gone after standby: no 'lost connection'"),
            ((13, "Coffee ready", "success"), True, "dongle gone while on: still announced")):
        w = J.JuraApp()
        w._wifi._connected = True
        w._on_status([status])
        w._wifi._connected = False
        with mock.patch.object(w, "_try_reconnect"), mock.patch.object(w, "_notify") as note:
            w._on_disconnected()
            w._on_lost_timeout()
            check(name, note.called == expected)

class Late:
    def __init__(s, appear): s.n, s.appear, s._tray, s.shown = 0, appear, None, False
    def _setup_tray(s):
        s.n += 1
        if s.n == s.appear: s._tray = True
    def show(s): s.shown = True

from PyQt5.QtCore import QEventLoop, QTimer
def spin(ms):
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec_()
a, b = Late(3), Late(99)
J.wait_for_tray(a, tries=5, delay_ms=5); J.wait_for_tray(b, tries=5, delay_ms=5); spin(300)
check("late tray is picked up, window stays hidden", a._tray and not a.shown)
check("no tray at all: window shown", b.shown and b.n == 5)

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
    w._wifi._connected = True
    def buttons():
        return [c._brew_btn.isEnabled() for c in w._dashboard._cards]
    ready, standby = [(13, "Coffee ready", "success")], [(47, "Standby", "info")]
    w._on_status(ready); check("ready: BREW buttons active", buttons() == [True] * 3)
    w._on_status(standby); check("standby: BREW buttons inactive", buttons() == [False] * 3)
    w._on_status([(-2, "Rinsing", "info")]); check("rinsing: BREW buttons inactive", buttons() == [False] * 3)
    w._dashboard.set_finishing(True); w._dashboard.set_finishing(False)
    check("end of a drink does not unlock a busy machine", buttons() == [False] * 3)
    w._on_status(ready); check("ready again: active", buttons() == [True] * 3)
    with mock.patch.object(w, "_try_reconnect"):
        w._on_status(standby); w._wifi._connected = False; w._on_disconnected()
        check("dongle gone after switch-off: still inactive", buttons() == [False] * 3)
        w._wifi._connected = True; w._on_status(ready)
        w._switched_off = False; w._wifi._connected = False; w._on_disconnected()
        check("short drop while on: active, the order is held", buttons() == [True] * 3)
