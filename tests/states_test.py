"""Progress states from the machine's definition file are named, shown during a
brew, and translated. No hardware."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
import site; sys.path.append(site.getusersitepackages())
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import jura_i18n
import jura_wifi_v2 as W
from jura_protocol import ACTION_STATES, BUSY_STATES

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

source = open(jura_i18n.__file__, encoding="utf-8").read()
missing = [n for n in [*ACTION_STATES.values(), *BUSY_STATES.values()] if '"%s":' % n not in source]
check("every state has a Romanian text", not missing, missing)
check("end and tap states are not redefined", not {"3E", "0C", "0D"} & {*ACTION_STATES, *BUSY_STATES})

m = W.WiFiV2Manager()
steps = []
m.brew_step.connect(steps.append)
done = [m._process_brew_push("@TV:1302") for _ in range(3)]
check("a brew that stops for beans says so, once", steps == ["No beans"] and not any(done), steps)
m._process_brew_push("@TV:2402")
check("other states stay quiet", steps == ["No beans"], steps)
check("a program step is 'busy'", m._parse_state(["@TV:7400"]) == ("Cleaning", None))
check("a request is a thing to do", m._parse_state(["@TV:7500"]) == (None, "Add the cleaning tablet"))
check("heating counter is named", BUSY_STATES.get(m._parse_progress(["@TV:21000005" "0A"])[0]) == "Heating up")
