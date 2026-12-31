# -*- coding: utf-8 -*-
"""Pure decoders of scale advertisements. No NVDA imports, so they can be tested with logs."""

import functools
import operator
import re
from typing import NamedTuple

KIND_BODY = "body"
KIND_KITCHEN = "kitchen"
KIND_HEART = "heart"
KIND_THERMOMETER = "thermometer"
KIND_DISTANCE = "distance"


class Reading(NamedTuple):
	value: float
	unit: str  # "kg", "lb", "jin", "g", "bpm", or "" when the unit is not supported
	stable: bool
	removed: bool = False
	measurementId: str = ""  # identifies one weighing, for scales that repeat old results
	probes: tuple = ()  # thermometer: temperature of each probe, None when unplugged
	details: dict = None  # other values the device sent with this one


class MiScaleProfile:
	"""Xiaomi Mi Smart Scale (181d) and Body Composition Scale (181b)."""

	profileId = "miScale"
	kind = KIND_BODY
	_V1 = "0000181d-0000-1000-8000-00805f9b34fb"
	_V2 = "0000181b-0000-1000-8000-00805f9b34fb"

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		data = serviceData.get(self._V2)
		if data is not None and len(data) == 13:
			flags = data[1]
			return self._reading(flags, data[11:13], bool(data[0] & 0x01), bool(flags & 0x40), data[2:9])
		data = serviceData.get(self._V1)
		if data is not None and len(data) == 10:
			flags = data[0]
			return self._reading(flags, data[1:3], bool(flags & 0x01), bool(flags & 0x10), data[3:10])
		return None

	def _reading(self, flags, raw, pounds, jin, stamp):
		number = int.from_bytes(raw, "little")
		if jin:
			value, unit = number / 100, "jin"
		elif pounds:
			value, unit = number / 100, "lb"
		else:
			value, unit = number / 200, "kg"
		# The scale sometimes reports a settled weight near zero; that is not a person.
		stable = bool(flags & 0x20) and value >= 2
		return Reading(value, unit, stable, bool(flags & 0x80), bytes(stamp).hex())


class ReflexProfile:
	"""ReFleX 500 g kitchen scale (SC02)."""

	profileId = "reflex"
	kind = KIND_KITCHEN
	_COMPANY = 0x10CA

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		data = manufacturerData.get(self._COMPANY)
		if data is None or len(data) != 17 or data[0] != 0x0F:
			return None
		if functools.reduce(operator.xor, data[:-1]) ^ 0x10 != data[-1]:
			return None
		value = int.from_bytes(data[4:6], "big") / 100
		if data[1] & 0x80 and value:
			value = -value
		unit = "g" if data[2] == 0x02 else ""
		return Reading(value, unit, (data[1] & 0x7F) == 0x05)


class HeartRateProfile:
	"""Standard Bluetooth Heart Rate Monitor (0x180D), including Wear OS apps."""

	profileId = "heartRate"
	kind = KIND_HEART
	SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
	CHAR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		for uuidKey in (self.SERVICE_UUID, self.CHAR_UUID):
			raw = serviceData.get(uuidKey)
			if raw:
				if len(raw) == 1 and raw[0] > 0:
					return Reading(float(raw[0]), "bpm", True)
				reading = self.decodeCharacteristic(raw)
				if reading is not None:
					return reading
		uuids = [u.lower() for u in serviceUuids]
		if self.SERVICE_UUID in uuids or "180d" in uuids or self.SERVICE_UUID in serviceData:
			return Reading(0.0, "bpm", False)
		return None

	def decodeCharacteristic(self, data):
		if not data or len(data) < 2:
			return None
		flags = data[0]
		if flags & 0x01:
			if len(data) < 3:
				return None
			bpm = int.from_bytes(data[1:3], "little")
		else:
			bpm = data[1]
		return Reading(float(bpm), "bpm", bpm > 0)


class IbbqProfile:
	"""Inkbird IBT-2X and other two probe iBBQ thermometers, read from advertisements.

	Layout follows custom-components/ble_monitor (MIT).
	"""

	profileId = "ibbq2"
	kind = KIND_THERMOMETER
	_COMPANIES = (0x0000, 0x0001)
	_UNPLUGGED = (-10, -1)  # 0xFFF6, 0xFFFF

	def _payload(self, manufacturerData):
		for company in self._COMPANIES:
			data = manufacturerData.get(company)
			if data is not None and len(data) == 12:
				return bytes(data)
		return None

	def matches(self, address, manufacturerData):
		"""The payload repeats the address of the device, which tells it from other data."""
		data = self._payload(manufacturerData)
		if data is None:
			return False
		mac = bytes.fromhex(address.replace(":", ""))
		return data[2:8] in (mac, mac[::-1])

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		data = self._payload(manufacturerData)
		if data is None:
			return None
		probes = []
		for start in (8, 10):
			raw = int.from_bytes(data[start : start + 2], "little", signed=True)
			valid = raw not in self._UNPLUGGED and -400 <= raw <= 3000
			probes.append(raw / 10 if valid else None)
		connected = [t for t in probes if t is not None]
		return Reading(max(connected, default=0.0), "C", bool(connected), probes=tuple(probes))


