@@@ PATCH 1/9 | globalPlugins/bluetoothScaleReader/profiles.py | Mileseey M130 distance meter
@@@ OLD
PROFILES = {p.profileId: p for p in (MiScaleProfile(), ReflexProfile(), HeartRateProfile(), IbbqProfile())}
@@@ NEW
class MileseeyM130Profile:
	"""Mileseey M130. Each measurement is a text such as "1.813m" sent as a notification."""

	profileId = "mileseey_m130"
	kind = KIND_DISTANCE
	notifies = True
	everyReading = True  # each message is a measurement of its own
	SERVICE_UUID = "0000ffb0-0000-1000-8000-00805f9b34fb"
	characteristic = "0000ffb2-0000-1000-8000-00805f9b34fb"
	_COMPANY = 0x00B4
	_TEXT = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*(m2|m\u00b2|ft2|ft\u00b2|sq\.ft|m3|m\u00b3|ft3|cu\.ft|mm|m|ft|in)", re.IGNORECASE)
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
			return Reading(float(match.group(1)), self._UNITS.get(unit, unit), True, measurementId=bytes(data).hex())
		advertised = manufacturerData.get(self._COMPANY)
		if advertised is not None and len(advertised) == 6 and self.SERVICE_UUID in serviceUuids:
			return Reading(0.0, "m", False)
		return None


PROFILES = {p.profileId: p for p in (
	MiScaleProfile(), ReflexProfile(), HeartRateProfile(), IbbqProfile(), MileseeyM130Profile())}
@@@ END

@@@ PATCH 2/9 | globalPlugins/bluetoothScaleReader/profiles.py | Import re
@@@ OLD
import functools
import operator
@@@ NEW
import functools
import operator
import re
@@@ END

@@@ PATCH 3/9 | globalPlugins/bluetoothScaleReader/profiles.py | IBT-2X was tested
@@@ OLD
_TESTED = {"miScale", "reflex", "heartRate", "xiaomiScale"}
@@@ NEW
_TESTED = {"miScale", "reflex", "heartRate", "xiaomiScale", "ibbq2"}
@@@ END

@@@ PATCH 4/9 | globalPlugins/bluetoothScaleReader/session.py | Names of the distance units
@@@ OLD
	if unit == "mm":
@@@ NEW
	lengths = {
		# Translators: a distance.
		"m": _("{value} meters"),
		# Translators: a distance.
		"ft": _("{value} feet"),
		# Translators: a distance.
		"in": _("{value} inches"),
		# Translators: an area.
		"m2": _("{value} square meters"),
		# Translators: an area.
		"ft2": _("{value} square feet"),
		# Translators: a volume.
		"m3": _("{value} cubic meters"),
		# Translators: a volume.
		"ft3": _("{value} cubic feet"),
	}
	if unit in lengths:
		return lengths[unit].format(value=f"{float(value):.10g}")
	if unit == "mm":
@@@ END

@@@ PATCH 5/9 | globalPlugins/bluetoothScaleReader/session.py | Speak every measurement of a distance meter
@@@ OLD
			if self._spoken is None or abs(reading.value - self._spoken) >= 0.005:
@@@ NEW
			if (self._spoken is None or getattr(self._profile, "everyReading", False)
					or abs(reading.value - self._spoken) >= 0.005):
@@@ END

@@@ PATCH 6/9 | globalPlugins/bluetoothScaleReader/session.py | Longer silence allowed for a thermometer
@@@ OLD
			limit = _SIGNAL_TIMEOUT if self._everSeen else _FIRST_SIGNAL_TIMEOUT
@@@ NEW
			limit = _SIGNAL_TIMEOUT if self._everSeen else _FIRST_SIGNAL_TIMEOUT
			if self._profile.kind == KIND_THERMOMETER:
				# It is often watched from another room, where packets get lost.
				limit = max(limit, 60)
@@@ END

@@@ PATCH 7/9 | globalPlugins/bluetoothScaleReader/session.py | Keep the third decimal after tare
@@@ OLD
round(reading.value - self._offset, 2) + 0.0
@@@ NEW
round(reading.value - self._offset, 3) + 0.0
@@@ END

@@@ PATCH 8/9 | globalPlugins/bluetoothScaleReader/store.py | Keep the decimals of a distance
@@@ OLD
		"value": f"{reading.value:.2f}",
@@@ NEW
		"value": f"{reading.value:.{3 if device['kind'] == 'distance' else 2}f}",
@@@ END

@@@ PATCH 9/9 | globalPlugins/bluetoothScaleReader/window.py | No target for the M130
@@@ OLD
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
@@@ NEW
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
			if device["profile"] == "mileseey_m130":
				# Its unit changes on the device, so one target number has no meaning.
				for control in (self.target, self.gauge):
					for window in (control.GetPrevSibling(), control):
						window.Hide()
						window.Disable()
@@@ END

