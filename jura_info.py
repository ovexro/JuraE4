"""Local time (system time zone), time-of-day coffee names and optional weather.

Weather is opt-in: nothing is sent anywhere until the user types a city. Only
that name (once) and its rounded coordinates go to https://open-meteo.com.
The location is never guessed.
"""
import datetime
import json
import logging
import os
import threading
import urllib.parse
import urllib.request

from PyQt5.QtCore import QObject, pyqtSignal

from jura_i18n import tr

logger = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def coffee_name(hour):
    if 5 <= hour < 11:
        return tr("Morning coffee")
    if 11 <= hour < 14:
        return tr("Noon coffee")
    if 14 <= hour < 18:
        return tr("Afternoon coffee")
    if 18 <= hour < 22:
        return tr("Evening coffee")
    return tr("Night coffee")


def zone_name():
    """e.g. Europe/Bucharest, as configured on this computer."""
    target = os.path.realpath("/etc/localtime")
    if "zoneinfo/" in target:
        return target.split("zoneinfo/", 1)[1]
    return datetime.datetime.now().astimezone().tzname() or ""


def clock_text(now=None):
    now = now or datetime.datetime.now()
    day = tr("Mon Tue Wed Thu Fri Sat Sun").split()[now.weekday()]
    month = tr("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec").split()[now.month - 1]
    return f"{now:%H:%M}  ·  {day}, {now.day} {month}"


def describe(code):
    """(symbol, words) for a WMO weather code."""
    if code == 0:
        return "☀", tr("Clear")
    if code in (1, 2):
        return "⛅", tr("Partly cloudy")
    if code == 3:
        return "☁", tr("Cloudy")
    if code in (45, 48):
        return "≡", tr("Fog")
    if 71 <= code <= 77 or code in (85, 86):
        return "❄", tr("Snow")
    if code >= 95:
        return "⚡", tr("Thunderstorm")
    return "☂", tr("Rain")


def _get(url, **query):
    request = urllib.request.Request(url + "?" + urllib.parse.urlencode(query),
                                     headers={"User-Agent": "jura-desktop"})
    with urllib.request.urlopen(request, timeout=10) as reply:
        return json.load(reply)


def find_city(name, language="en"):
    """{"name", "country", "lat", "lon"} or None."""
    results = _get(GEOCODE_URL, name=name, count=1, language=language).get("results")
    if not results:
        return None
    hit = results[0]
    return {"name": hit["name"], "country": hit.get("country", ""),
            "lat": round(hit["latitude"], 2), "lon": round(hit["longitude"], 2)}


def current_weather(place):
    """(temperature °C, WMO code)"""
    data = _get(FORECAST_URL, latitude=place["lat"], longitude=place["lon"],
                current="temperature_2m,weather_code")["current"]
    return round(data["temperature_2m"]), int(data["weather_code"])


class Net(QObject):
    """Runs a blocking request off the GUI thread."""

    done = pyqtSignal(object, object, object)    # callback, result, error

    def __init__(self, parent=None):
        super().__init__(parent)
        self.done.connect(lambda callback, result, error: callback(result, error))

    def run(self, function, callback):
        def work():
            try:
                self.done.emit(callback, function(), None)
            except Exception as e:
                logger.info("weather request failed: %s", e)
                self.done.emit(callback, None, e)

        threading.Thread(target=work, daemon=True).start()
