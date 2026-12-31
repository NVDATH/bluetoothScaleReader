Round: 003

# Bluetooth Scale Reader - project notes

## 1. Project facts
- Add-on ID `bluetoothScaleReader`; display name "Bluetooth Scale Reader". `manifest.ini` still says 0.2.1; the developer considers it 0.3 and will change the number.
- NVDA 2026.3.0 minimum, tested 2026.3.3. Patches are checked with the user's patcher under Python 2.7.
- Repository: https://github.com/NVDATH/bluetoothScaleReader (code under `addon/`, `readme.md` at the root, not part of the source bundle). Reports by email: nvdainth@gmail.com.
- Layout: `manifest.ini`, `globalPlugins/bluetoothScaleReader/`:
  `__init__`, `session`, `window`, `dialogs`, `historyDialog`, `settings`, `store`, `scanner`, `target`, `profiles`,
  `body`, `xiaomi`, `xiaomiDialog`, `xiaomi_cloud`, `xiaomi_history`, `custom`, `gatt`, `diagnostics`, `diagnosticsDialog`, `importDialog`.
- No test folder; checks were temporary scripts with stand-in NVDA/wx modules.
- Code and UI strings in English only. Replies in Thai.
- Testing steps must work with speech only: never ask to read a device screen or a visual result on a phone or web page.
- To probe a device, build a temporary button in the add-on; do not ask to install other apps or use browser developer tools.
- Hide and disable controls that have no effect at the current step.
- Device wording: "device" in general text; "scale", "thermometer", "monitor" only for that type.
- Publishing, naming, splitting or merging add-ons is planned by the developer; leave it alone. Each add-on must work fully first.

## 2. Decisions and failed approaches
- One add-on for all device types during development.
- NVDA submenu: Read (device submenu), History, Settings. Read follows the order of the settings list.
- Gestures only for use outside the add-on window: toggle reading (twice: device menu), speak current value, tare.
- Device list: Ctrl+Up/Down, F2, Delete (default No), context menu with checkable default.
- Moving a list row: change only unfocused rows, otherwise NVDA speaks twice.
- A value of 0 or below never replaces the last saved weight.
- Heart rate from Wear OS ("Heart for Bluetooth"): the address changes and no usable name, so any standard heart rate advert is accepted. Heart rate and notify devices share `gatt.NotifyConnection`.
- Closing the heart rate window while it asks to save is vetoed; on add-on unload the session is saved without asking.
- "Tested" only after a real test through this add-on. Tested: miScale, reflex, heartRate, xiaomiScale (S400; S200 shares the id, untested), ibbq2.
- Xiaomi S400: two packets per weighing (weight, heart rate, impedance; then the other impedance). Weight is spoken at once; wait 5 s for the second.
- S400 measuring takes about 20 s with heart rate, 10 s without (turned off in Xiaomi Home). Hardware limit, noted in the readme.
- Body composition formulas from dckiller51/bodymiscale (Apache 2.0); they matched the Xiaomi cloud values. Apache 2.0 needs GPL 2 "or later"; readme and buildVars say GPL 2.
- Scale users 1-5 are set in Xiaomi Home; the add-on keeps name, height, birth date, sex per number.
- Xiaomi sync (History button, manual): cloud model ms104, region sg works; only users set up in the add-on; matched by user, weight and time (3 min); does not sign the phone app out. Deleted records return on the next sync.
- History is a drill-down list (year, month, day, record), like the user's Mi Fitness dashboard dialog.
- AI route: the prompt asks for one code block of "Name: value" lines; Paste takes only values that fit each field.
- Health Thermometer (2A1C): built-in decoder, also used for imported setups on that characteristic; Fahrenheit is converted to Celsius; special float codes mean out of range or error.
- Probe targets (two or more probes): alert when crossed from either side, no option; the progress bar runs down while cooling. Single value thermometers alert at "target or above".
- Thermometers wait at least 60 s without a signal.
- Mileseey M130: FFB2 sends text such as "1.813m" on the 2nd button press (verified by the user with Wear OS). No target field (unit changes on the device).
- M130 on this PC: every bleak variant and Windows pairing failed (advert connectable, public address; HCI disconnect 0x16, which alone does not prove the cause). Parked. Do not try more code variants; only another PC or adapter would tell more.
- Device report: waits to hear the device, 3 connection attempts, each result written to the report.
- Diagnostics run inside the add-on, not in phone apps.

## 3. Current handoff
Goal: test the last patches; then the remaining items below.

Upload again: the whole `globalPlugins/bluetoothScaleReader/` folder and `manifest.ini`.

Patches of chat 002, in order, with what the user reported:
- 002-1 bug fixes, distance and single thermometer kinds: applied, no separate report.
- 002-2 to 002-4 S400 body values, users, timing: working (timing lines removed).
- 002-5 to 002-7 cloud test, Xiaomi sync, new History and its settings button: tested, working.
- 002-8 Paste and AI prompt: no report.
- 002-9 report retries: ran (M130 report); 002-10, 002-11 M130 test button: ran.
- 002-12 removes that button and `m130test.py`: no report.
- 002-13 M130 profile, IBT-2X tested, 60 s: no report.
- 002-14 Health Thermometer, out of range, rising and falling targets: no report.
- 002-15 progress bar runs down: no report.
- `readme.md` sent as a whole file (device list, notes, known limitations): no report.

Temporary diagnostic code in the source: none.

To confirm:
- The user mentioned raising `_SIGNAL_TIMEOUT` to 60; unknown whether edited by hand. The patches leave the line at 15.

Tests still to run:
- YHW-6: normal values with the new decoder; hot and cold objects (out of range). If a number or silence, make a report.
- IBT-2X: rising and falling targets and bar sound.
- Heart rate: Wear OS connect, save mid-session then stop; do the two checkbox lists speak their state (binding EVT_CHECKLISTBOX on CustomCheckListBox may stop that).
- S400: a weighing with the phone away, then sync; several users.

Remaining work:
- Button from Add device to the report when nothing is found.
- Report: a step that tells to get the device ready before connecting.
- History with several values per measurement for devices other than S400, if wanted.
- Before publishing (developer decides): Thai translation, documentation (Features and Usage in the readme are old), license line, version.
