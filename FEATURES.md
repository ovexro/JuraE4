# JURA E4 Desktop App — Feature Inventory

Single source of truth for what's implemented and what's not. Check items as they ship. When a feature is fully polished and no further enhancement would meaningfully improve it, mark it COMPLETE.

## WiFi Connect V2 Protocol (jura_wifi_v2.py) — COMPLETE
- [x] TCP 51515 encrypted protocol (nibble-substitution, discOne/discTwo S-boxes)
- [x] @HP authentication with configurable hash (now correctly distinguishes @hp4 accept from @hp5:XX reject)
- [x] @TS session control
- [x] @TG:C0 maintenance WEAR (Cleaning / Filter / Descaling; 0 = just serviced, 100 = due, 255 = N/A)
- [x] @TG:43 maintenance counters (6 uint16 counters)
- [x] @TR:32,XX product counters (WiFi format: 2 bytes/product)
- [x] @TP brew command with @TB/@TV live progress
- [x] @TF full status bitmask parsing (40+ alerts)
- [x] UDP discovery + direct IP connect
- [x] Thread-safe socket operations (_sock_lock actually covers every send/recv/close now — brew, status poll, connect, disconnect, statistics all serialized on one shared TCP socket, fixed 2026-08-31)
- [x] Persistent receive buffer across recv() calls — a message split mid-read is no longer silently dropped (fixed 2026-08-31)
- [x] MachineStatistics dataclass + read_statistics() background thread (now crash-proof against a mid-read disconnect)
- [x] Brew cooldown (10s, now race-free), status polling (4s), safety timeout (120s, now explicitly signals brew_error instead of failing silently)
- [x] Connection refused -> "Close J.O.E. first" hint
- [x] File-based rotating debug log (~/.config/jura-desktop/jura.log) for diagnosing brew/connection issues after the fact (added 2026-08-31)

## GUI — First-Launch Setup
- [x] Shows when no auth hash is configured
- [x] 64-char hex input with validation
- [x] Saves hash to settings, never asked again
- [x] Instructions point to tools/extract_hash.py

## GUI — Connection Screen
- [x] Auto-connect on launch (saved IP -> UDP discovery -> connect)
- [x] Animated splash with manual IP fallback
- [x] WiFi V2 only

## GUI — Dashboard
- [x] Header: JURA brand, machine info, StatusLED, Statistics button, Disconnect button
- [x] 3 product cards (Espresso, Coffee, Hot Water)
- [x] Brew confirmation dialog
- [x] Alert status bar with @TF bitmask alerts (rebuilt only when the list changes); "Filter alert" hidden when the machine reports no filter
- [x] Reconnecting state (amber LED, 5 attempts x 5s)
- [x] Brew animation — tracks full brew cycle (preparing -> heating -> pouring -> done)
- [x] Brew animation timing matches real machine phases (waits for live data before filling cup)
- [x] Brew overlay no longer closes early on a stale "Enjoy your coffee" status alert from a previous brew (gated on actual backend brewing state, fixed 2026-08-31, hardware-verified)

## GUI — Statistics & Maintenance
- [x] 3 StatCounterCard widgets + total beverages
- [x] 3 MaintenanceBar widgets showing wear (green <75%, amber 75-99%, red + "due" at 100%, gray N/A)
- [x] Cycle counts, loading state, refresh button, timestamp

## System Tray
- [x] QSystemTrayIcon with context menu
- [x] Show/hide window, quick-brew shortcuts
- [x] Connection status in menu
- [x] Minimize to tray on window close
- [x] Quit from tray menu
- [x] Graceful fallback when tray unavailable

## Auto-connect, Reconnect, Settings — COMPLETE
- [x] Saved IP fast path -> UDP fallback -> manual entry
- [x] Auto-reconnect never gives up: 2/5/10/20/30 s then every 30 s; "Machine unreachable — retrying (#N)"; Disconnect works mid-reconnect
- [x] Settings: ~/.config/jura-desktop/settings.json
- [x] Atomic save (tmp + os.replace)

## Reliability, Timing & Safety (audit 2026-11-19) — COMPLETE
- [x] Receive path: `_recv_all(expect=…)` waits for the awaited reply + 50 ms grace (was a fixed 0.3 s tail on every message): connect 1.3 -> 0.6 s, statistics 2.0 -> 0.4 s (real dongle), brew progress latency 304 -> 54 ms
- [x] Brew cooldown starts when a brew FINISHES (and only for acknowledged brews)
- [x] Brew animation starts on the machine's ack (begin_brew_request / on_brew_started); rejected brews can't leave a stuck or fake animation
- [x] Pre-brew check against the latest alerts (product-aware); no brew is sent into a known-blocked machine
- [x] Dead-link detection: closed/reset socket = lost at once; silent dongle = 3 polls (~15 s); unsolicited `@TS` = session ended (poll or mid-brew)
- [x] TCP_NODELAY + keepalive; refused connects retried (dongle frees its slot slowly)
- [x] Lock discipline: no waiting or signal emission while holding `_lock` (fixed starvation that could freeze the GUI during a brew)
- [x] Non-blocking Disconnect; one status update per poll; statistics guarded while brewing/disconnected
- [x] Maintenance percentages interpreted correctly (wear, not remaining) + gradient rendering fix
- [x] UI: intended typography restored (global font-size override removed), larger/higher-contrast controls

## Notifications & Single Instance (2026-11-19) — COMPLETE
- [x] Tray notifications: new notable alert (once per appearance, batched), brew ready / failed (window not in front), lost connection (after 15 s) / back online; tray toggle persisted as `notifications`
- [x] SingleInstance: QLockFile (stale-lock safe) + local socket; a repeat launch raises the running window and exits
- [x] "Start at login" tray toggle -> ~/.config/autostart entry running `run.sh --minimized`; `--minimized` only honoured when a tray exists

