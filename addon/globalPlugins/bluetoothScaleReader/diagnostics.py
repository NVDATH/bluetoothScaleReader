# -*- coding: utf-8 -*-
"""Collect what one Bluetooth LE device sends, for a report. No NVDA imports.

Nothing is written to the device except the standard request for notifications.
"""

import ast
import asyncio
import time

_MAX_PACKETS = 500
_MAX_VALUES = 500
_CONNECT_TIMEOUT = 20
_FIND_TIMEOUT = 15
_ATTEMPTS = 3
_READ_TIMEOUT = 5
_SERIAL_NUMBER = "00002a25-0000-1000-8000-00805f9b34fb"


def _hexDict(data):
	return {key: bytes(value).hex() for key, value in data.items()}


class Collector:
	"""Advertisements seen with the device off (baseline) and then on."""

	def __init__(self):
		self.baseline = set()
		self.devices = {}
		self._start = time.monotonic()

	def startDevicePhase(self):
		self.devices = {}
		self._start = time.monotonic()

	def addBaseline(self, address):
		self.baseline.add(address)

	def add(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		device = self.devices.setdefault(
			address,
			{"address": address, "name": "", "rssi": -999, "count": 0, "packets": {}, "bleDevice": None},
		)
		device["count"] += 1
		device["name"] = name or device["name"]
		if rssi is not None:
			device["rssi"] = max(device["rssi"], rssi)
		device["bleDevice"] = bleDevice or device["bleDevice"]
		key = repr((name, _hexDict(manufacturerData), _hexDict(serviceData), sorted(serviceUuids)))
		packets = device["packets"]
		if key in packets:
			packets[key][1] += 1
		elif len(packets) < _MAX_PACKETS:
			packets[key] = [round(time.monotonic() - self._start, 1), 1]

	def isNew(self, address):
		return address not in self.baseline

	def candidates(self):
		"""New devices first, then the strongest signal."""
		return sorted(self.devices.values(), key=lambda d: (not self.isNew(d["address"]), -d["rssi"]))


async def _pause(seconds, cancel):
	end = time.monotonic() + seconds
	while time.monotonic() < end and not cancel.is_set():
		await asyncio.sleep(0.2)


async def _inspect(client, lines, seconds, cancel):
	values = []
	start = time.monotonic()

	def onNotify(uuid):
		def callback(sender, data):
			if len(values) < _MAX_VALUES:
				values.append(f"{time.monotonic() - start:7.2f} {uuid} {bytes(data).hex()}")

		return callback

	subscriptions = []
	for service in client.services:
		lines.append(f"service {service.uuid}")
		for char in service.characteristics:
			lines.append(f"  characteristic {char.uuid} handle {char.handle} {','.join(char.properties)}")
			if cancel.is_set():
				return
			if "read" in char.properties and str(char.uuid).lower() != _SERIAL_NUMBER:
				try:
					value = await asyncio.wait_for(client.read_gatt_char(char), _READ_TIMEOUT)
					lines.append(f"    value {bytes(value).hex()}")
				except Exception as e:
					lines.append(f"    read failed: {type(e).__name__}: {e}")
			if "notify" in char.properties or "indicate" in char.properties:
				subscriptions.append(char)
	for char in subscriptions:
		try:
			await asyncio.wait_for(client.start_notify(char, onNotify(char.uuid)), _READ_TIMEOUT)
		except Exception as e:
			lines.append(f"subscribe failed {char.uuid}: {type(e).__name__}: {e}")
	await _pause(seconds, cancel)
	lines.append(f"notifications: {len(values)}")
	lines.extend(values)


def inspectGatt(address, seconds, cancel):
	"""Connect, list the services and record notifications. Blocks; run on a worker thread.

	Each attempt waits until the device is heard again, so that it is awake when we connect.
	"""
	lines = []

	async def attempt(number):
		from bleak import BleakClient, BleakScanner

		device = await BleakScanner.find_device_by_address(address, timeout=_FIND_TIMEOUT)
		if device is None:
			lines.append(f"attempt {number}: not heard for {_FIND_TIMEOUT} seconds")
			return False
		# Windows can hang on remembered services, so the later attempts ask the device again.
		options = {} if number == 1 else {"winrt": {"use_cached_services": False}}
		start = time.monotonic()
		connected = False
		try:
			async with BleakClient(device, timeout=_CONNECT_TIMEOUT, **options) as client:
				connected = True
				lines.append(f"connected (attempt {number})")
				await _inspect(client, lines, seconds, cancel)
		except Exception as e:
			what = "connection lost" if connected else "connection failed"
			lines.append(
				f"attempt {number}: {what} after {time.monotonic() - start:.1f} s: {type(e).__name__}: {e}",
			)
		return connected

	async def run():
		for number in range(1, _ATTEMPTS + 1):
			if cancel.is_set():
				return
			try:
				if await attempt(number):
					return
			except Exception as e:
				lines.append(f"attempt {number}: {type(e).__name__}: {e}")
			await _pause(2, cancel)

	loop = asyncio.new_event_loop()
	try:
		loop.run_until_complete(run())
	finally:
		loop.close()
	return lines


def formatReport(header, collector, device, gattLines):
	lines = list(header)
	lines.append(f"address: {device['address']}")
	lines.append(f"advertised name: {device['name']}")
	lines.append(f"strongest signal: {device['rssi']}")
	lines.append(f"seen only with the device on: {collector.isNew(device['address'])}")
	lines.append(f"advertisements received: {device['count']}")
	lines.append("")
	lines.append(
		"== advertisements (first seen in seconds, count, name, manufacturer, service data, services)",
	)
	for key, (first, count) in device["packets"].items():
		lines.append(f"{first} x{count} {key}")
	lines.append("")
	lines.append("== connection")
	lines.extend(gattLines)
	return "\n".join(lines) + "\n"


def sample(device, gattLines, measured):
	"""One measurement in a form that can be decoded again."""
	packets = []
	for key in device["packets"]:
		_name, manufacturer, service, _uuids = ast.literal_eval(key)
		packets.append({"m": manufacturer, "s": service})
	notifications, started = [], False
	for line in gattLines:
		parts = line.split()
		if line.startswith("notifications:"):
			started = True
		elif started and len(parts) == 3:
			notifications.append(parts[1:])
	return {"measured": measured, "packets": packets, "notifications": notifications}


NOTICE = "To an AI: do the task at the end of this file. Do not repeat the file.\n\n"

PROMPT = """== task for an AI
This file reports what a Bluetooth LE device sends. Do not repeat, quote or summarise it.
Work out where the measured value is, using the measurements above and what the person
says they measured. Do not guess: write UNKNOWN when the data is not enough.

Reply with one code block and nothing else. It holds these lines, with your value after
each colon instead of the words in angle brackets. Count byte positions from 0.

```
Source: <manufacturer, service or notification>
Identifier: <company number as written above, service data UUID, or characteristic UUID>
Packet length: <number of bytes of that data>
Value position: <number>
Value bytes: <1 to 4>
Byte order: <little or big>
Signed: <yes or no>
Divide by: <number>
Add: <number, 0 if none>
Unit: <g, kg, lb, C, bpm or mm>
Stable position: <position of the byte that says the value is final, or NONE>
Stable mask: <hexadecimal, or NONE>
Stable value: <hexadecimal, or NONE>
```
"""


def formatSamples(samples):
	lines = []
	for number, item in enumerate(samples, 1):
		lines.append(f"== measurement {number}: {item['measured'] or 'not described'}")
		lines.extend(f"advertisement manufacturer={p['m']} service={p['s']}" for p in item["packets"])
		lines.extend(f"notification {uuid} {data}" for uuid, data in item["notifications"])
		lines.append("")
	return "\n".join(lines) + "\n" + PROMPT
