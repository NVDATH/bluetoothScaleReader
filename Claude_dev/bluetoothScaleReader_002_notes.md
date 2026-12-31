Round: 002

# Bluetooth Scale Reader - project notes

## 1. Project facts
- Add-on ID `bluetoothScaleReader`; display name "Bluetooth Scale Reader". `manifest.ini` still says version 0.2.1 although the user calls the source 040 and later.
- NVDA 2026.3.0 minimum, tested 2026.3.3. Patches are checked with the user's patcher under Python 2.7.
- Repository: https://github.com/NVDATH/bluetoothScaleReader. Reports by email: nvdainth@gmail.com.
- Layout: `manifest.ini`, `globalPlugins/bluetoothScaleReader/`:
  `__init__`, `session`, `window`, `dialogs`, `settings`, `store`, `scanner`, `target`, `profiles`,
  `xiaomi`, `xiaomiDialog`, `xiaomi_cloud`, `custom`, `gatt`, `diagnostics`, `diagnosticsDialog`, `importDialog`.
- No test folder; checks so far were temporary scripts with stand-in NVDA/wx modules.
- Code and UI strings in English only. Replies in Thai.
- Users may be blind: never ask them to read a device screen.
- Hide and disable controls that have no effect at the current step.
- Device wording: "device" in general text; "scale", "thermometer", "monitor" only for that type.

## 2. Decisions and failed approaches
- One add-on for all device types during development; rename or split is decided at publish time.
- NVDA submenu: Read (device submenu), History, Settings. Read follows the order of the settings list.
- Gestures only for use outside the add-on window: toggle reading (twice: device menu), speak current value, tare.
- Device list: Ctrl+Up/Down, F2, Delete (default No), context menu with checkable default.
- Moving a list row: change only unfocused rows, otherwise NVDA speaks twice.
- Software tare exists because some scales have no tare button or it is hard to press.
- A value of 0 or below never replaces the last saved weight.
- Heart rate from Wear OS ("Heart for Bluetooth", Lukas the Coder): the address changes and the app advertises no usable name, so matching only by address failed. The beacon often needs a restart; cause unknown.
- Xiaomi S200/S400: bindkey from Mi Cloud (own sign-in file, key stored with DPAPI). AES-CCM is pure Python, tested against xiaomi-ble packets.
- IBT-2X is read from advertisements (layout from ble_monitor, MIT), not by connecting.
- Diagnostics run inside the add-on, not in phone apps (the PC's Bluetooth is what matters).
- Report: supported devices are offered for adding; GitHub/email text holds only what is reported, no instructions.
- AI route: the report ends with a prompt (one heading and code block per value); import is data only, field by field, tried on the report before saving.
- Support labels: "Tested" only after a real test; related models may later be labelled as likely by inference. Tested: miScale, reflex, heartRate.
- ReFleX (SC02) does not accept a connection in the diagnostics (device not found); advertisements are enough.
- The `nvda-addon-dev` skill in chat 001 had no `@@@ FILE` block, so new files were sent as separate files.

## 3. Current handoff
Goal: test the new report/import flow, then each ordered device as it arrives.

Upload again: the whole `globalPlugins/bluetoothScaleReader/` folder and `manifest.ini`.

Delivered in chat 001 and status reported by the user:
- Tare, speak current value, keep last weight: in source 040.
- Xiaomi cloud files and patch, sign-out patch: installed; cloud flow not yet tested with a scale.
- IBT-2X patch: no test yet (device not arrived).
- Menu, gestures, device list, menu order: confirmed OK.
- Diagnostics, report UI, send buttons (finally as a full `diagnosticsDialog.py`): working.
- Offer to add a supported device (`offer-add_patch.md` + dialog): passed.
- Import feature (`import_patch.md`; new `custom.py`, `gatt.py`, `importDialog.py`; new `diagnostics.py`, `diagnosticsDialog.py`): no status yet.

Temporary diagnostic code in the source: none.

Tests still to run:
- ReFleX: report with two known weights, ask an AI, Import, check the values and reading; then delete and add it again normally.
- YHW-6 (expected first): connection report, then import of a notification profile.
- IBT-2X: found by Add device, both probes, target alert, stays on.
- S400: sign-in, device list filter, bindkey, weight matches the scale.
- M120 Pro (expected last): report and import.

Next steps:
- History with several values per measurement (after real data).
- Fix the heart rate connection race (stop before the worker is ready leaves it connected); `gatt.py` shows a safe pattern.
- Button from Add device to the report when nothing is found.
- Before publishing: Thai translation, version number, documentation, name or split.
