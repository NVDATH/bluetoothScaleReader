@@@ PATCH 1/17 | buildVars.py | Add-on information
@@@ OLD
addon_info = AddonInfo(
	# add-on Name/identifier, internal for NVDA
	addon_name="btBatterytics",
	# Add-on summary/title, usually the user visible name of the add-on
	# Translators: Summary/title for this add-on
	# to be shown on installation and add-on information found in add-on store
	addon_summary=_("BT-Batterytics"),
	# Add-on description
	# Translators: Long description to be shown for this add-on on add-on information from add-on store
	addon_description=_(
		"BT-Batterytics reports the battery level of your Bluetooth devices, remembers how long each device lasts between two recharges, and shows statistics about it. It is a modified version of BlueToothBatteryReport by haitun001 and cary-rowen.\n"
		"\n"
		"Battery report\n"
		"Press NVDA+Alt+B (NVDA+Shift+B on a computer with no battery, such as a desktop PC) to hear the battery level of every Bluetooth device that Windows can read it from. Press twice to copy the report, three times to open the settings. You choose which devices are reported and whether the connection type, the connection time and the audio volume are included.\n"
		"\n"
		"Statistics\n"
		"The add-on measures how long each device is connected between two recharges. The statistics window shows, for every device and every cycle, the connected time, the battery used, the drain rate, the average volume, the estimated runtime on a full charge, the trend and the estimated time left. You can name devices, write notes for cycles, choose the columns, and export to the clipboard or a file (text, Markdown, CSV, JSON, HTML) with notes that explain the values. Open it from the settings, or assign a key to it in the Input Gestures dialog.\n"
		"\n"
		"Alerts\n"
		"Each device can have its own alerts: low battery, battery level drops, connects and disconnects, and the charging case of true wireless earbuds. They can be spoken, played as a beep, or played as sound files that you can replace.\n"
		"\n"
		"For your own analysis, the battery level and volume of each device can also be recorded in a file of its own. Everything is set in NVDA settings, in the BT-Batterytics category. The data stays on your computer, in the NVDA configuration folder.\n"
		"\n"
		"Credits: the ideas and the testing with NVDA are by NVDATH. All the code modifications were written by Claude, an AI assistant made by Anthropic, following the instructions of NVDATH.",
	),
	# version
	addon_version="2.0.0",
	# Brief changelog for this version
	# Translators: what's new content for the add-on version to be shown in the add-on store
	addon_changelog=_(
		# CHANGELOG-START
        """This version brings together everything since 1.0.0: a data folder, optional detailed readings, the audio volume of the devices, notes at the end of the exports, a faster report, and many improvements of the statistics window.

### Data and detailed readings

- All the data is now in a folder of its own, `btBatterytics`, in the NVDA configuration folder. The records file of version 1.0.0 is moved into it (as `usage.json`) the first time the add-on runs. The file saved under the former name of the add-on is still copied, and left as it is.
- Optional detailed readings (off by default): the battery level of each device is written to a file of its own, in JSON Lines, in the `readings` folder. The file is named after the device as you see it (the name you gave it, else the name Windows gave), and follows the device when it is renamed. A line is written when the level or the connection status changes, when a recharge is detected, or after half an hour with no change, so the files stay small. Readings older than a number of days are deleted (90 by default, 0 keeps them all). Deleting a device in the statistics deletes its file too.
- The settings have a check box for the readings, the number of days, the space the readings use, and a button that opens the data folder.

### Audio volume

- The volume of the audio output of each device (headphones, speakers) and whether it is muted are read in the background and matched to the device by its name. Nothing has to be installed: NVDA brings what is needed.
- A new option, Show the audio volume of devices, says the volume in the report (off by default).
- The average volume of each cycle is kept, and shown in the new Volume (avg) column of both statistics lists. The lowest and the highest volume of each cycle are kept for the exports with detailed values. The detailed readings hold the volume and the mute state too.

### Statistics and exports

- Exports end with notes that explain how the values were measured and what they cannot tell, so that the people and the AI tools that analyse them know the conditions. They can be turned off in the Export menu (Include notes about the values).
- Export: Control+E exports the current device and Control+Shift+E all the rows of the list. The Export menu opens with the choice of the key checked, and the current device is the default in the context menu.
- A recharge is now detected when the battery rises at least 22 points above the lowest level of the cycle (it was 15), so that a level that jumps up by 20 points for a while and comes back does not split a cycle in two.
- A finished cycle can be moved with Control+Shift+Up and Control+Shift+Down whatever the sort of the cycles. The sort becomes Manual by itself and keeps the order that was shown, for every device. Choosing Manual in the Sort menu also keeps the order in use for the cycles. Devices still need the manual sort of the devices.
- Notes for cycles: Cycle note... in the context menu of the cycle list, or Control+Shift+N, writes a note for a finished cycle or for the cycle in progress. The notes are shown in a new Note column, which is added the first time a note is written, and they are copied and exported with the other columns.
- The estimates are steadier: the cycle in progress is estimated only after the battery went down by 20 points (10 for the finished cycles), and the full charge estimate and the trend count each cycle in proportion to the battery points it used.
- A dip of the reported level that comes back at once (for example 70%, 60%, 70%) no longer counts as the lowest level of the cycle: a lower level counts when it is read twice in a row, or just before a recharge.

### Alerts

- The sounds of alerts that come close wait for each other, and the speech of an alert that opens a window is given after the window, so that the window does not cancel it. With the logging level Debug, each alert adds a line to the NVDA log.

### Speed

- The report is faster. The check in the background (every few minutes) makes the list of the devices of Windows, which takes most of the time of a scan, and the report uses it again: the battery levels and the connection status are always read again. A Classic device that is paired or removed is noticed at once, but a Bluetooth LE device that was just paired can be missing from the report until the next check.
- The report reads the volume again only when it says the volume. The names of the audio outputs are kept for ten minutes.
- The checks of the connections (every few seconds) no longer read the volumes or the list of devices again.
- The interval of the background check of the battery levels can be set in the settings, from 1 to 10 minutes (5 by default).""",
        # CHANGELOG-END
	),
	# Author(s)
	addon_author="NVDATH, based on BlueToothBatteryReport by haitun001 and cary-rowen",
	# URL for the add-on documentation support
	addon_url="https://github.com/NVDATH/BT-Batterytics",
	# URL for the add-on repository where the source code can be found
	addon_sourceURL="https://github.com/NVDATH/BT-Batterytics",
	# Documentation file name
	addon_docFileName="readme.html",
	# Minimum NVDA version supported (e.g. "2019.3.0", minor version is optional)
	addon_minimumNVDAVersion="2025.1.0",
	# Last NVDA version supported/tested (e.g. "2024.4.0", ideally more recent than minimum version)
	addon_lastTestedNVDAVersion="2026.3.2",
	# Add-on update channel (default is None, denoting stable releases,
	# and for development releases, use "dev".)
	# Do not change unless you know what you are doing!
	addon_updateChannel=None,
	# Add-on license such as GPL 2
	addon_license="GPL 2",
	# URL for the license document the ad-on is licensed under
	addon_licenseURL="https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",
)
@@@ NEW
addon_info = AddonInfo(
	# add-on Name/identifier, internal for NVDA
	addon_name="bluetoothScaleReader",
	# Add-on summary/title, usually the user visible name of the add-on
	# Translators: Summary/title for this add-on
	# to be shown on installation and add-on information found in add-on store
	addon_summary=_("Bluetooth Scale Reader"),
	# Add-on description
	# Translators: Long description to be shown for this add-on on add-on information from add-on store
	addon_description=_("Reads Bluetooth Low Energy scales, thermometers, heart rate monitors and distance meters aloud, and keeps a history with notes."),
	# version
	addon_version="0.3.0",
	# Brief changelog for this version
	# Translators: what's new content for the add-on version to be shown in the add-on store
	addon_changelog=_(
		# CHANGELOG-START
        """- Reads body and kitchen scales, thermometers, heart rate monitors and a distance meter aloud.
- Targets with sounds, tare for kitchen scales, and a workout timer for heart rate.
- Body composition for the Xiaomi S400, with several users and sync from the Xiaomi account.
- History by year, month and day, with notes.
- Report an unsupported device, and import its settings.""",
        # CHANGELOG-END
	),
	# Author(s)
	addon_author="NVDATH <nvdainth@gmail.com>",
	# URL for the add-on documentation support
	addon_url="https://github.com/NVDATH/bluetoothScaleReader",
	# URL for the add-on repository where the source code can be found
	addon_sourceURL="https://github.com/NVDATH/bluetoothScaleReader",
	# Documentation file name
	addon_docFileName="readme.html",
	# Minimum NVDA version supported (e.g. "2019.3.0", minor version is optional)
	addon_minimumNVDAVersion="2026.3.0",
	# Last NVDA version supported/tested (e.g. "2024.4.0", ideally more recent than minimum version)
	addon_lastTestedNVDAVersion="2026.3.3",
	# Add-on update channel (default is None, denoting stable releases,
	# and for development releases, use "dev".)
	# Do not change unless you know what you are doing!
	addon_updateChannel=None,
	# Add-on license such as GPL 2
	addon_license="GPL 2",
	# URL for the license document the ad-on is licensed under
	addon_licenseURL="https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",
)
@@@ END

