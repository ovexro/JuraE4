"""Replays the polls logged during a real power-on: while the machine rinses
the app must show progress, not "Coffee ready". No hardware."""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtCore import QCoreApplication
app = QCoreApplication([])
import jura_wifi_v2 as V

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)
TG = "@tg:C032FF0A"

def replay(polls):
    wifi = V.WiFiV2Manager()
    wifi._connected = True
    seen, bars, queue = [], [], list(polls)
    def answer(*a, **k):
        if not queue:
            wifi._connected = False
            raise OSError("end of replay")
        return queue.pop(0)
    wifi.status_update.connect(lambda a: seen.append({bit for bit, _, _ in a}))
    wifi.machine_progress.connect(lambda w, p: bars.append((w, p)))
    with mock.patch.object(wifi, "_send_recv", answer), mock.patch.object(wifi, "_do_disconnect"), \
         mock.patch.object(wifi._stop_event, "wait"):
        wifi._status_loop()
    return seen, bars

seen, bars = replay([
    [TG],                                                # just connected
    ["@TF:00080000810000", "@TB", "@TV:23228F000F", TG], # heating, rinse starts
    ["@TV:23228F070F", TG],
    ["@TV:23228F0D0F", TG],
    ["@TF:00040000810000", TG],                          # done
])
check("nothing is claimed on the first poll without a status", len(seen) == 4, len(seen))
early, _ = replay([[TG]] * (V.FIRST_STATUS_POLLS - 1))
check("nor for the first few seconds", early == [], early)
check("never 'ready' while rinsing", all(13 not in s and -2 in s for s in seen[:3]), seen)
check("progress follows the machine's counter", [p for _, p in bars[:3]] == [0, 46, 86], bars)
check("ready only once it says so, bar gone", 13 in seen[3] and bars[-1] == ("", -1))
seen, _ = replay([[TG]] * V.FIRST_STATUS_POLLS)
check("silent for a few seconds: 'please wait', not 'ready'", seen == [{-5}], seen)
seen, _ = replay([[TG]] * V.UNKNOWN_STATE_POLLS)
check("a machine that never sends @TF is 'unknown', never 'ready'", seen[-1] == {-8}, seen[-1])

wifi = V.WiFiV2Manager()
check("quick polls while finishing or just after a drink",
      wifi._poll_wait(100, True) == 1 and wifi._poll_wait(100, False) == V.STATUS_POLL_INTERVAL)
wifi._last_brew_end = 90
check("... for half a minute", wifi._poll_wait(100, False) == 1 and wifi._poll_wait(200, False) == V.STATUS_POLL_INTERVAL)

seen, _ = replay([["@TF:00040000810000", TG], ["@TV:3E02", TG], [TG], ["@TF:00040000810000", TG]])
check("'finishing' holds between quick polls, ends with a new status",
      [(-3 in s) for s in seen] == [False, True, True, False], seen)

# the state sent along with the dongle's goodbye is shown right after reconnecting
keep = V.WiFiV2Manager._status_loop
def carried_loop(self):
    self._tf_at_drop = ([(1, "Fill water", "warning")], V.time.monotonic())
    keep(self)
with mock.patch.object(V.WiFiV2Manager, "_status_loop", carried_loop):
    seen, _ = replay([[TG]])
check("state carried over the reconnect", seen == [{1}], seen)