## Install & First Run (2026-11-19) — COMPLETE
- [x] `.deb` package (`packaging/build-deb.sh`): /opt/jura-desktop + /usr/bin/jura-desktop, menu entry, hicolor icons, Depends on python3-pyqt5/python3-bleak, Recommends python3-scapy. tests/deb_package_test.py (19 checks: metadata, layout, runs from /opt). Not yet `apt install`-ed for real, and not tried on Ubuntu/Debian.
- [x] `install.sh` one-command installer (curl | bash): apt/dnf/pacman prerequisites only if missing, clone to ~/.local/share/jura-desktop, venv + pinned requirements, menu entry + `jura-desktop` command; idempotent update; `uninstall.sh` (settings kept unless --purge). Verified from GitHub into a fresh HOME
- [x] Dongle discovery by UDP broadcast (+ known IP): several dongles listed; empty scan keeps the real connect error and pre-fills the saved IP; MAC offset fixed (verified on the real dongle)
- [x] First-launch setup guide (4 numbered steps, PCAPdroid on the phone, copy buttons for the extractor commands, help links)
- [x] settings.json written 0600 in a 0700 folder (it holds the dongle key)

## SwitchBot power control, optional (v1.1.0)
- Pick a Bot in "SwitchBot setup" (connection screen / tray); hidden until configured
- Turn machine on/off: connection screen, dashboard header, tray menu; off asks first, blocked while brewing
- State comes from the machine itself (status bit 47 = standby, dongle may stay online after switch-off); ping/discovery only prove "off" when unreachable; never presses blind, never re-sends
- Connects by itself after power-on; no "lost connection" notice after a deliberate off
- Tray hover (and menu line): Machine ON / OFF / turning on..., plus active alerts; buttons say they go through SwitchBot
- At login: waits up to 30 s for a late system tray before showing the window
- Clock with date (system time zone) on the connection screen and dashboard; the coffee button is named for the hour (morning / noon / afternoon / evening / night)
- Opt-in weather for a city the user types (Open-Meteo, no account; location never guessed)
- Morning coffee (with a Bot): one click powers on, waits for "ready", asks for the cup, brews espresso or coffee with saved settings; second click cancels
- History on the statistics screen: drinks per day (14 days; a day not read shows a dot, drinks from a gap are counted apart), estimated drinks until descaling/cleaning; read quietly after each connect (jura_history.py)
- Statistics screen shows the machine's auto-off time and water hardness setting (read only)
- English and Romanian interface (tray > Language, or the link on the connection screen); auto from the system locale
- All pop-ups use the app's dark and gold look (jura_dialogs.py)
- Connects by itself when the machine is switched on after the app gave up
- "Change pairing key" on the connection screen (with Cancel)
- Failed statistics read says so instead of showing zeros
- Background balloon only once, honours the Notifications toggle; tray quick-brew switches to the dashboard
- `.deb` build blanks AUTH_HASH and refuses to package anything key-like

## Tools — COMPLETE
- [x] tools/extract_hash.py — PCAP auth hash extraction
- [x] captures/wifi_crypto.py — standalone encryption test
- [x] captures/decrypt_all.py — full session decryptor

## Desktop Integration — COMPLETE
- [x] .desktop launcher, menu entry, SVG/PNG icons, run.sh, requirements.txt

## Git & GitHub — COMPLETE
- [x] Repository: github.com/ovexro/JuraE4 (public)
- [x] Secrets sanitized (empty placeholders in repo)
- [x] Local secrets protected via git update-index --assume-unchanged
- [x] Legal disclaimer in README (EU Directive 2009/24/EC)
- [x] README with full setup guide

## Not Feasible
- Plug-and-play pairing (dongle rejects empty/random hashes — not feasible without factory reset)
- Multiple machine support (only one E4 — build if needed)

## Live machine state (v1.1.2)
- [x] Brew stages (grinding, preparing, pouring) on the card; the status bar does not repeat them, nor what the rinse bar shows
- [x] "Enjoy your coffee!" waits for the machine's own end signal (7 s at most after 100 %)
- [x] Nothing invented: no timed pour without progress data, no assumed "Coffee ready" (a silent machine reads "State unknown"); millilitres as counted by the machine
- [x] Orders refused for every blocking state, a full drip tray included
- [x] Finishing: the BREW buttons fill with gold until the machine says it is done (it ends the session; 20 s at most)
- [x] Rinse progress bar from the machine's own counter
- [x] Never shows "Coffee ready" while rinsing, pouring or reconnecting
- [x] A drink confirmed during a short reconnect is sent once afterwards
- [x] Buttons wait while the machine finishes a drink
- [x] Colour-coded, animated status pills

## Audit fixes (v1.1.3)
- [x] No "lost connection" after standby or the machine's own auto-off
- [x] Coffee and power buttons wait for the first status after connecting
- [x] A warning is not announced again after a short reconnect
- [x] Statistics never show zeros for counters that could not be read
- [x] `install.sh` completes on a clean system; `uninstall.sh` stops the running app
- [x] Setup guide gives a scapy command that works with the `.deb`
- [x] BREW buttons (and tray brew entries) inactive while the machine is off or rinsing (after v1.1.3)
- [x] A dongle that moved to a new address is found while reconnecting; clicking a notification opens the window
- [x] Hot water: the app asks to open and close the tap on the machine, and no longer reports it ready before it pours
- [x] A silent machine right after connecting reads "Please wait", not "Coffee ready"