@@@ PATCH 2/17 | manifest.ini | Manifest 0.3.0
@@@ OLD
name = bluetoothScaleReader
summary = "Bluetooth Scale Reader"
description = """Reads Bluetooth LE body and kitchen scales aloud, keeps a history with notes."""
author = "Bluetooth Scale Reader developers"
version = 0.2.1
minimumNVDAVersion = 2026.3.0
lastTestedNVDAVersion = 2026.3.3
@@@ NEW
name = bluetoothScaleReader
summary = "Bluetooth Scale Reader"
description = """Reads Bluetooth Low Energy scales, thermometers, heart rate monitors and distance meters aloud, and keeps a history with notes."""
author = "NVDATH <nvdainth@gmail.com>"
url = https://github.com/NVDATH/bluetoothScaleReader
version = 0.3.0
docFileName = readme.html
minimumNVDAVersion = 2026.3.0
lastTestedNVDAVersion = 2026.3.3
@@@ END

@@@ PATCH 3/17 | pyproject.toml | Project name
@@@ OLD
name = "btBatterytics"

@@@ NEW
name = "bluetoothScaleReader"

@@@ END

@@@ PATCH 4/17 | pyproject.toml | Project description
@@@ OLD
description = "BT-Batterytics: Bluetooth battery levels, connection times and statistics for NVDA"
@@@ NEW
description = "Bluetooth Scale Reader: Reads Bluetooth Low Energy scales, thermometers, heart rate monitors and distance meters aloud, and keeps a history with notes."
@@@ END

