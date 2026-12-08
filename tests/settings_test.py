"""Machine settings, with the replies the real E4 gave. No hardware."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from unittest import mock
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import jura_wifi_v2 as W
import jura_app as J

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

check("hardness reply", W.parse_setting(["@tm:02,0110"], "02") == "01")
check("auto-off reply", W.parse_setting(["@tm:13,1EF9"], "13") == "1E")
check("damaged reply is not believed", W.parse_setting(["@tm:13,3CF8"], "13") == "")
check("no reply", W.parse_setting([], "13") == "")

m = W.WiFiV2Manager(); m._connected, m._sock = True, object()
sent, got = [], []
answers = {"@TM:02": ["@tm:02,0110"], "@TM:13": ["@tm:13,1EF9"]}
m._send_recv = lambda cmd, **k: (sent.append(cmd), answers.get(cmd, []))[1]
m.statistics_ready.connect(got.append)
m._do_read_statistics()
check("read into the statistics", (got[0].auto_off_min, got[0].hardness_dh) == (30, "1–7"), got)
check("only ever reads", all("," not in c for c in sent if c.startswith("@TM")), sent)

screen = J.StatisticsScreen()
screen.update_statistics(W.MachineStatistics(total_products=5, auto_off_min=30, hardness_dh="1–7"))
text = screen._machine_label.text()
check("shown on the statistics screen", "30 min" in text and "1–7 °dH" in text, text)
