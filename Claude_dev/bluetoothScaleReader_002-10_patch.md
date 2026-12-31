@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/settings.py | TEMP button for the M130 test
@@@ OLD
		# Translators: a button that writes a report about a device, to send to the developer.
@@@ NEW
		# TEMP: connection test of one device.
		helper.addItem(wx.Button(self, label="TEMP: test &M130 connection")).Bind(
			wx.EVT_BUTTON, lambda evt: m130test.start())
		# Translators: a button that writes a report about a device, to send to the developer.
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/settings.py | TEMP import
@@@ OLD
from .profiles import isTested
@@@ NEW
from .profiles import isTested
from . import m130test
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/m130test.py | TEMP test module
@@@ FILE
# -*- coding: utf-8 -*-
"""TEMP: try several ways to connect to the M130 and record what it sends."""

import asyncio
import os
import threading
import time

import api
import tones
import ui
import wx

from . import store

_NAME = "M130"
_SERVICE = "0000ffb0-0000-1000-8000-00805f9b34fb"
_FIND_TIMEOUT = 20
_CONNECT_TIMEOUT = 25
_LISTEN = 30  # for each of the two distances
# (description, pass the address text, keep scanning, options of BleakClient)
_WAYS = (
	("found device", False, False, {}),
	("address only", True, False, {}),
	("scan kept running", False, True, {}),
	("public address", False, False, {"winrt": {"address_type": "public"}}),
	("random address", False, False, {"winrt": {"address_type": "random"}}),
	("only service FFB0, not cached", False, False,
		{"services": [_SERVICE], "winrt": {"use_cached_services": False}}),
)
_running = threading.Event()


def _say(text):
	wx.CallAfter(ui.message, text)


def start():
	if _running.is_set():
		ui.message("The test is already running.")
		return
	_running.set()
	ui.message("M130 test started. It can take four minutes. Press the measure button now and then.")
	threading.Thread(target=_run, name="BluetoothScaleReaderM130", daemon=True).start()


def _run():
	lines, result = [f"M130 test {time.strftime('%Y-%m-%d %H:%M:%S')}"], {"connected": False, "count": 0}
	loop = asyncio.new_event_loop()
	try:
		loop.run_until_complete(_tryAll(lines, result))
	except Exception as e:
		lines.append(f"test failed: {type(e).__name__}: {e}")
	finally:
		loop.close()
		_running.clear()
	wx.CallAfter(_finish, lines, result)


def _finish(lines, result):
	path = os.path.join(store.DATA_DIR, "m130-test.txt")
	try:
		os.makedirs(store.DATA_DIR, exist_ok=True)
		with open(path, "w", encoding="utf-8") as f:
			f.write("\n".join(lines) + "\n")
	except OSError:
		ui.message("Test finished, but the file could not be written.")
		return
	api.copyToClip(path)
	ui.message(
		f"Test finished. {'Connected' if result['connected'] else 'Could not connect'}. "
		f"Messages received: {result['count']}. The path of the file is on the clipboard.")


async def _tryAll(lines, result):
	from bleak import BleakClient, BleakScanner
	for number, (name, byAddress, keepScanning, options) in enumerate(_WAYS, 1):
		_say(f"Attempt {number} of {len(_WAYS)}. Press the measure button.")
		scanner, began = None, time.monotonic()
		try:
			device = await BleakScanner.find_device_by_name(_NAME, timeout=_FIND_TIMEOUT)
			if device is None:
				lines.append(f"{number} {name}: not heard")
				continue
			lines.append(f"{number} {name}: heard {device.address} details {getattr(device, 'details', None)!r}")
			if keepScanning:
				scanner = BleakScanner()
				await scanner.start()
			began = time.monotonic()
			target = device.address if byAddress else device
			async with BleakClient(target, timeout=_CONNECT_TIMEOUT, **options) as client:
				result["connected"] = True
				lines.append(f"{number} {name}: connected after {time.monotonic() - began:.1f} s")
				await _listen(client, lines, result)
			return
		except Exception as e:
			lines.append(f"{number} {name}: failed after {time.monotonic() - began:.1f} s: {type(e).__name__}: {e}")
			if result["connected"]:
				return
		finally:
			if scanner is not None:
				await scanner.stop()
		await asyncio.sleep(2)


async def _listen(client, lines, result):
	start = time.monotonic()

	def onData(sender, data):
		result["count"] += 1
		lines.append(f"  {time.monotonic() - start:6.1f} {sender.uuid} {bytes(data).hex()}")
		wx.CallAfter(tones.beep, 880, 60)

	for service in client.services:
		lines.append(f"service {service.uuid}")
		for char in service.characteristics:
			lines.append(f"  characteristic {char.uuid} {','.join(char.properties)}")
	for service in client.services:
		for char in service.characteristics:
			if "notify" in char.properties or "indicate" in char.properties:
				try:
					await client.start_notify(char, onData)
					lines.append(f"  subscribed {char.uuid}")
				except Exception as e:
					lines.append(f"  subscribe failed {char.uuid}: {type(e).__name__}: {e}")
	for which in ("first", "second"):
		_say(f"Connected. Measure the {which} distance now, two or three times.")
		lines.append(f"  -- {which} distance from {time.monotonic() - start:.1f}")
		await asyncio.sleep(_LISTEN)
@@@ END