@@@ PATCH 5/17 | pyproject.toml | Do not require a license file
@@@ OLD
license = {file = "COPYING.TXT"}

@@@ NEW

@@@ END

@@@ PATCH 6/17 | pyproject.toml | Repository URL
@@@ OLD
Repository = "https://github.com/NVDATH/BT-Batterytics"
@@@ NEW
Repository = "https://github.com/NVDATH/bluetoothScaleReader"
@@@ END

@@@ PATCH 7/17 | pyproject.toml | No test group
@@@ OLD
# Tests
test = [
	"pytest==8.4.2",
]

@@@ NEW

@@@ END

@@@ PATCH 8/17 | pyproject.toml | No test group in dev
@@@ OLD
	{ include-group = "test" },

@@@ NEW

@@@ END

@@@ PATCH 9/17 | pyproject.toml | No pytest options
@@@ OLD

[tool.pytest.ini_options]
testpaths = ["tests"]
# The add-on is imported as globalPlugins would do it: the package btBatterytics, without NVDA.
pythonpath = ["addon/globalPlugins"]
@@@ NEW

@@@ END

@@@ PATCH 10/17 | .github/workflows/build_addon.yml | No test step
@@@ OLD
    # The tests need no NVDA: they use stubs of its modules (see tests/conftest.py).
    - name: Tests
      run: uv run pytest


@@@ NEW

@@@ END

@@@ PATCH 11/17 | .github/workflows/notify_translators.yml | Template file name
@@@ OLD
git add btBatterytics.pot buildVars.py
@@@ NEW
git add bluetoothScaleReader.pot buildVars.py
@@@ END

@@@ PATCH 12/17 | .github/workflows/notify_translators.yml | Translators of this add-on
@@@ OLD
            const assignees = [
              "NVDATH",
              "ninhhoang205",
              "ana-giselle-ar86",
              "George-br",
              "EdilbertoFonseca",
            ];

@@@ NEW
            const assignees = [
              "NVDATH",
            ];

@@@ END

@@@ PATCH 13/17 | .github/workflows/notify_translators.yml | Template URL
@@@ OLD
/btBatterytics.pot`;
@@@ NEW
/bluetoothScaleReader.pot`;
@@@ END

