"""Interface language. English strings are the keys; Romanian is looked up here."""
import os
import re

LANGUAGES = (("auto", "Auto"), ("en", "English"), ("ro", "Română"))
_active = "en"


def set_language(choice):
    global _active
    if choice not in ("en", "ro"):
        env = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
        choice = "ro" if env.startswith("ro") else "en"
    _active = choice


def tr(text):
    return RO.get(text, text) if _active == "ro" else text


# messages from the connection layer that carry a number or an address
_PATTERNS = (
    (r"Please wait (\d+)s between brews", "Așteaptă {0}s între două preparări"),
    (r"Connection timeout to (\S+)\nCheck that the machine is powered on\.",
     "Timp expirat la conectarea cu {0}\nVerifică dacă aparatul e pornit."),
    (r"Authentication rejected by dongle at (.+)\nThe auth hash may need to be re-captured from J\.O\.E\.",
     "Autentificare respinsă de dongle la {0}\nPoate trebuie extrasă din nou cheia din J.O.E."),
)


def tr_msg(message):
    if _active != "ro":
        return message
    for pattern, template in _PATTERNS:
        found = re.fullmatch(pattern, message)
        if found:
            return template.format(*found.groups())
    return RO.get(message, message)


RO = {
    # drinks and cards
    "Espresso": "Espresso", "Coffee": "Cafea", "Hot Water": "Apă caldă",
    "STRENGTH": "TĂRIE", "VOLUME": "VOLUM", "TEMPERATURE": "TEMPERATURĂ",
    "Low": "Mică", "Normal": "Medie", "High": "Mare",
    "BREW": "PREPARĂ", "FINISHING\u2026": "SE FINALIZEAZĂ\u2026", "Cancel": "Anulează",
    "Brew {}?": "Prepar {}?", "Strength: {}/3": "Tărie: {}/3",
    "Preparing…": "Se pregătește…", "Heating up…": "Se încălzește…",
    "Enjoy your coffee!": "Poftă bună!",
    # setup
    "Pair with your coffee machine": "Împerechează cu espressorul",
    "One-time setup, about 5 minutes. The WiFi Connect dongle only talks to a device that knows the key the J.O.E. phone app received when it was paired. You'll read that key from a short recording of J.O.E. connecting to your machine.":
        "Configurare o singură dată, cam 5 minute. Dongle-ul WiFi Connect vorbește doar cu un dispozitiv care știe cheia primită de aplicația J.O.E. la împerechere. O vei citi dintr-o scurtă înregistrare a conectării J.O.E. la aparat.",
    "<b>Before you start</b><br>• The machine is on, with the WiFi Connect (V2) dongle plugged in<br>• The J.O.E. app on your phone is already connected to it<br>• This computer is on the same home network":
        "<b>Înainte de a începe</b><br>• Aparatul e pornit, cu dongle-ul WiFi Connect (V2) introdus<br>• Aplicația J.O.E. de pe telefon e deja conectată la el<br>• Acest calculator e în aceeași rețea de acasă",
    "Open the PCAPdroid page": "Deschide pagina PCAPdroid",
    "Record J.O.E. connecting (on your phone)": "Înregistrează conectarea J.O.E. (pe telefon)",
    "Install <b>PCAPdroid</b> (free, no root needed) from Google Play or F-Droid. Open it and choose <b>J.O.E.</b> as the app to capture, then tap <b>Start</b>.<br>Now open J.O.E. and wait until it shows your machine. Go back to PCAPdroid, tap <b>Stop</b> and save the capture as a <b>.pcap</b> file.":
        "Instalează <b>PCAPdroid</b> (gratuit, fără root) din Google Play sau F-Droid. Deschide-l, alege <b>J.O.E.</b> ca aplicație de capturat și apasă <b>Start</b>.<br>Deschide J.O.E. și așteaptă să apară aparatul. Revino în PCAPdroid, apasă <b>Stop</b> și salvează captura ca fișier <b>.pcap</b>.",
    "Wireshark or tcpdump on your router work too — see the full guide.": "Merg și Wireshark sau tcpdump pe router — vezi ghidul complet.",
    "Copy the recording to this computer": "Copiază înregistrarea pe acest calculator",
    "Send it to yourself (email, a messaging app, cloud drive or a USB cable) and save it here, for example in your Downloads folder.":
        "Trimite-o ție (email, mesagerie, cloud sau cablu USB) și salveaz-o aici, de exemplu în Downloads.",
    "Read the key from the recording": "Citește cheia din înregistrare",
    "In a terminal, run these two commands (the first one only once), using the name of your file:":
        "Într-un terminal, rulează aceste două comenzi (prima o singură dată), cu numele fișierului tău:",
    "It prints a 64-character <b>Auth hash</b>. Copy it.": "Afișează un <b>Auth hash</b> de 64 de caractere. Copiază-l.",
    "Paste the 64-character key here (e.g. 0123456789AB...)": "Lipește aici cheia de 64 de caractere",
    "SAVE && CONNECT": "SALVEAZĂ ȘI CONECTEAZĂ", "Paste the key and connect": "Lipește cheia și conectează",
    "Open the full step-by-step guide": "Deschide ghidul pas cu pas",
    "The key is stored only on this computer, in your settings folder, readable by you alone.":
        "Cheia rămâne doar pe acest calculator, în folderul de setări, vizibilă numai ție.",
    "Cancel, keep the current key": "Renunță, păstrează cheia actuală",
    "Copy": "Copiază", "Copied": "Copiat",
    "The key must be exactly 64 hex characters (got {}).": "Cheia trebuie să aibă exact 64 de caractere hex (are {}).",
    "The key contains characters that are not hexadecimal (0-9, A-F).": "Cheia conține caractere care nu sunt hexazecimale (0-9, A-F).",
    # connection screen
    "DESKTOP CONTROL": "CONTROL DE PE DESKTOP", "Dongle IP  (e.g. {})": "IP dongle  (ex. {})",
    "CONNECT": "CONECTEAZĂ", "RETRY DISCOVERY": "CAUTĂ DIN NOU",
    "SwitchBot setup (optional)": "Setare SwitchBot (opțional)", "Change pairing key": "Schimbă cheia de împerechere",
    "Connecting": "Conectare", "Discovering machine": "Caut aparatul",
    "Enter the dongle's IP address": "Scrie adresa IP a dongle-ului",
    "No JURA machine found on the network.\nMake sure the WiFi Connect dongle is plugged in\nand the machine is powered on.":
        "Nu am găsit niciun aparat JURA în rețea.\nVerifică dacă dongle-ul WiFi Connect e introdus\nși aparatul e pornit.",
    "Last connection attempt: {}": "Ultima încercare: {}", "Connection failed: {}": "Conectare eșuată: {}",
    "Disconnected": "Deconectat",
    # statistics
    "N/A": "—", "{}% — due": "{}% — de făcut", "{} cycles": "{} cicluri", "1 cycle": "1 ciclu",
    "STATISTICS & MAINTENANCE": "STATISTICI ȘI ÎNTREȚINERE", "REFRESH": "ACTUALIZEAZĂ",
    "B E V E R A G E S": "B Ă U T U R I", "M A I N T E N A N C E": "Î N T R E Ț I N E R E",
    "Cleaning": "Curățare", "Descaling": "Decalcifiere", "Filter": "Filtru",
    "Loading statistics": "Se citesc statisticile",
    "Could not read the statistics. Try Refresh.": "Nu am putut citi statisticile. Apasă Actualizează.",
    "Total: {} beverages": "Total: {} băuturi", "Total: —": "Total: —", "Last refreshed at {}": "Actualizat la {}",
    # dashboard
    "Connected": "Conectat", "Statistics": "Statistici", "Disconnect": "Deconectează", "STATUS": "STARE",
    "Sending to machine…": "Trimit la aparat…", "Machine off": "Aparat oprit",
    "Grinding": "Măcinare", "Preparing": "Pregătire", "Pouring": "Turnare",
    "Finishing": "Se finalizează",
    "Open the tap": "Deschide robinetul", "Close the tap": "Închide robinetul",
    "The hot water tap was not opened": "Robinetul de apă caldă nu a fost deschis",
    "Rinsing": "Clătire", "Machine busy": "Aparatul lucrează",
    "wait until it finishes": "așteaptă să termine",
    "Reconnecting...": "Reconectare...",
    "Reconnecting — your drink starts in a moment…": "Mă reconectez — băutura pornește imediat…",
    "Not connected - nothing was brewed": "Neconectat - nu s-a preparat nimic", "Unreachable (retry {})": "Inaccesibil (încercarea {})",
    "All clear": "Totul în regulă", "Brewing started!": "Prepararea a început!", "Brew failed: {}": "Preparare eșuată: {}",
    # alerts
    "Insert tray": "Pune tava", "Fill water": "Pune apă", "Empty grounds": "Golește zațul",
    "Empty tray": "Golește tava", "Insert coffee bin": "Pune recipientul de cafea",
    "Outlet missing": "Lipsește duza", "Rear cover missing": "Lipsește capacul din spate",
    "Milk alert": "Alertă lapte", "Fill system": "Umple sistemul", "System filling": "Se umple sistemul",
    "No beans": "Fără boabe", "Welcome": "Bun venit", "Heating up": "Se încălzește", "Coffee ready": "Gata de cafea",
    "Please wait": "Așteaptă", "State unknown": "Stare necunoscută", "Machine error": "Eroare la aparat", "Coffee rinsing": "Clătire", "Press rinse": "Apasă pentru clătire",
    "Goodbye": "La revedere", "Enjoy your coffee": "Poftă bună", "Filter alert": "Alertă filtru",
    "Descaling alert": "Necesită decalcifiere", "Cleaning alert": "Necesită curățare",
    "Energy save": "Economisire energie", "Keys locked": "Taste blocate", "Standby": "Standby",
    "Cleaning due": "Curățare de făcut", "Filter due": "Filtru de schimbat", "Descaling due": "Decalcifiere de făcut",
    "Machine is off": "Aparatul e oprit",
    "Insert the drip tray": "Pune tava de picurare", "Fill the water tank": "Umple rezervorul de apă",
    "Empty the grounds container": "Golește recipientul de zaț", "Empty the drip tray": "Golește tava de picurare",
    "Insert the coffee bin": "Pune recipientul de cafea", "Refill the beans": "Pune boabe",
    "Filter needs changing": "Filtrul trebuie schimbat", "Descaling needed": "E nevoie de decalcifiere",
    "Cleaning needed": "E nevoie de curățare",
    # tray, notifications
    "Show Window": "Arată fereastra", "Brew Espresso": "Prepară Espresso", "Brew Coffee": "Prepară Cafea",
    "Brew Hot Water": "Apă caldă", "Notifications": "Notificări", "Start at login": "Pornește la autentificare",
    "SwitchBot setup...": "Setare SwitchBot...", "Not connected": "Neconectat", "Quit": "Ieșire", "Language": "Limbă",
    "Lost connection to the machine": "Am pierdut legătura cu aparatul",
    "It may be switched off or out of range. Still trying to reconnect.": "Poate e oprit sau în afara razei. Încerc în continuare.",
    "Machine back online": "Aparatul e din nou online", "Connection to the JURA E4 restored.": "Conexiunea cu JURA E4 s-a restabilit.",
    "Machine needs attention": "Aparatul cere atenție", "Brew failed": "Preparare eșuată", "{} is ready": "{} e gata",
    "Running in the background. Right-click the tray icon for options.": "Rulează în fundal. Click dreapta pe iconiță pentru opțiuni.",
    # SwitchBot
    "Turning off...": "Se oprește...", "Turning on...": "Se pornește...",
    "Turn machine off (SwitchBot)": "Oprește aparatul (SwitchBot)", "Turn machine on (SwitchBot)": "Pornește aparatul (SwitchBot)",
    "TURN OFF VIA SWITCHBOT": "OPREȘTE PRIN SWITCHBOT", "TURN ON VIA SWITCHBOT": "PORNEȘTE PRIN SWITCHBOT",
    "Turn off (SwitchBot)": "Oprește (SwitchBot)", "Turn on (SwitchBot)": "Pornește (SwitchBot)",
    "Machine: OFF (standby)": "Aparat: OPRIT (standby)", "Machine: ON (connected)": "Aparat: PORNIT (conectat)",
    "Machine: checking...": "Aparat: verific...", "Machine: not answering (probably off)": "Aparat: nu răspunde (probabil oprit)", "Machine: not connected": "Aparat: neconectat",
    "Connect to the machine once first, so the app can tell whether it is on.":
        "Conectează-te întâi o dată la aparat, ca aplicația să știe dacă e pornit.",
    "Wait for the brew to finish": "Așteaptă să termine de preparat",
    "Turn the machine off?": "Opresc aparatul?", "The SwitchBot will press the power button.": "SwitchBot-ul va apăsa butonul de pornire.",
    "Turn off": "Oprește",
    "Checking the machine first. Try again once connected.": "Verific întâi aparatul. Încearcă din nou după conectare.",
    "The Bot pressed, but the machine did not change state.": "Bot-ul a apăsat, dar aparatul nu și-a schimbat starea.",
    "Machine switched on.": "Aparatul a pornit.", "Machine switched off.": "Aparatul s-a oprit.",
    "Cannot check whether the machine is on (check the network)": "Nu pot verifica dacă aparatul e pornit (verifică rețeaua)",
    "SwitchBot (optional)": "SwitchBot (opțional)",
    "With a SwitchBot Bot on the machine's power button, the app can switch the machine on and off over Bluetooth.":
        "Cu un SwitchBot Bot pe butonul de pornire, aplicația poate porni și opri aparatul prin Bluetooth.",
    "None": "Niciunul", "Search for Bots": "Caută Bot-uri", "Bot password (only if you set one)": "Parola Bot-ului (doar dacă ai pus una)",
    "Save": "Salvează", "Searching...": "Caut...", "Bluetooth unavailable - try again": "Bluetooth indisponibil - încearcă din nou",
    "No Bot found - search again": "Niciun Bot găsit - caută din nou", "Search again": "Caută din nou",
    "battery": "baterie",
    # connection layer / brew errors
    "A brew is already in progress": "Deja se prepară ceva",
    "Cannot read statistics while brewing": "Nu pot citi statisticile în timpul preparării",
    "No milk": "Nu mai e lapte",
    "Milk sensor error": "Eroare la senzorul de lapte",
    "No signal from milk sensor": "Senzorul de lapte nu răspunde",
    "Ventilation closed": "Aerisire închisă",
    "Close the powder cover": "Închide capacul pentru cafea măcinată",
    "Add ground coffee": "Adaugă cafea măcinată",
    "System emptying": "Se golește sistemul",
    "Not enough ground coffee": "Prea puțină cafea măcinată",
    "Remove water tank": "Scoate rezervorul de apă",
    "Accessory alert": "Alertă de la un accesoriu",
    "Ground coffee": "Cafea măcinată",
    "Programming mode": "Mod de programare",
    "Rinse milk system": "Clătește sistemul de lapte",
    "Clean milk system": "Curăță sistemul de lapte",
    "Steam ready": "Abur pregătit",
    "Fill the water system": "Umple sistemul de apă",
    "The machine reports an error": "Aparatul raportează o eroare",
    "no data": "fără date",
    "Not shown by day: {} (made while the app was not reading)": "Fără zi cunoscută: {} (făcute cât aplicația n-a citit)",
    "Close the bean cover": "Închide capacul de la boabe",
    "Add descaling agent": "Adaugă soluția de detartrare",
    "Add the cleaning tablet": "Adaugă tableta de curățare",
    "Filter rinse": "Clătirea filtrului",
    "Switches off after {} min": "Se oprește după {} min",
    "Water hardness set to {} °dH": "Duritatea apei setată: {} °dH",
    "Cannot read statistics while finishing": "Statisticile nu pot fi citite până nu se finalizează",
    "Not connected to the machine": "Nu sunt conectat la aparat", "Not connected.": "Neconectat.",
    "Machine did not acknowledge brew command": "Aparatul nu a confirmat comanda",
    "Failed to send brew command": "Nu am putut trimite comanda",
    "Brew did not report completion within 120s": "Prepararea nu a confirmat finalul în 120s",
    "Brew timed out (120s)": "Timp expirat (120s)",
    "Machine session ended during the brew": "Sesiunea s-a închis în timpul preparării",
    "Failed to send authentication": "Nu am putut trimite autentificarea",
    "Connection refused by the dongle.\nIf J.O.E. is open on your phone, close it first\n— the dongle only accepts one connection at a time.":
        "Dongle-ul a refuzat conexiunea.\nDacă J.O.E. e deschis pe telefon, închide-l\n— dongle-ul acceptă o singură conexiune.",
    "Fix first: {}": "Rezolvă întâi: {}",
    "Restart the app to apply the language?": "Repornesc aplicația ca să schimb limba?",
    "Restart": "Repornește", "Later": "Mai târziu",
    # morning coffee
    "Morning coffee": "Cafeaua de dimineață",
    "Waiting for the machine… (cancel)": "Aștept aparatul… (renunță)",
    "The machine did not get ready in time.": "Aparatul nu a fost gata la timp.",
    "The machine is ready": "Aparatul e gata",
    "Wait for any rinsing to stop, put your cup under the spout, then choose.":
        "Așteaptă să se termine clătirea, pune cana sub duză, apoi alege.",
    "Noon coffee": "Cafeaua de prânz", "Afternoon coffee": "Cafeaua de după-amiază",
    "Evening coffee": "Cafeaua de seară", "Night coffee": "Cafeaua de noapte",
    # clock and weather
    "Mon Tue Wed Thu Fri Sat Sun": "Lun Mar Mie Joi Vin Sâm Dum",
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec": "ian feb mar apr mai iun iul aug sep oct nov dec",
    "Clear": "Senin", "Partly cloudy": "Parțial noros", "Cloudy": "Noros", "Fog": "Ceață",
    "Snow": "Ninsoare", "Thunderstorm": "Furtună", "Rain": "Ploaie",
    "Add weather…": "Adaugă vremea…", "Weather unavailable": "Vreme indisponibilă", "Weather": "Vremea",
    "Weather data: Open-Meteo.com. Click to change the city.": "Date meteo: Open-Meteo.com. Click pentru alt oraș.",
    "Type your city. Only this name and its coordinates are sent to Open-Meteo.com. Leave empty to turn weather off.":
        "Scrie orașul tău. Doar numele lui și coordonatele ajung la Open-Meteo.com. Lasă gol ca să oprești vremea.",
    "City": "Oraș", "City not found.": "Nu am găsit orașul.",
    "Could not reach the weather service.": "Nu am putut contacta serviciul meteo.",
    # history
    "H I S T O R Y": "I S T O R I C",
    "Today: {}   ·   last 7 days: {}": "Azi: {}   ·   ultimele 7 zile: {}",
    "{}: in about {} drinks": "{}: peste aproximativ {} băuturi",
    "{}: not enough history yet": "{}: încă nu am destul istoric",
}
