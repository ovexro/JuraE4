# JURA E4 Desktop App — Backlog

Forward-looking list: candidate next tasks, speculative enhancements, and known follow-ups that aren't blocking current work. Claude appends during sessions; user reviews on demand. Git log is authoritative for what has shipped — nothing here is a record of completed work.

## Candidate next tasks

- Optional notification sound; a "what to do" hint per blocking alert.

### A-to-Z audit (done 2026-12-07, fixes in v1.1.3) — what is left
Needs the machine to ask for it: messages during cleaning/descaling (never logged). The E4 state codes are listed in the J.O.E. APK, `assets/documents/xml/EF1031/1.3.xml` (PROGRESS_STATE_INTAKE). Start at login: the autostart entry is written correctly; the launch after a new login is not confirmed yet.

### Audit scope (reference)
Approved order, one stage at a time: SwitchBot/standby; notifications, statistics, history, clock/weather; first launch, language, tray, autostart; installers; protocol unknowns.
The 2026-12-07 pass covered connection, status and the brew flow (tests/e2e_test.py). Still to go through end to end:
- SwitchBot power off/on and standby, including the machine's own auto-off and the coffee button
- Statistics, history estimates, clock/weather, notifications (e.g. a warning announced twice after a reconnect)
- First-launch pairing, language switch, tray, single instance, start at login
- install.sh and the .deb on a clean system
- Protocol unknowns: messages during cleaning/descaling (never logged), `@TV:21`

Ideas proposed after the 2026-11-19 audit (notifications, single-instance/autostart, installer and setup guide have shipped):
- **Real install verified on Mint** (see packaging/README.md); the v1.1.1 `.deb` installs and starts in Ubuntu 24.04 / Debian 12 containers (no tray or Bluetooth there).
- **Verify PCAPdroid with a real J.O.E. capture** — the setup guide recommends it (it records the phone's own traffic, no root) but the author's keys came from a router capture.
- **Home Assistant / REST** bridge (same idea as the Trellis API).
- **Mid-brew machine errors**: if `@TF` is pushed during a brew (not seen in the one logged brew) abort early instead of waiting for the 120 s timeout — needs a hardware test with a deliberately blocked machine.

## Real signals audit (2026-12-08) — replace guesses with what the machine says
5. Mid-brew and program states (`PROGRESS_STATE_INTAKE`): show them instead of waiting for the 120 s timeout.
6. Read-only settings: auto-off `@TM:13`, water hardness `@TM:02` (never sent yet).
8. Found 2026-12-08 in SwitchBot, history, notifications, weather (proposed, not done):
   - Computer without a network: ping exits 2, read as "machine off", so "Turn on" would press the toggle.
   - Tooltip says "Machine: OFF" when it only knows the dongle does not answer.
   - No notification for "Machine error" (30) or "Fill system" (8).
   - History: a day with no reading shows 0 drinks; drinks from a gap land on the next day read.
   - Weather can be old for up to 30 min after the computer wakes (timer paused).
   Installers and morning coffee: read, nothing to change (.deb not run against Ubuntu's bleak 0.21).

## Known follow-ups

- The machine does not always send the end-of-drink `@TV:3E`; "Enjoy" then comes 7 s after 100%. It did arrive for both coffees made since the app waits for it (2026-12-08).
- Hot water never sends `@TV:3E`, so the app does not go silent after it; "Finishing" ends on its own session drop or after 20 s.


Small tech debt, edge cases, or minor bugs noticed in passing. Not blocking anything.

### UI & frontend
(empty)

### Backend & infrastructure
(empty)

### Not tested yet
- Mid-brew `@TS` / machine switched off in the MIDDLE of a brew: only verified against a fake dongle (a real brew was verified end to end on 2026-11-19, see below)
- Deliberately blocked machine (no water / no beans) to see what the machine itself pushes and whether the pre-brew check matches reality

### Verified on the real machine (2026-11-19, first brew with the new code)
- Espresso 45 ml through the GUI: confirm dialog -> cards locked -> ack in 166 ms -> "Brewing started!" -> heating 57->60 C (~16 s at 0%) -> 10..100% in ~14 s -> done, 32 s total; every `@TV` handled 50 ms after arrival (was 300 ms). Cards unlocked afterwards.
- The dongle sent `@TS` 13 s after completion; the app noticed in ~110 ms and reconnected in 2.5 s (first attempt got `Connection reset by peer` during `@HP` because the dongle still held the old session; the 2 s backoff retry succeeded). Old code needed ~30 s.
- During the heating phase the machine pushes 5-byte `@TV:21028F0x08` messages (byte 3 counts 01->08) that the app ignores; could drive a real "heating" progress.

### External
(empty)
