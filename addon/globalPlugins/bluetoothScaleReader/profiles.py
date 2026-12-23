# -*- coding: utf-8 -*-
"""Pure decoders of scale advertisements. No NVDA imports, so they can be tested with logs."""

import functools
import operator
from typing import NamedTuple

KIND_BODY = "body"
KIND_KITCHEN = "kitchen"


class Reading(NamedTuple):
	value: float
	unit: str  # "kg", "lb", "jin", "g", or "" when the unit is not supported
	stable: bool
	removed: bool = False
	measurementId: str = ""  # identifies one weighing, for scales that repeat old results


class MiScaleProfile:
	"""Xiaomi Mi Smart Scale (181d) and Body Composition Scale (181b)."""

	profileId = "miScale"
	kind = KIND_BODY
	_V1 = "0000181d-0000-1000-8000-00805f9b34fb"
	_V2 = "0000181b-0000-1000-8000-00805f9b34fb"

	def decode(self, manufacturerData, serviceData):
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

	def decode(self, manufacturerData, serviceData):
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


PROFILES = {p.profileId: p for p in (MiScaleProfile(), ReflexProfile())}


def identify(manufacturerData, serviceData):
	"""Return (profile, reading) for a recognized scale, or (None, None)."""
	for profile in PROFILES.values():
		reading = profile.decode(manufacturerData, serviceData)
		if reading is not None:
			return profile, reading
	return None, None