class HealthThermometerProfile:
	"""Standard Bluetooth Health Thermometer (0x1809), for example the Yuwell YHW-6."""

	profileId = "healthThermometer"
	kind = KIND_THERMOMETER
	notifies = True
	everyReading = True  # each indication is a measurement of its own
	SERVICE_UUID = "00001809-0000-1000-8000-00805f9b34fb"
	characteristic = "00002a1c-0000-1000-8000-00805f9b34fb"
	# Special values of an IEEE 11073 float: no number, out of range.
	_SPECIAL = {0x7FFFFF: "error", 0x800000: "error", 0x800001: "error", 0x7FFFFE: "high", 0x800002: "low"}

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		data = serviceData.get("notify")
		if data is None:
			return Reading(0.0, "C", False) if self.SERVICE_UUID in serviceUuids else None
		data = bytes(data)
		if len(data) < 5:
			return None
		raw = int.from_bytes(data[1:4], "little")
		special = self._SPECIAL.get(raw)
		if special:
			return Reading(0.0, "C", False, measurementId=data.hex(), details={"outOfRange": special})
		mantissa = raw - 0x1000000 if raw & 0x800000 else raw
		value = mantissa * 10.0 ** int.from_bytes(data[4:5], "little", signed=True)
		if data[0] & 0x01:  # Fahrenheit
			value = (value - 32) * 5 / 9
		value = round(value, 2)
		return Reading(value, "C", True, measurementId=data.hex(), probes=(value,))


class MileseeyM130Profile:
	"""Mileseey M130. Each measurement is a text such as "1.813m" sent as a notification."""

	profileId = "mileseey_m130"
	kind = KIND_DISTANCE
	notifies = True
	everyReading = True  # each message is a measurement of its own
	SERVICE_UUID = "0000ffb0-0000-1000-8000-00805f9b34fb"
	characteristic = "0000ffb2-0000-1000-8000-00805f9b34fb"
	_COMPANY = 0x00B4
	_TEXT = re.compile(
		r"([+-]?\d+(?:\.\d+)?)\s*(m2|m\u00b2|ft2|ft\u00b2|sq\.ft|m3|m\u00b3|ft3|cu\.ft|mm|m|ft|in)",
		re.IGNORECASE,
	)
	_UNITS = {"m\u00b2": "m2", "ft\u00b2": "ft2", "sq.ft": "ft2", "m\u00b3": "m3", "cu.ft": "ft3"}

	def matches(self, address, manufacturerData):
		"""The advertisement repeats the address of the device."""
		return manufacturerData.get(self._COMPANY) == bytes.fromhex(address.replace(":", ""))

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		data = serviceData.get("notify")
		if data is not None:
			match = self._TEXT.fullmatch(bytes(data).decode("utf-8", "replace").strip("\x00 \t\r\n"))
			if match is None:
				return None
			unit = match.group(2).lower()
			return Reading(
				float(match.group(1)),
				self._UNITS.get(unit, unit),
				True,
				measurementId=bytes(data).hex(),
			)
		advertised = manufacturerData.get(self._COMPANY)
		if advertised is not None and len(advertised) == 6 and self.SERVICE_UUID in serviceUuids:
			return Reading(0.0, "m", False)
		return None


PROFILES = {
	p.profileId: p
	for p in (
		MiScaleProfile(),
		ReflexProfile(),
		HeartRateProfile(),
		IbbqProfile(),
		HealthThermometerProfile(),
		MileseeyM130Profile(),
	)
}


# Profiles that were checked with a real device. Add to this after a successful test.
_TESTED = {"miScale", "reflex", "heartRate", "xiaomiScale", "ibbq2"}


def isTested(profileId):
	return profileId in _TESTED


def identify(manufacturerData, serviceData, serviceUuids=()):
	"""Return (profile, reading) for a recognized device, or (None, None)."""
	for profile in PROFILES.values():
		reading = profile.decode(manufacturerData, serviceData, serviceUuids)
		if reading is not None:
			return profile, reading
	return None, None
