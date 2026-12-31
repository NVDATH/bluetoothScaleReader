# -*- coding: utf-8 -*-
"""A decoder described by settings the person imported. Data only, never code. No NVDA imports."""

import re

from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER, Reading

PROFILE_ID = "custom"
NOTIFY_KEY = "notify"
SOURCES = ("manufacturer", "service", "notification")
ORDERS = ("little", "big")
_KINDS = {
	"g": KIND_KITCHEN,
	"kg": KIND_BODY,
	"lb": KIND_BODY,
	"C": KIND_THERMOMETER,
	"bpm": KIND_HEART,
	"mm": KIND_DISTANCE,
}
UNITS = tuple(_KINDS)
# field: heading of the answer that the report asks an AI for
HEADINGS = {
	"source": "Source",
	"identifier": "Identifier",
	"length": "Packet length",
	"position": "Value position",
	"bytes": "Value bytes",
	"order": "Byte order",
	"signed": "Signed",
	"divide": "Divide by",
	"add": "Add",
	"unit": "Unit",
	"stablePosition": "Stable position",
	"stableMask": "Stable mask",
	"stableValue": "Stable value",
}
_UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")


class FieldError(ValueError):
	def __init__(self, field):
		super().__init__(field)
		self.field = field


_CHOICES = {"source": SOURCES, "order": ORDERS, "signed": ("yes", "no"), "unit": UNITS}
_HEX = r"(0x)?[0-9a-f]{1,2}"
_NUMBER = r"-?\d+([.,]\d+)?"


def _accept(field, text):
	"""Return the value in this text, "" for UNKNOWN or NONE, or None when it cannot be this field."""
	value = text.strip(" \t`*\"'.\u00b0")
	low = value.lower()
	if low in ("unknown", "none"):
		return ""
	if field in _CHOICES:
		return next((option for option in _CHOICES[field] if option.lower() == low), None)
	if field == "identifier":
		pattern = _UUID.pattern + r"|[0-9a-f]{4}|\d{1,5}"
	else:
		pattern = _HEX if field in ("stableMask", "stableValue") else _NUMBER
	return value if re.fullmatch(pattern, low) else None


def parseAnswer(text):
	"""Return {field: text}. Takes "Name: value" lines, or a value below its heading.

	Lines that fit no field are ignored, such as the buttons and warnings copied with an answer.
	"""
	names = {heading.lower(): field for field, heading in HEADINGS.items()}
	values = {}
	field = None
	for line in text.splitlines():
		head, _colon, rest = line.partition(":")
		key = head.strip(" \t#*-.`0123456789").lower()
		if key in names:
			field, line = names[key], rest
		if field is None:
			continue
		value = _accept(field, line)
		if value is not None:
			values.setdefault(field, value)
			field = None
	return values


def validate(raw):
	"""Turn the texts of the fields into settings, or raise FieldError."""

	def number(field, kind, low, high):
		try:
			value = kind(raw.get(field, "").strip())
		except ValueError:
			raise FieldError(field)
		if not low <= value <= high:
			raise FieldError(field)
		return value

	def choice(field, options):
		value = raw.get(field, "").strip()
		for option in options:
			if value.lower() == option.lower():
				return option
		raise FieldError(field)

	spec = {"source": choice("source", SOURCES)}
	identifier = raw.get("identifier", "").strip().lower()
	if spec["source"] == "manufacturer":
		spec["identifier"] = number("identifier", int, 0, 0xFFFF)
	else:
		if re.fullmatch(r"[0-9a-f]{4}", identifier):
			identifier = f"0000{identifier}-0000-1000-8000-00805f9b34fb"
		if not _UUID.fullmatch(identifier):
			raise FieldError("identifier")
		spec["identifier"] = identifier
	spec["length"] = number("length", int, 1, 512)
	spec["position"] = number("position", int, 0, spec["length"] - 1)
	spec["bytes"] = number("bytes", int, 1, min(4, spec["length"] - spec["position"]))
	spec["order"] = choice("order", ORDERS)
	spec["signed"] = choice("signed", ("yes", "no")) == "yes"
	spec["divide"] = number("divide", float, 0.000001, 1000000)
	spec["add"] = number("add", float, -1000000, 1000000) if raw.get("add", "").strip() else 0.0
	spec["unit"] = choice("unit", UNITS)
	spec["stablePosition"] = None
	if raw.get("stablePosition", "").strip():
		spec["stablePosition"] = number("stablePosition", int, 0, spec["length"] - 1)
		for field in ("stableMask", "stableValue"):
			text = raw.get(field, "").strip().lower()
			if not re.fullmatch(r"(0x)?[0-9a-f]{1,2}", text):
				raise FieldError(field)
			spec[field] = int(text, 16)
	return spec


class CustomProfile:
	profileId = PROFILE_ID

	def __init__(self, spec):
		self._spec = spec
		unit = spec["unit"]
		self.kind = _KINDS[unit]
		self.notifies = spec["source"] == "notification"
		self.characteristic = spec["identifier"] if self.notifies else None

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		spec = self._spec
		if self.notifies:
			data = serviceData.get(NOTIFY_KEY)
		elif spec["source"] == "manufacturer":
			data = manufacturerData.get(spec["identifier"])
		else:
			data = serviceData.get(spec["identifier"])
		if data is None or len(data) != spec["length"]:
			return None
		data = bytes(data)
		start = spec["position"]
		raw = int.from_bytes(data[start : start + spec["bytes"]], spec["order"], signed=spec["signed"])
		value = round(raw / spec["divide"] + spec["add"], 3)
		stable = True
		if spec["stablePosition"] is not None:
			stable = data[spec["stablePosition"]] & spec["stableMask"] == spec["stableValue"]
		if self.kind == KIND_BODY:
			stable = stable and value >= 2
		elif self.kind == KIND_HEART:
			stable = stable and value > 0
		probes = (value,) if self.kind == KIND_THERMOMETER else ()
		return Reading(value, spec["unit"], stable, measurementId=data.hex(), probes=probes)

	def decodeSample(self, sample):
		"""The distinct values found in one measurement of a report."""
		found = []
		if self.notifies:
			inputs = [
				({}, {NOTIFY_KEY: bytes.fromhex(data)})
				for uuid, data in sample["notifications"]
				if uuid.lower() == self.characteristic
			]
		else:
			inputs = [
				(
					{int(key): bytes.fromhex(value) for key, value in packet["m"].items()},
					{key.lower(): bytes.fromhex(value) for key, value in packet["s"].items()},
				)
				for packet in sample["packets"]
			]
		for manufacturerData, serviceData in inputs:
			reading = self.decode(manufacturerData, serviceData)
			if reading is not None and reading.stable and reading.value not in found:
				found.append(reading.value)
		return found
