@@@ PATCH 1/11 | globalPlugins/bluetoothScaleReader/profiles.py | Standard Health Thermometer
@@@ OLD
class MileseeyM130Profile:
@@@ NEW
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
@@@ END

@@@ PATCH 2/11 | globalPlugins/bluetoothScaleReader/profiles.py | Register it
@@@ OLD
MiScaleProfile(), ReflexProfile(), HeartRateProfile(), IbbqProfile(), MileseeyM130Profile())}
@@@ NEW
MiScaleProfile(), ReflexProfile(), HeartRateProfile(), IbbqProfile(), HealthThermometerProfile(),
	MileseeyM130Profile())}
@@@ END

@@@ PATCH 3/11 | globalPlugins/bluetoothScaleReader/session.py | Say when a value is out of range
@@@ OLD
	"""The text of a reading; a thermometer names each connected probe."""
@@@ NEW
	"""The text of a reading; a thermometer names each connected probe."""
	outOfRange = (reading.details or {}).get("outOfRange")
	if outOfRange == "high":
		# Translators: the thermometer cannot measure a temperature this high.
		return _("Out of range, too high.")
	if outOfRange == "low":
		# Translators: the thermometer cannot measure a temperature this low.
		return _("Out of range, too low.")
	if outOfRange:
		# Translators: the thermometer sent no temperature.
		return _("The thermometer reports a measurement error.")
@@@ END

@@@ PATCH 4/11 | globalPlugins/bluetoothScaleReader/session.py | Imported setups of the standard use the standard decoder
@@@ OLD
		elif device["profile"] == custom.PROFILE_ID:
			self._profile = custom.CustomProfile(device["spec"])
@@@ NEW
		elif device["profile"] == custom.PROFILE_ID:
			self._profile = custom.CustomProfile(device["spec"])
			standard = PROFILES["healthThermometer"]
			# An imported setup cannot follow the unit or the decimals the device sends.
			if self._profile.characteristic == standard.characteristic:
				self._profile = standard
@@@ END

@@@ PATCH 5/11 | globalPlugins/bluetoothScaleReader/session.py | State of each probe
@@@ OLD
		self._alerted = set()  # probes that already reached the target
@@@ NEW
		self._alerted = set()  # probes that already reached the target
		# probe: -1 below the target, 1 above it, 0 reached and not yet away again
		self._sides = {}
@@@ END

@@@ PATCH 6/11 | globalPlugins/bluetoothScaleReader/session.py | Speak each out of range result
@@@ OLD
			if not self._warnedProbe:
@@@ NEW
			if not self._warnedProbe or reading.details:
@@@ END

@@@ PATCH 7/11 | globalPlugins/bluetoothScaleReader/session.py | Reset with the target
@@@ OLD
			self._alerted.clear()
		messages = []
@@@ NEW
			self._alerted.clear()
			self._sides.clear()
		messages = []
@@@ END

@@@ PATCH 8/11 | globalPlugins/bluetoothScaleReader/session.py | Probes alert on the way up and on the way down
@@@ OLD
		for number, temperature in enumerate(reading.probes, 1):
			if temperature is None or target <= 0:
				continue
			if temperature >= target
@@@ NEW
		probes = len(reading.probes) > 1
		for number, temperature in enumerate(reading.probes, 1):
			if temperature is None:
				self._sides.pop(number, None)
				continue
			if target <= 0:
				continue
			if probes:
				message = self._crossed(number, temperature, target)
				if message:
					messages.append(message)
				continue
			if temperature >= target
@@@ END

@@@ PATCH 9/11 | globalPlugins/bluetoothScaleReader/session.py | No probe numbers in the single value branch
@@@ OLD
				if len(reading.probes) == 1:
					# Translators: spoken when the value reaches the target.
					messages.append(_("Target reached."))
				else:
					# Translators: spoken when a probe reaches the target temperature.
					messages.append(_("Probe {number} reached the target.").format(number=number))
@@@ NEW
				# Translators: spoken when the value reaches the target.
				messages.append(_("Target reached."))
@@@ END

@@@ PATCH 10/11 | globalPlugins/bluetoothScaleReader/session.py | Speak every single measurement
@@@ OLD
		changed = len(spoken) != len(reading.probes) or any(
@@@ NEW
		changed = getattr(self._profile, "everyReading", False) or len(spoken) != len(reading.probes) or any(
@@@ END

@@@ PATCH 11/11 | globalPlugins/bluetoothScaleReader/session.py | Which way the probe went
@@@ OLD
	def tare(self):
@@@ NEW
	def _crossed(self, number, temperature, target):
		"""Return the message when this probe reaches the target from either side, else None."""
		side = self._sides.get(number)
		now = (temperature > target) - (temperature < target)
		if side is None:
			# The first value tells which way the probe has to go.
			self._sides[number] = now
			if now:
				return None
		elif side == 0:
			# Alert again only after the probe was clearly away.
			if abs(temperature - target) >= 3:
				self._sides[number] = now
			return None
		elif now == side:
			return None
		self._sides[number] = 0
		if side == -1:
			# Translators: spoken when a probe warms up to the target temperature.
			return _("Probe {number} reached the target, rising.").format(number=number)
		if side == 1:
			# Translators: spoken when a probe cools down to the target temperature.
			return _("Probe {number} reached the target, falling.").format(number=number)
		# Translators: spoken when a probe is at the target from the start.
		return _("Probe {number} is at the target.").format(number=number)

	def tare(self):
@@@ END

