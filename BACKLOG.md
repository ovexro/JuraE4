# JURA E4 Desktop App — Backlog

Forward-looking list: candidate next tasks, speculative enhancements, and known follow-ups that aren't blocking current work. Claude appends during sessions; user reviews on demand. Git log is authoritative for what has shipped — nothing here is a record of completed work.

## Candidate next tasks

### A-to-Z audit (done 2026-12-07, fixes in v1.1.3) — what is left
Needs the machine to ask for it: messages during cleaning/descaling and hot water stages (never logged). Start at login and the tray menu were not clicked on a real desktop session. The auto-off fix is tested against the logged messages, not yet seen on hardware.

### Audit scope (reference)
Approved order, one stage at a time: SwitchBot/standby; notifications, statistics, history, clock/weather; first launch, language, tray, autostart; installers; protocol unknowns.
The 2026-12-07 pass covered connection, status and the brew flow (tests/e2e_test.py). Still to go through end to end:
- SwitchBot power off/on and standby, including the machine's own auto-off and the coffee button
- Statistics, history estimates, clock/weather, notifications (e.g. a warning announced twice after a reconnect)
- First-launch pairing, language switch, tray, single instance, start at login
- install.sh and the .deb on a clean system
- Protocol unknowns: messages during cleaning/descaling (never logged), hot water stages, `@TV:21`

Ideas proposed after the 2026-11-19 audit (notifications, single-instance/autostart, installer and setup guide have shipped):
- v1.1.1 released 2026-12-07 (MIT license). Ideas: show "rinsing" in the coffee-button flow; rediscover the dongle while reconnecting.
- **Real install verified on Mint** (see packaging/README.md); the v1.1.1 `.deb` installs and starts in Ubuntu 24.04 / Debian 12 containers (no tray or Bluetooth there).
- **Verify PCAPdroid with a real J.O.E. capture** — the setup guide recommends it (it records the phone's own traffic, no root) but the author's keys came from a router capture.
- **Notification extras**: optional sound, "what to do" hint per blocking alert, click-to-open from the balloon (QSystemTrayIcon.messageClicked -> `_tray_show`).
- **Home Assistant / REST** bridge (same idea as the Trellis API).
- **Mid-brew machine errors**: if `@TF` is pushed during a brew (not seen in the one logged brew) abort early instead of waiting for the 120 s timeout — needs a hardware test with a deliberately blocked machine.
- **Machine-started brews** (on the machine / J.O.E.) push `@TB` + 5-byte `@TV:23228F..` messages the app ignores; could show "machine is brewing".

## Known follow-ups

- The machine does not always send the end-of-drink `@TV:3E` (missing on 1 of 4 drinks, 2026-12-07); "Finishing" and the locked buttons then last the full 30 s fallback.
- BREW buttons look active in standby and while rinsing (the order is refused with a message); consider disabling them.

- While auto-reconnecting only the saved dongle IP is tried; if the router gives it a new address, use Disconnect then Retry Discovery (or fix the IP in the router).

Small tech debt, edge cases, or minor bugs noticed in passing. Not blocking anything.

### UI & frontend
- Brew phase animation could show distinct grinding vs pouring phases (@TV has phase data in byte 0) — diminishing returns, current "Preparing..." + live progress is functional

### Backend & infrastructure
(empty)

### Not tested yet
- Mid-brew `@TS` / machine switched off in the MIDDLE of a brew: only verified against a fake dongle (a real brew was verified end to end on 2026-11-19, see below)
- Deliberately blocked machine (no water / no beans) to see what the machine itself pushes and whether the pre-brew check matches reality

### Verified on the real machine (2026-11-19, first brew with the new code)
- Espresso 45 ml through the GUI: confirm dialog -> cards locked -> ack in 166 ms -> "Brewing started!" -> heating 57->60 C (~16 s at 0%) -> 10..100% in ~14 s -> done, 32 s total; every `@TV` handled 50 ms after arrival (was 300 ms). Cards unlocked afterwards.
- The dongle sent `@TS` 13 s after completion; the app noticed in ~110 ms and reconnected in 2.5 s (first attempt got `Connection reset by peer` during `@HP` because the dongle still held the old session; the 2 s backoff retry succeeded). Old code needed ~30 s.
- During the heating phase the machine pushes 5-byte `@TV:21028F0x08` messages (byte 3 counts 01->08) that the app ignores; could drive a real "heating" progress.
- Possible polish: treat `ConnectionResetError` during `@HP` like a refused connect (retry inside `_do_connect`) to save the 2 s backoff.

### External
(empty)
