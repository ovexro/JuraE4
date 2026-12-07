"""Romanian interface: the table is used, nothing crashes, logic is unaffected."""
import ast, os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from unittest import mock
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton
app = QApplication([])
import jura_app as J, jura_i18n as I

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

used = set()
for name in ("jura_app.py", "switchbot_power.py"):
    for node in ast.walk(ast.parse(open(os.path.join(ROOT, name)).read())):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr" and node.args \
                and isinstance(node.args[0], ast.Constant):
            used.add(node.args[0].value)
missing = sorted(used - set(I.RO))
check("every tr() literal has a translation", not missing, missing)

J.Settings.get = lambda self, k, d=None: "ro" if k == "language" else self._data.get(k, d)
with mock.patch.object(J.JuraApp, "_auto_connect"):
    w = J.JuraApp()
texts = {x.text() for x in w.findChildren(QLabel)} | {x.text() for x in w.findChildren(QPushButton)}
for expected in ("TĂRIE", "PREPARĂ", "Statistici", "Deconectează", "CAUTĂ DIN NOU", "CAFEA", "APĂ CALDĂ", "Medie"):
    check("shows " + expected, expected in texts)
w._settings.set("switchbot_address", "AA"); w._refresh_power(False)
check("power button translated", w._dashboard.power_btn.text() == "Pornește (SwitchBot)")
check("product names stay English as setting keys", [p.name for p in J.E4_PRODUCTS][2] == "Hot Water")
check("backend message with a number", I.tr_msg("Please wait 7s between brews") == "Așteaptă 7s între două preparări")
dialog = J.BrewConfirmDialog("Coffee", 2, 100, 1)
check("confirm dialog translated", "Prepar Cafea?" in {x.text() for x in dialog.findChildren(QLabel)})
I.set_language("en")
check("English is the identity", I.tr("Quit") == "Quit")

with mock.patch.object(J.QSystemTrayIcon, "isSystemTrayAvailable", return_value=True), \
     mock.patch.object(J, "ask", return_value=False):
    w._setup_tray()
    for code in ("ro", "en"):
        w._on_language(code)
        ticked = [c for c, a in w._language_actions.items() if a.isChecked()]
        check("language menu: only " + code + " ticked after 'Later'", ticked == [code], ticked)
    w.hide()