@@@ PATCH 14/17 | scripts/sync_changelog.py | English comments and messages
@@@ OLD
#!/usr/bin/env python3
"""sync_changelog.py

ดึงข้อความจาก changelog.md แล้วเขียนทับค่า addon_changelog ใน buildVars.py
ให้เป็น string literal ตรงๆ (เพื่อให้ xgettext จับ string นี้เข้า .pot ได้)

โหมดการทำงาน:
- ถ้ามี env var CHANGELOG_VERSION (หรือรันตอน push tag v*.*.*) จะดึงเฉพาะ
  หัวข้อ "## <version>" ที่ตรงกับ VERSION นั้น (logic เดียวกับ step
  "Extract Changelog" เดิมใน build_addon.yaml)
- ถ้าไม่มี VERSION ระบุ (เช่นตอนรันแบบ workflow_dispatch/push ปกติ
  ก่อนตัดสินใจ tag เวอร์ชัน) จะดึง "หัวข้อบนสุด" ของไฟล์แทน
  (เหมาะกับช่วง sync เพื่อแจ้งนักแปลก่อนออก release จริง)

ใช้งาน:
    python scripts/sync_changelog.py                # เอาหัวข้อบนสุด
    CHANGELOG_VERSION=2026.9.3 python scripts/sync_changelog.py  # ระบุเวอร์ชัน
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "changelog.md"
BUILD_VARS = ROOT / "buildVars.py"

START_MARK = "# CHANGELOG-START"
END_MARK = "# CHANGELOG-END"


def get_version_from_ref() -> str | None:
	"""เลียนแบบ VERSION=${GITHUB_REF#refs/tags/v} จาก workflow เดิม"""
	ref = os.environ.get("GITHUB_REF", "")
	if ref.startswith("refs/tags/v"):
		return ref[len("refs/tags/v") :]
	return None


def get_section_by_version(text: str, version: str) -> str:
	"""เหมือน: sed -n "/^## $VERSION/,/^## /p" changelog.md | sed '1d;$d'"""
	pattern = re.compile(
		rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)",
		flags=re.MULTILINE | re.DOTALL,
	)
	match = pattern.search(text)
	if not match:
		raise SystemExit(f"ไม่พบหัวข้อ '## {version}' ใน changelog.md")
	return match.group(1).strip()


def get_topmost_section(text: str) -> str:
	parts = re.split(r"^## .*$", text, flags=re.MULTILINE)
	if len(parts) < 2:
		raise SystemExit("ไม่พบหัวข้อ '## ' ใน changelog.md")
	return parts[1].strip()


def inject(build_vars_text: str, changelog_body: str) -> str:
	safe_body = changelog_body.replace('"""', '\\"\\"\\"')
	pattern = re.compile(
		re.escape(START_MARK) + r".*?" + re.escape(END_MARK),
		flags=re.DOTALL,
	)
	# The trailing comma is written here: the add-trailing-comma hook of the project adds it anyway, and
	# the next run of this script would remove it again.
	replacement = f'{START_MARK}\n        """{safe_body}""",\n        {END_MARK}'
	new_text, count = pattern.subn(replacement, build_vars_text)
	if count == 0:
		raise SystemExit(f"ไม่พบ marker {START_MARK} ... {END_MARK} ใน buildVars.py")
	return new_text


def main() -> None:
	changelog_text = CHANGELOG.read_text(encoding="utf-8")

	version = os.environ.get("CHANGELOG_VERSION") or get_version_from_ref()
	if version:
		body = get_section_by_version(changelog_text, version)
		print(f"ดึง changelog ของเวอร์ชัน {version}")
	else:
		body = get_topmost_section(changelog_text)
		print("ไม่พบ VERSION ที่ระบุ — ใช้หัวข้อบนสุดของ changelog.md แทน")

	build_vars_text = BUILD_VARS.read_text(encoding="utf-8")
	BUILD_VARS.write_text(inject(build_vars_text, body), encoding="utf-8")
	print("อัปเดต addon_changelog ใน buildVars.py เรียบร้อยแล้ว")


if __name__ == "__main__":
	sys.exit(main())
