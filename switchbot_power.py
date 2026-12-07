"""Optional: power the machine through a SwitchBot Bot mounted on its button.

The WiFi dongle only exists while the machine is on, so powering it up has to go
another way -- here over Bluetooth to the Bot. The button is a TOGGLE: every
press is preceded by a check of the real state.
"""
import asyncio
import logging
import subprocess
import threading

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

logger = logging.getLogger(__name__)

POLL_SECONDS = 2
POLL_ROUNDS = 45          # ~90 s+: switching off includes a rinse


def ping(host):
    """True/False, or None when ping cannot be run at all."""
    if not host or host.startswith("-"):
        return None
    try:
        return subprocess.run(["ping", "-c", "2", "-i", "0.3", "-W", "1", host],
                              capture_output=True, timeout=8).returncode == 0
    except subprocess.TimeoutExpired:
        return False
    except OSError:
        return None


class BotPower(QObject):
    """Runs the Bluetooth work on its own thread; results come back as signals."""

    finished = pyqtSignal(str, str)      # outcome, detail
    scanned = pyqtSignal(list, str)      # [BotInfo], error
    state = pyqtSignal(bool)             # does the machine answer on the network?

    def __init__(self, discover, parent=None):
        super().__init__(parent)
        self._discover = discover        # host -> list of dongles that answered
        self._loop = None
        self.busy = False
        self.target_on = True

    def _submit(self, coroutine):
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
            threading.Thread(target=self._loop.run_forever, daemon=True).start()
        asyncio.run_coroutine_threadsafe(coroutine, self._loop)

    def switch(self, address, password, host, turn_on, probe=lambda: None):
        """`probe()` returns what the machine itself reports: True = on,
        False = off/standby, None = no live status."""
        if self.busy:
            return False
        self.busy, self.target_on = True, turn_on
        self._submit(self._switch(address, password, host, turn_on, probe))
        return True

    def check_state(self, host):
        async def check():
            is_on = await asyncio.get_running_loop().run_in_executor(None, ping, host)
            if is_on is not None:
                self.state.emit(is_on)

        self._submit(check())

    def scan(self):
        self._submit(self._scan())

    async def _scan(self):
        try:
            import switchbot_ble
            self.scanned.emit(await switchbot_ble.scan(8), "")
        except Exception as e:
            logger.warning("SwitchBot scan failed: %s", e)
            self.scanned.emit([], str(e) or type(e).__name__)

    async def _switch(self, address, password, host, turn_on, probe):
        try:
            outcome, detail = await self.run_switch(address, password, host, turn_on, probe)
        except Exception as e:
            logger.warning("SwitchBot press failed: %s", e)
            outcome, detail = "error", str(e) or type(e).__name__
        logger.info("SwitchBot turn_%s: %s %s", "on" if turn_on else "off", outcome, detail)
        self.busy = False
        self.finished.emit(outcome, detail)

    async def run_switch(self, address, password, host, turn_on, probe=lambda: None):
        import switchbot_ble
        loop = asyncio.get_running_loop()
        is_on = probe()
        if is_on is None:
            reachable = await loop.run_in_executor(None, ping, host)
            if reachable is None:
                return "error", "Cannot check whether the machine is on (ping unavailable)"
            if not reachable:
                # second opinion before a toggle: the dongle may have a new address
                reachable = bool(await loop.run_in_executor(None, self._discover, host))
            if reachable:
                # the dongle also answers while the machine is in standby: only a
                # live status can tell, and a toggle must not be pressed blind
                return "unknown", ""
            is_on = False
        if is_on == turn_on:
            return ("already_on" if turn_on else "already_off"), ""
        was_silent = probe() is None
        await switchbot_ble.send(address, "press", password)
        for _ in range(POLL_ROUNDS):
            await asyncio.sleep(POLL_SECONDS)
            now = probe()
            done = now == turn_on
            if not done and now is None:
                reachable = await loop.run_in_executor(None, ping, host)
                done = reachable == turn_on and (was_silent or not turn_on)
            if done:
                return ("turned_on" if turn_on else "turned_off"), ""
        return "no_response", ""


class BotSetupDialog(QDialog):
    """Pick the Bot mounted on the machine's power button (or remove it)."""

    def __init__(self, power, address, password, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SwitchBot (optional)")
        self.setMinimumWidth(420)
        self._power = power
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        intro = QLabel("With a SwitchBot Bot on the machine's power button, the app "
                       "can switch the machine on and off over Bluetooth.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.bots = QComboBox()
        self.bots.addItem("None", "")
        if address:
            self.bots.addItem(address, address)
            self.bots.setCurrentIndex(1)
        layout.addWidget(self.bots)
        self.search = QPushButton("Search for Bots")
        self.search.clicked.connect(self._search)
        layout.addWidget(self.search)
        layout.addWidget(QLabel("Bot password (only if you set one)"))
        self.password = QLineEdit(password)
        self.password.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.password)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        power.scanned.connect(self._found)

    def _search(self):
        self.search.setEnabled(False)
        self.search.setText("Searching...")
        self._power.scan()

    def _found(self, bots, error):
        self.search.setEnabled(True)
        if error:
            self.search.setText("Bluetooth unavailable - try again")
            self.search.setToolTip(error)
            return
        self.search.setText("Search again" if bots else "No Bot found - search again")
        current = self.bots.currentData()
        self.bots.clear()
        self.bots.addItem("None", "")
        for b in bots:
            self.bots.addItem(f"{b.address}   battery {b.battery}%   {b.rssi} dBm", b.address)
        if current and self.bots.findData(current) < 0:
            self.bots.addItem(current, current)
        if current:
            self.bots.setCurrentIndex(self.bots.findData(current))
        elif len(bots) == 1:
            self.bots.setCurrentIndex(1)

    def values(self):
        return self.bots.currentData() or "", self.password.text()

    def done(self, result):
        self._power.scanned.disconnect(self._found)
        super().done(result)
