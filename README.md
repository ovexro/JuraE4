<p align="center">
  <img src="icon_128.png" width="96" alt="">
</p>

<h1 align="center">JURA Desktop Control</h1>

<p align="center">
  Your JURA E4, from where you already are.<br>
  A native Linux app for the WiFi Connect V2 dongle, in English and Romanian.
</p>

<p align="center">
  <a href="https://github.com/ovexro/JuraE4/releases/latest"><img src="https://img.shields.io/github/v/release/ovexro/JuraE4?color=c8a45c" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Linux-Mint%20%C2%B7%20Ubuntu%20%C2%B7%20Debian-1a1829" alt="Linux Mint, Ubuntu, Debian">
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#first-time-setup-auth-hash">Pairing</a> ·
  <a href="#under-the-hood">Under the hood</a>
</p>

<p align="center">
  <img src="docs/screenshots/dashboard.png" width="860" alt="Dashboard with Espresso, Coffee and Hot Water cards, a clock, the weather and a Morning coffee button">
</p>

It is a quarter to eight. The inbox is already open and the kitchen is a room away.
Pick the strength, the volume and the temperature, confirm, and go get your cup.
The app remembers how you like it.

## While it pours

<p align="center">
  <img src="docs/screenshots/brewing.png" width="860" alt="The Espresso card shows a cup filling, with the millilitres poured so far">
</p>

The stages and the progress come from the machine itself: grinding, preparing,
pouring, finishing. The cup only starts
filling once the machine has accepted the order, and if there is no water, no
beans or the grounds container is full, you are told that instead.

## One button, if you like

<p align="center">
  <img src="docs/screenshots/ready.png" width="500" alt="Dialog: The machine is ready. Put your cup under the spout, then choose Espresso or Coffee">
</p>

