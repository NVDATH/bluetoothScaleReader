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
