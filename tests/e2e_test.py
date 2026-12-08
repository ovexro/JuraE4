"""A whole session against a pretend machine, through the real network code and
the real window: power-on, warm-up, rinse, a drink, the dongle's session drops,
and a drink started on the machine itself. No hardware."""
import os, socket, sys, tempfile, threading, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
from PyQt5.QtTest import QTest
app = QApplication([])
import jura_wifi_v2 as W
PORT = 51997
W.DONGLE_PORT = PORT; W.BREW_COOLDOWN_SECONDS = 0; W.STATUS_POLL_INTERVAL = 0.3
import jura_app as J
J.DONGLE_PORT = PORT

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)
TG = "@tg:C032FF0A"
READY, HEATING, NO_WATER = "@TF:00040000810000", "@TF:00080000810000", "@TF:40000000810000"
TV = "@TV:3%s020101%s%sFFFFFFFF11FFFF11%02XFF"


class Machine:
    """What the machine would answer at the next status poll."""
    status = HEATING
    queue = []          # extra messages for the next polls
    handshake = []      # sent along while the session is being opened
    brews = 0
    conn = None
    asked = []          # every command received

    def say(self, c, *messages):
        for m in messages:
            c.sendall(W.encrypt(m))

    def answer(self, c, cmd):
        self.asked.append(cmd.split(":")[0] + ":" + cmd.split(":")[1] if cmd[:3] != "@HP" else "@HP")
        try:
            if cmd.startswith("@HP"):
                self.say(c, "@hp4")
            elif cmd == "@TS:01":
                extra, self.handshake = self.handshake, []
                self.say(c, *extra, "@ts")
            elif cmd == "@TG:C0":
                extra = self.queue.pop(0) if self.queue else ([self.status] if self.status else [])
                self.say(c, *extra, TG)
            elif cmd == "@TG:43":
                self.say(c, "@tg:43000100000001000004E60000")
            elif cmd.startswith("@TR:32"):
                self.say(c, "@tr:32,%s,0345FFFF000F02F6" % cmd[-2:])
            elif cmd.startswith("@TM:"):
                self.say(c, "@tm:13,1EF9" if cmd.endswith("13") else "@tm:02,0110")
            elif cmd.startswith("@TP:"):
                self.brews += 1
                self.say(c, "@tp", "@TB")
                for stage, pct in (("9", 0), ("C", 0), ("C", 30), ("C", 70), ("C", 100)):
                    time.sleep(0.25)
                    self.say(c, TV % (stage, "00", "09", pct))
                self.say(c, "@TV:3E02")
        except OSError:
            pass

    def serve(self):
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", PORT)); s.listen(4)
        while True:
            c, _ = s.accept()
            threading.Thread(target=self.handle, args=(c,), daemon=True).start()

    def handle(self, c):
        self.conn = c
        buf = b""
        while True:
            try:
                data = c.recv(4096)
            except OSError:
                return
            if not data:
                return
            buf += data
            while b"\r\n" in buf:
                i = buf.index(b"\r\n"); raw, buf = buf[:i + 2], buf[i + 2:]
                threading.Thread(target=self.answer, args=(c, W.decrypt(raw).strip()), daemon=True).start()


machine = Machine()
threading.Thread(target=machine.serve, daemon=True).start()
time.sleep(0.2)

with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
connect = w._wifi.connect_machine
w._wifi.connect_machine = lambda ip, port=PORT: connect(ip, PORT)    # also reconnects
w.show()
d = w._dashboard
history = []                     # every status bar the user saw
real = d.update_alerts
d.update_alerts = lambda a: (history.append([n for _, n, _ in a]), real(a))

def bar():
    return history[-1] if history else []