@@@ NEW
#!/usr/bin/env python3
"""Copy a section of changelog.md into addon_changelog of buildVars.py.

The text is written as a string literal, so that xgettext puts it in the .pot file.
The section is the one of CHANGELOG_VERSION or of the pushed tag, else the topmost one.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "changelog.md"
BUILD_VARS = ROOT / "buildVars.py"

START_MARK = "# CHANGELOG-START"
END_MARK = "# CHANGELOG-END"


def get_version_from_ref() -> str | None:
	ref = os.environ.get("GITHUB_REF", "")
	if ref.startswith("refs/tags/v"):
		return ref[len("refs/tags/v") :]
	return None


def get_section_by_version(text: str, version: str) -> str:
	pattern = re.compile(
		rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)",
		flags=re.MULTILINE | re.DOTALL,
	)
	match = pattern.search(text)
	if not match:
		raise SystemExit(f"No '## {version}' heading in changelog.md")
	return match.group(1).strip()


def get_topmost_section(text: str) -> str:
	parts = re.split(r"^## .*$", text, flags=re.MULTILINE)
	if len(parts) < 2:
		raise SystemExit("No '## ' heading in changelog.md")
	return parts[1].strip()


def inject(build_vars_text: str, changelog_body: str) -> str:
	safe_body = changelog_body.replace('"""', '\\"\\"\\"')
	pattern = re.compile(
		re.escape(START_MARK) + r".*?" + re.escape(END_MARK),
		flags=re.DOTALL,
	)
	# With the trailing comma, so that the add-trailing-comma hook leaves it alone.
	replacement = f'{START_MARK}\n        """{safe_body}""",\n        {END_MARK}'
	# A function, so that backslashes in the changelog are kept as they are.
	new_text, count = pattern.subn(lambda _match: replacement, build_vars_text)
	if count == 0:
		raise SystemExit(f"No {START_MARK} ... {END_MARK} markers in buildVars.py")
	return new_text


def main() -> None:
	changelog_text = CHANGELOG.read_text(encoding="utf-8")

	version = os.environ.get("CHANGELOG_VERSION") or get_version_from_ref()
	if version:
		body = get_section_by_version(changelog_text, version)
		print(f"Using the changelog of version {version}")
	else:
		body = get_topmost_section(changelog_text)
		print("No version given, using the topmost section of changelog.md")

	build_vars_text = BUILD_VARS.read_text(encoding="utf-8")
	BUILD_VARS.write_text(inject(build_vars_text, body), encoding="utf-8")
	print("addon_changelog in buildVars.py was updated")


if __name__ == "__main__":
	sys.exit(main())
@@@ END

@@@ PATCH 15/17 | readme.md | Readme for 0.3.0
@@@ OLD
# Bluetooth Scale Reader for NVDA

An open-source NVDA add-on that reads measurements from Bluetooth Low Energy (BLE) body and kitchen scales aloud in real time and keeps a local weight history with notes.

## Features

- **Real-time Speech & Audio Cues:** Speaks live weight changes for kitchen scales and announces settled weights with audio beeps for body scales.
- **No Pairing Required:** Uses NVDA's built-in BLE scanner to read scale advertisements directly without clunky, inaccessible mobile apps.
- **Weight History & Notes:** Automatically logs body scale readings (and manually saves kitchen scale readings) to an Excel-compatible CSV file (`history.csv`) with customizable notes.
- **Multi-Scale Management:** Save multiple scales, rename them, and set a default device.

## Supported Scales

- **Body Scales:**
  - Xiaomi Mi Smart Scale (`0x181D`)
  - Xiaomi Mi Body Composition Scale 2 (`0x181B`)
- **Kitchen Scales:**
  - ReFleX 500g Smart Food Scale (SC02)

*(More scale profiles are planned! Contributions and BLE advertisement logs are welcome.)*

## Notes

- **Xiaomi S400 measuring time:** the scale sends the weight only after it has finished measuring. Heart rate measurement takes about half of that time. If you do not need the heart rate, turn it off in the Xiaomi Home app (scale page, Settings). Only the first account bound to the scale can change it, and the app must be connected to the scale.

## Requirements

- **NVDA:** Version 2026.3.0 or later
- **OS:** Windows 10 / 11 with Bluetooth Low Energy (BLE) support

## Usage & Shortcuts

Access the add-on via **NVDA Menu -> Tools -> Bluetooth Scale Reader**, or assign custom shortcuts in **Preferences -> Input Gestures -> Bluetooth Scale Reader**:

- **Start or stop reading the default scale**
- **Repeat the last weight**
- **Save the last kitchen weight with a note**
- **Open the weight history**

## License

This project is licensed under the GNU General Public License v2.0 (GPL-2.0) — see the `LICENSE` file for details.
@@@ NEW
# Bluetooth Scale Reader for NVDA

Reads measurements from Bluetooth Low Energy (BLE) devices aloud and keeps a history with notes. It works with scales, thermometers, heart rate monitors and a distance meter, without pairing and without a phone app.

## Requirements

- NVDA 2026.3 or later.
- Windows 10 or 11 with Bluetooth Low Energy.

## Supported devices

