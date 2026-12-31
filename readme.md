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