Put a [SwitchBot Bot](https://www.switch-bot.com/) on the machine's power button
and the app can switch it on and off over Bluetooth. **Morning coffee** (later it
is noon, afternoon, evening or night coffee, by your clock) wakes the machine,
waits until it is ready and asks which cup. Nothing is poured until you choose.

The Bot is optional. Without one, everything else works the same.

<details>
<summary>Setting up the Bot</summary>

- Needs a Bluetooth LE adapter, the Bot in *press* mode, and one earlier successful connection to the machine
- Choose it under **SwitchBot setup** (connection screen or tray menu)
- The power button is a toggle, so the app checks the machine's real state before pressing. The WiFi dongle can stay online after the machine is off, so being reachable is not taken to mean being on
- For a Bot on other things, see [SwitchBot Desktop](https://github.com/ovexro/switchbot-desktop)

<img src="docs/screenshots/connect.png" width="700" alt="Connection screen with manual IP entry and a button to turn the machine on via SwitchBot">

</details>

## It keeps count

<p align="center">
  <img src="docs/screenshots/statistics.png" width="760" alt="Lifetime counters, cleaning and descaling wear, and a chart of drinks per day over two weeks">
</p>

Lifetime counters, how far along cleaning and descaling are (0 % just done, 100 %
due), drinks per day, and an estimate of how many cups are left before the next
service. *Pictures show sample data.*

## Out of the way

- Closes to the **system tray**, where brewing, power and the coffee button are a right-click away; hover to see whether the machine is on
- **Starts at login**, minimised, if you want it to
- **Notifications** when it needs water or beans, when your drink is ready, or when the connection drops
- Finds the dongle by itself and **reconnects** by itself
- A **clock**, and the **weather** only if you type a city: that name and its coordinates go to [Open-Meteo](https://open-meteo.com/) (CC BY 4.0)

<p align="center">
  <img src="docs/screenshots/dashboard-ro.png" width="760" alt="The same dashboard in Romanian">
</p>
<p align="center"><em>Și în română.</em></p>

## Install

You need the **JURA WiFi Connect V2** dongle in the machine, and the machine and computer on the same network.

**Linux Mint, Ubuntu, Debian:** download the `.deb` from the [latest release](https://github.com/ovexro/JuraE4/releases/latest), then

```bash
sudo apt install ./jura-desktop_1.1.1_all.deb
```

**Or one command**, which sets up its own Python environment:

```bash
curl -fsSL https://raw.githubusercontent.com/ovexro/JuraE4/main/install.sh | bash
```

Then open **JURA Desktop Control** from your menu. The first launch walks you through pairing, once.

<details>
<summary>Details, updating, removing, running from source</summary>

- Requires Python 3.10+, PyQt5 5.15+ and bleak (used for the SwitchBot). The `.deb` pulls in `python3-pyqt5` and `python3-bleak`; to build it yourself see `packaging/README.md`
- Remove the package with `sudo apt remove jura-desktop` (keeps your settings)
- The script installs anything missing (`git`, `python3`, `venv`, `pip`, asking for `sudo` only if needed) into `~/.local/share/jura-desktop`, and adds a menu entry and a `jura-desktop` command. Running it again updates in place and keeps your settings
- Prefer to read it first? `curl -fsSL https://raw.githubusercontent.com/ovexro/JuraE4/main/install.sh -o install.sh`, look, then `bash install.sh`
- Remove a script install with `~/.local/share/jura-desktop/uninstall.sh` (add `--purge` to delete settings and key too)
- Tested on Linux Mint 22 (Cinnamon). On plain GNOME the tray icon needs the *AppIndicator* extension; without a tray the app works, but cannot hide in it and has no notifications

From source:

```bash
git clone https://github.com/ovexro/JuraE4.git
cd JuraE4
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run.sh
```

</details>

## First-time setup (auth hash)

The WiFi Connect V2 dongle only talks to a device that knows the key the **J.O.E. phone app received when it was paired**. This is a one-time setup — you read that key once and the app remembers it. **The app's first-launch screen walks you through exactly these steps** (with copy buttons for the commands); this section is the reference.

<details>
<summary>What the first-launch screen looks like</summary>

<img src="docs/screenshots/setup.png" width="640" alt="First-launch guide with four numbered steps and copy buttons">

</details>

### Step 1: Record J.O.E. connecting

You need a capture of the J.O.E. app connecting to your machine. A normal home network is *switched*, so a PC on the same WiFi **cannot see** the traffic between your phone and the dongle — capture it on the phone itself, or on the router.

**Option A — PCAPdroid on your phone (no root)**
1. Install [PCAPdroid](https://github.com/emanuele-f/PCAPdroid) (free; Google Play or F-Droid)
2. In PCAPdroid pick **J.O.E.** as the app to capture and tap **Start**
3. Open J.O.E. and wait until it shows your machine
4. Back in PCAPdroid tap **Stop** and save the capture as a `.pcap` file, then copy it to your computer

PCAPdroid records the phone's own traffic through a local VPN, so it needs no root and sees J.O.E.'s connection to the dongle. *(I used Option B myself; if a PCAPdroid capture contains no traffic to port 51515, use B.)*

**Option B — tcpdump on an OpenWrt router (the method used to develop this app)**
```bash
# SSH into your router
ssh root@192.168.1.1

# Capture traffic to/from the dongle (replace IP if different)
tcpdump -i br-lan -w /tmp/capture.pcap host 192.168.1.105 &

# Open J.O.E. on your phone, let it connect, then:
kill %1
scp root@192.168.1.1:/tmp/capture.pcap .
```

**Option C — a machine that carries the traffic (your router, or a PC acting as the WiFi hotspot / bridge)**
```bash
sudo tcpdump -i <interface> -w capture.pcap port 51515
# Open J.O.E. on the phone, let it connect, then Ctrl+C
```

### Step 2: Extract the hash

```bash
# one-time dependency (Debian, Ubuntu, Mint; elsewhere: pip install scapy in a venv)
sudo apt install --no-install-recommends python3-scapy
python3 tools/extract_hash.py capture.pcap
```

Output:
```
============================================================
  AUTH HASH FOUND
============================================================

  Device name:  Your Phone
  Auth hash:    0123456789ABCDEF...

  Paste this hash into the JURA Desktop Control app
  when prompted on first launch.
============================================================
```

### Step 3: Paste into the app

On first launch, the app shows the setup guide. Paste the 64-character hash and click **SAVE & CONNECT**. Done — you'll never be asked again. The key is stored in `~/.config/jura-desktop/settings.json`, readable by you alone.

After that the app finds the dongle on your network by itself (UDP discovery, including broadcast); if it can't, the connection screen lets you type the IP address.

## Good to know

- The dongle takes **one connection at a time**: close J.O.E. on your phone first
- Made for, and tested only on, the **JURA E4**. Other models with the same dongle may connect, but their product codes will differ
- Brewing goes over WiFi only; the Bluetooth Smart Connect dongle is not supported for it

## Under the hood

<details>
<summary>Layout of the code</summary>

```
jura_app.py          PyQt5 GUI: screens, widgets, animations, tray
jura_wifi_v2.py      WiFi V2 protocol client: encryption, auth, commands
switchbot_ble.py     SwitchBot Bot over Bluetooth LE
switchbot_power.py   Safe power on/off on top of it
jura_history.py      Daily counters and service estimates
jura_info.py         Clock, coffee names, weather
jura_i18n.py         English / Romanian
jura_dialogs.py      Themed pop-ups (colours in jura_theme.py)
jura_protocol.py     BLE protocol module (reference; alert definitions)
jura_wifi.py, esp32/ Earlier ESP32 bridge (legacy, not used)
tests/               Offline tests with a fake dongle: ./tests/run_all.sh
tools/               Key extraction and make_screenshots.py
```

Settings live in `~/.config/jura-desktop/`.

</details>

<details>
<summary>Protocol and threading</summary>

### Protocol

The WiFi Connect V2 dongle communicates over **TCP port 51515** with a per-message nibble-substitution cipher. The encryption was reverse-engineered from the decompiled J.O.E. Android APK (`WifiCryptoUtil.java`).

Key commands:
| Command | Purpose |
|---------|---------|
| `@HP:` | Authentication (static hash per dongle) |
| `@TS:01/00` | Start/stop session |
| `@TG:C0` | Maintenance wear: cleaning / filter / descaling (0 = just serviced, 100 = due, 255 = n/a) |
| `@TG:43` | Maintenance counters |
| `@TR:32,XX` | Product counters (lifetime totals) |
| `@TP:` | Brew command (product, strength, volume, temperature) |
| `@TV:` | Brew progress push (stage, poured and target volume, %) |
| `@TF:` | Machine status bitmask (40+ alerts), pushed with every poll |
| `@TS` (push) | Dongle ended the session (seen right after the machine's auto-off) |

The dongle handles all machine-level serial encryption internally — the desktop app only needs the WiFi-layer cipher.

### Threading Model

- **Main thread**: Qt event loop (GUI rendering, signal dispatch); it never blocks on the network — connect, disconnect, statistics and brew all run on worker threads
- **WiFiV2Manager**: daemon threads for status polling (every ~4 s), brew progress, statistics reading
- **Communication**: Qt signals with automatic cross-thread queuing
- **Safety**: `threading.Lock` for connection state (never held while waiting or while emitting a signal), `_sock_lock` for socket send/recv atomicity
- **Receive path**: `_recv_all(timeout, expect=<reply prefix>)` waits for the awaited reply, then only a 50 ms grace for messages the dongle bundles with it (the dongle answers a status poll with `@TF` at once and `@tg` ~200 ms later)

</details>

## Disclaimer

This project is an independent, personal work created for educational and interoperability purposes. It is **not affiliated with, endorsed by, or associated with JURA Elektroapparate AG** or any of its subsidiaries. "JURA", "J.O.E.", and "WiFi Connect" are trademarks of JURA Elektroapparate AG.

The communication protocol was reverse-engineered under the right to interoperability as provided by EU Directive 2009/24/EC (Article 6) and applicable fair-use principles, for the sole purpose of enabling a Linux desktop client to communicate with hardware owned by the user.

No proprietary source code, binaries, or assets from JURA are included in this repository.

## License

[MIT](LICENSE): use it, change it, share it.

## Credits

- Protocol reverse-engineering: decompiled from the [J.O.E.](https://play.google.com/store/apps/details?id=ch.toptronic.joe) Android app
- Built with [Claude Code](https://claude.ai/code) (Claude Opus 4.6; later audit and hardening pass with Claude Sonnet 5.5)