def until(condition, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QTest.qWait(20)
        if condition():
            return True
    return False

enabled = lambda: all(c._brew_btn.isEnabled() for c in d._cards)

# 1. power-on: heating, then the rinse with its counter, no status repeated
w._wifi.connect_machine("127.0.0.1", PORT)
check("connects, shows heating", until(lambda: "Heating up" in bar()), bar())
machine.status = None
machine.queue = [["@TV:23228F%02X0F" % n] for n in (0, 2, 7, 10, 13)]
check("rinse: progress bar up", until(lambda: not d._progress.isHidden()))
check("rinse: footer says so", until(lambda: "Rinsing" in bar()), bar())
check("never 'ready' during warm-up and rinse", not any("Coffee ready" in h for h in history))

# 2. rinse done: the dongle says goodbye with the final state, then reconnect
history.clear()
machine.status = READY
machine.queue = [["@TV:23228F0F0F", "@TS", READY]]
t0 = time.monotonic()
check("session drop is noticed", until(lambda: ["Reconnecting..."] in history), history)
check("back to ready right after reconnecting",
      until(lambda: bar() and "Coffee ready" in bar()), "%.1f s, %s" % (time.monotonic() - t0, bar()))
check("progress bar gone", d._progress.isHidden())

# 3. one drink from the app
history.clear()
d.begin_brew_request(0x02)
w._on_brew(0x02, 1, 45, 5, 1)
machine.status = None
check("footer follows the drink", until(lambda: ["Finishing"] == bar()[:1]), history)
seen = [h[0] for h in history if h]
order = [x for i, x in enumerate(seen) if i == 0 or seen[i - 1] != x]
check("Preparing, Grinding, Preparing, Pouring, Finishing",
      order == ["Preparing", "Grinding", "Preparing", "Pouring", "Finishing"], order)
check("no 'ready' while it pours", not any("Coffee ready" in h for h in history))
check("buttons locked while finishing", not enabled())

# 4. the app only listens; the machine finishes: goodbye + "fill water"
before = len(machine.asked)
QTest.qWait(1500)
machine.say(machine.conn, "@TV:3E02", "@TV:3E02")
QTest.qWait(1000)
check("nothing is asked while it finishes", machine.asked[before:] == [], machine.asked[before:])
check("still finishing", not enabled())
machine.status = NO_WATER
machine.say(machine.conn, "@TS", NO_WATER)
check("buttons free as soon as it ends", until(enabled, 8))
check("'Fill water' shown after reconnecting", until(lambda: "Fill water" in bar() and w._wifi.is_connected), bar())
with mock.patch.object(w._wifi, "brew") as brew:
    w._on_brew(0x02, 1, 45, 5, 1)
    check("and brewing is refused", not brew.called)
check("exactly one drink was ordered", machine.brews == 1, machine.brews)

# 5. refilled
machine.status = READY
check("refilled: ready again", until(lambda: "Coffee ready" in bar()), bar())

# 6. a status sent while the session is still being opened is not lost
history.clear()
machine.handshake = [HEATING]
machine.status = None
machine.queue = [["@TS"]]
check("status from the handshake is used", until(lambda: any("Heating up" in h for h in history)), history)
machine.status = READY
until(lambda: "Coffee ready" in bar())

# 7. a goodbye that arrives while the counters are being read
history.clear()
w._wifi._held = ["@TS"]
check("goodbye during another exchange is acted on", until(lambda: ["Reconnecting..."] in history), history)
until(lambda: "Coffee ready" in bar())

# 8. a drink started on the machine's own buttons
history.clear()
machine.status = None
machine.queue = [[TV % ("C", "03", "09", 30)], [TV % ("C", "06", "09", 70)]]
check("machine's own buttons: pouring shown", until(lambda: "Pouring" in bar()), bar())
check("... not 'ready'", "Coffee ready" not in bar(), bar())
machine.status = READY
check("and ready afterwards", until(lambda: "Coffee ready" in bar() and d._progress.isHidden()), bar())
w._user_disconnect = w._offline_by_user = True
w._wifi.disconnect_and_wait() if hasattr(w._wifi, "disconnect_and_wait") else w._wifi.disconnect_machine()
