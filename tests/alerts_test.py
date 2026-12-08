"""Every flag in the machine's definition file is named or deliberately hidden,
and each name has a Romanian text. No hardware."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import jura_i18n
from jura_protocol import ALERTS, HIDDEN_ALERTS
from jura_wifi_v2 import WiFiV2Manager

def check(n, c, x=""): print(("PASS " if c else "FAIL ") + n, x, flush=True)

# bits listed in EF1031/1.3.xml
DEFINED = set(range(48)) | {53, 54}
missing = DEFINED - set(ALERTS) - HIDDEN_ALERTS
check("every defined bit is named or hidden", not missing, sorted(missing))
check("never both", not set(ALERTS) & HIDDEN_ALERTS)
source = open(jura_i18n.__file__, encoding="utf-8").read()
untranslated = [n for n, _ in ALERTS.values() if '"%s":' % n not in source]
check("every name has a Romanian text", not untranslated, untranslated)

def tf(*bits):
    raw = bytearray(7)
    for b in bits:
        raw[b >> 3] |= 0x80 >> (b & 7)
    return [a[0] for a in WiFiV2Manager._parse_tf_bitmask(raw.hex())]

check("nothing set = ready", tf() == [13])
check("hidden flags are not shown", tf(13, 38, 54) == [13], tf(13, 38, 54))
check("only a hidden flag is not called ready", tf(38) == [], tf(38))