"Tested" means the device was checked with this add-on.

- Xiaomi Mi Smart Scale and Mi Body Composition Scale: tested.
- Xiaomi Body Composition Scale S400: tested. The S200 is read the same way but was not tested.
- ReFleX 500 g kitchen scale (SC02): tested.
- Heart rate monitors with the standard Bluetooth heart rate service, including watch apps that send it: tested.
- Two probe iBBQ thermometers such as the Inkbird IBT-2X: tested.
- Thermometers with the standard Bluetooth health thermometer service, such as the Yuwell YHW-6: not yet tested.
- Mileseey M130 distance meter: not yet tested.

## Getting started

1. Open the NVDA menu, then Tools, Bluetooth Scale Reader, Settings.
2. Press Add device, turn the device on and use it. Choose it when it is found and give it a name.
3. Read it from Tools, Bluetooth Scale Reader, Read.

In the list of devices, F2 renames, Delete removes, and Control+Up or Control+Down changes the order. The context menu has the same commands and sets the default device.

### Xiaomi S200 and S400

These scales encrypt their data. Press Add Xiaomi scale, then Get scales from the account, and sign in to Xiaomi in the browser. The scale must already be in the Xiaomi Home app of that account.

To get body composition, press Users and add each person with the user number set in Xiaomi Home, the height, birth date and sex. These values are estimates, not medical measurements.

## Commands

No keys are assigned. Assign them in NVDA menu, Preferences, Input gestures, category Bluetooth Scale Reader.

- Open or close the reading window. Press twice to choose a device.
- Speak the current weight, or the last reading.
- Set the weight on the kitchen scale as zero (tare).

## The reading window

- Body scales: one weighing is read and saved to the history. You can then add a note.
- Kitchen scales: the weight is read while it changes. You can set a target and set zero. Press Save to keep a value.
- Thermometers: set a target temperature. With two probes, each probe is announced when it reaches the target, from below or above.
- Heart rate: choose which values are shown and spoken, set a workout timer and regular alerts. You are asked whether to save the session when it ends.
- Distance meter: each measurement is spoken. Press Save to keep it.

## History

Open it from the Tools menu or the settings. Records are grouped by year, month and day. Enter opens a group, Backspace goes back, Delete removes a record and Control+C copies a row. You can filter by type and user, edit notes and see all values of a record.

Sync from Xiaomi (or F5) gets the weighings of the users you added from your Xiaomi account. A record you deleted here comes back at the next sync while the account still has it.

## Devices that are not supported

In the settings, press Report an unsupported or failing device and follow the steps. You can send the report on GitHub or by email.

You can also give the report file to an AI, copy its answer, then in Add device press Import device settings and Paste whole answer. Check the values it reads before you accept them.

## Your data

The history, the notes and the settings stay in the folder bluetoothScaleReader of the NVDA configuration folder. The Xiaomi sign-in and the bindkeys are encrypted for your Windows user. The add-on contacts Xiaomi only when you use the Xiaomi commands.

A report holds the Bluetooth address of the device and measured values. GitHub issues are public.

## Known limitations

- The Xiaomi S400 sends the weight after it finished measuring, about 20 seconds with heart rate and 10 seconds without. You can turn heart rate off in Xiaomi Home.
- The Mileseey M130 may fail to connect on some computers.

## Credits and license

- Body composition formulas: [bodymiscale](https://github.com/dckiller51/bodymiscale) (Apache License 2.0).
- Xiaomi data formats: [xiaomi-ble](https://github.com/Bluetooth-Devices/xiaomi-ble) and [SmartScaleConnect](https://github.com/AlexxIT/SmartScaleConnect).
- Thermometer data format: [ble_monitor](https://github.com/custom-components/ble_monitor).

This add-on is licensed under the GNU General Public License, version 2 or later.
@@@ END

@@@ PATCH 16/17 | globalPlugins/bluetoothScaleReader/diagnosticsDialog.py | Unused variable that fails the lint
@@@ OLD
				gattText = []

@@@ NEW

@@@ END

@@@ PATCH 17/17 | repo:changelog.md | Changelog
@@@ FILE
## 0.3.0

- Reads body and kitchen scales, thermometers, heart rate monitors and a distance meter aloud.
- Targets with sounds, tare for kitchen scales, and a workout timer for heart rate.
- Body composition for the Xiaomi S400, with several users and sync from the Xiaomi account.
- History by year, month and day, with notes.
- Report an unsupported device, and import its settings.
@@@ END
