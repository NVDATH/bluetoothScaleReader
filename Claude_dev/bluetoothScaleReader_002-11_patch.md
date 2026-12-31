@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/m130test.py | Settings of the second test
@@@ OLD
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
@@@ NEW
_ATTEMPTS = 3
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/m130test.py | Say what this test does
@@@ OLD
ui.message("M130 test started. It can take four minutes. Press the measure button now and then.")
@@@ NEW
ui.message("M130 test two started. It can take three minutes. Press the measure button now and then.")
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/m130test.py | Look at the kind of advertisement, then connect on a full one
@@@ OLD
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
@@@ NEW
def _kinds(details):
	"""Kind of the advertisement and of the scan response, as Windows names them."""
	found = []
	for part in ("adv", "scan"):
		args = getattr(details, part, None)
		if args is None:
			found.append(f"{part}=none")
			continue
		kind = getattr(args, "advertisement_type", None)
		found.append(f"{part}={getattr(kind, 'name', kind)}"
			f" connectable={getattr(args, 'is_connectable', 'unknown')}"
			f" address={getattr(getattr(args, 'bluetooth_address_type', None), 'name', 'unknown')}")
	return ", ".join(found)


async def _waitForDevice(lines, seconds, needResponse):
	"""Scan actively; return the device as soon as it is heard well enough, else the last one heard."""
	from bleak import BleakScanner
	ready = asyncio.Event()
	seen, last = set(), [None]

	def onDetected(device, advertisement):
		if (advertisement.local_name or device.name) != _NAME:
			return
		last[0] = device
		details = getattr(device, "details", None)
		text = _kinds(details)
		if text not in seen:
			seen.add(text)
			lines.append(f"  heard: {text}")
		if not needResponse or getattr(details, "scan", None) is not None:
			ready.set()

	scanner = BleakScanner(detection_callback=onDetected, scanning_mode="active")
	await scanner.start()
	try:
		await asyncio.wait_for(ready.wait(), seconds)
	except asyncio.TimeoutError:
		pass
	finally:
		await scanner.stop()
	return last[0]


async def _tryAll(lines, result):
	from bleak import BleakClient
	for number in range(1, _ATTEMPTS + 1):
		_say(f"Attempt {number} of {_ATTEMPTS}. Press the measure button.")
		lines.append(f"attempt {number}")
		began = time.monotonic()
		try:
			device = await _waitForDevice(lines, _FIND_TIMEOUT, True)
			if device is None:
				lines.append("  not heard")
				continue
			wx.CallAfter(tones.beep, 660, 80)
			_say("Heard. Press the measure button now.")
			began = time.monotonic()
			async with BleakClient(device, timeout=_CONNECT_TIMEOUT) as client:
				result["connected"] = True
				lines.append(f"  connected after {time.monotonic() - began:.1f} s")
				await _listen(client, lines, result)
			return
		except Exception as e:
			lines.append(f"  failed after {time.monotonic() - began:.1f} s: {type(e).__name__}: {e}")
			if result["connected"]:
				return
		await asyncio.sleep(2)
@@@ END

