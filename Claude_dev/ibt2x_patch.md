# IBT-2X (iBBQ two probes) from advertisements

@@@ PATCH 1/25 | globalPlugins/bluetoothScaleReader/profiles.py | Thermometer kind
@@@ OLD
KIND_HEART = "heart"
@@@ NEW
KIND_HEART = "heart"
KIND_THERMOMETER = "thermometer"
@@@ END

@@@ PATCH 2/25 | globalPlugins/bluetoothScaleReader/profiles.py | Probe temperatures in a reading
@@@ OLD
	measurementId: str = ""  # identifies one weighing, for scales that repeat old results
@@@ NEW
	measurementId: str = ""  # identifies one weighing, for scales that repeat old results
	probes: tuple = ()  # thermometer: temperature of each probe, None when unplugged
@@@ END

@@@ PATCH 3/25 | globalPlugins/bluetoothScaleReader/profiles.py | iBBQ two probe decoder
@@@ OLD
PROFILES = {p.profileId: p for p in (MiScaleProfile(), ReflexProfile(), HeartRateProfile())}
@@@ NEW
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
			raw = int.from_bytes(data[start:start + 2], "little", signed=True)
			valid = raw not in self._UNPLUGGED and -400 <= raw <= 3000
			probes.append(raw / 10 if valid else None)
		connected = [t for t in probes if t is not None]
		return Reading(max(connected, default=0.0), "C", bool(connected), probes=tuple(probes))


PROFILES = {p.profileId: p for p in (MiScaleProfile(), ReflexProfile(), HeartRateProfile(), IbbqProfile())}
@@@ END

@@@ PATCH 4/25 | globalPlugins/bluetoothScaleReader/session.py | Import
@@@ OLD
from .profiles import KIND_BODY, KIND_HEART, PROFILES
@@@ NEW
from .profiles import KIND_BODY, KIND_HEART, KIND_THERMOMETER, PROFILES
@@@ END

@@@ PATCH 5/25 | globalPlugins/bluetoothScaleReader/session.py | Format temperatures
@@@ OLD
	units = {
		# Translators: a unit of weight.
@@@ NEW
	if unit == "C":
		# Translators: a temperature.
		return _("{value} degrees").format(value=f"{float(value):.1f}")
	units = {
		# Translators: a unit of weight.
@@@ END

@@@ PATCH 6/25 | globalPlugins/bluetoothScaleReader/session.py | Describe the probes
@@@ OLD
class Session:
@@@ NEW
def describe(reading):
	"""The text of a reading; a thermometer names each connected probe."""
	if reading.unit != "C":
		return formatReading(reading.value, reading.unit)
	parts = [
		# Translators: the temperature of one probe of a thermometer.
		_("Probe {number} {temperature}").format(number=number, temperature=formatReading(t, "C"))
		for number, t in enumerate(reading.probes, 1) if t is not None
	]
	# Translators: a thermometer with no probe plugged in.
	return ", ".join(parts) or _("No probe connected.")


class Session:
@@@ END

@@@ PATCH 7/25 | globalPlugins/bluetoothScaleReader/session.py | Temperature state
@@@ OLD
		self._raw = None
		self._offset = 0.0
@@@ NEW
		self._raw = None
		self._offset = 0.0
		self._alerted = set()  # probes that already reached the target
		self._alertTarget = 0.0
		self._spokenProbes = ()
		self._warnedProbe = False
@@@ END

@@@ PATCH 8/25 | globalPlugins/bluetoothScaleReader/session.py | Handle a thermometer reading
@@@ OLD
		if self._profile.kind == KIND_BODY:
			if reading.stable and not reading.removed:
@@@ NEW
		if self._profile.kind == KIND_THERMOMETER:
			self._processTemperature(reading, now)
			return
		if self._profile.kind == KIND_BODY:
			if reading.stable and not reading.removed:
@@@ END

@@@ PATCH 9/25 | globalPlugins/bluetoothScaleReader/session.py | Temperature alerts and speech
@@@ OLD
	def tare(self):
@@@ NEW
	def _processTemperature(self, reading, now):
		self.latest = reading
		if not reading.stable:
			self._view.onReading(reading)
			if not self._warnedProbe:
				self._warnedProbe = True
				ui.message(describe(reading))
			return
		self._warnedProbe = False
		self.lastStable = reading
		# Only moves the progress bar; alerts are per probe.
		self.tracker.update(reading.value, False)
		target = self.tracker.target
		if target != self._alertTarget:
			self._alertTarget = target
			self._alerted.clear()
		messages = []
		for number, temperature in enumerate(reading.probes, 1):
			if temperature is None or target <= 0:
				continue
			if temperature >= target and number not in self._alerted:
				self._alerted.add(number)
				# Translators: spoken when a probe reaches the target temperature.
				messages.append(_("Probe {number} reached the target.").format(number=number))
			elif temperature < target - 3:
				self._alerted.discard(number)
		spoken = self._spokenProbes
		changed = len(spoken) != len(reading.probes) or any(
			(old is None) != (new is None) or (new is not None and abs(new - old) >= 1)
			for old, new in zip(spoken, reading.probes))
		text = None
		if changed:
			self._spokenProbes = reading.probes
			if self.speech == "change":
				text = describe(reading)
		self._view.onReading(reading)
		if messages:
			wx.CallLater(250, tones.beep, 1000, 800)
			if self.speech != "off":
				text = ", ".join(filter(None, [text] + messages))
		if text:
			self._lastSpoke = now
			ui.message(text)

	def tare(self):
@@@ END

@@@ PATCH 10/25 | globalPlugins/bluetoothScaleReader/session.py | Thermometer switched off
@@@ OLD
				if self._everSeen:
					# Translators: spoken when the scale was switched off and reading ends.
					self.stop(_("Scale is off. Reading stopped."))
@@@ NEW
				if self._everSeen and self._profile.kind == KIND_THERMOMETER:
					# Translators: spoken when the thermometer stops sending.
					self.stop(_("Thermometer is off. Reading stopped."))
				elif self._everSeen:
					# Translators: spoken when the scale was switched off and reading ends.
					self.stop(_("Scale is off. Reading stopped."))
@@@ END

@@@ PATCH 11/25 | globalPlugins/bluetoothScaleReader/window.py | Imports
@@@ OLD
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN
from .session import Session, formatReading
@@@ NEW
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER
from .session import Session, describe, formatReading
@@@ END

@@@ PATCH 12/25 | globalPlugins/bluetoothScaleReader/window.py | Thermometer flag
@@@ OLD
		self._heart = self._kind == KIND_HEART
		self._recordIndex = None
@@@ NEW
		self._heart = self._kind == KIND_HEART
		self._thermometer = self._kind == KIND_THERMOMETER
		self._recordIndex = None
@@@ END

@@@ PATCH 13/25 | globalPlugins/bluetoothScaleReader/window.py | Target label
@@@ OLD
				if self._heart else
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):")
			)
@@@ NEW
				if self._heart else
				# Translators: label of the target temperature field.
				_("&Target temperature in Celsius (empty for none):")
				if self._thermometer else
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):")
			)
@@@ END

@@@ PATCH 14/25 | globalPlugins/bluetoothScaleReader/window.py | Speech label
@@@ OLD
				_("&Speak interval:")
				if self._heart else
@@@ NEW
				_("&Speak interval:")
				if self._heart else
				# Translators: label of the choice of how the temperature is spoken.
				_("&Speak the temperature:")
				if self._thermometer else
@@@ END

@@@ PATCH 15/25 | globalPlugins/bluetoothScaleReader/window.py | Default speech
@@@ OLD
			defaultSpeech = "5" if self._heart else "change"
@@@ NEW
			defaultSpeech = "5" if self._heart else "10" if self._thermometer else "change"
@@@ END

@@@ PATCH 16/25 | globalPlugins/bluetoothScaleReader/window.py | Waiting text
@@@ OLD
			if self._heart else
			# Translators: shown before the first weight arrives.
@@@ NEW
			if self._heart else
			# Translators: shown before the first temperature arrives.
			_("Waiting for the thermometer")
			if self._thermometer else
			# Translators: shown before the first weight arrives.
@@@ END

@@@ PATCH 17/25 | globalPlugins/bluetoothScaleReader/window.py | Target unit
@@@ OLD
				unit = "bpm" if self._heart else "g"
@@@ NEW
				unit = "bpm" if self._heart else "C" if self._thermometer else "g"
@@@ END

@@@ PATCH 18/25 | globalPlugins/bluetoothScaleReader/window.py | Spoken temperature
@@@ OLD
	def formatSpokenReading(self, reading):
		if not self._heart:
@@@ NEW
	def formatSpokenReading(self, reading):
		if self._thermometer:
			return describe(reading)
		if not self._heart:
@@@ END

@@@ PATCH 19/25 | globalPlugins/bluetoothScaleReader/window.py | Show temperatures
@@@ OLD
			self._show(self._formatHeartDisplay(reading))
			return
		text = formatReading(reading.value, reading.unit)
@@@ NEW
			self._show(self._formatHeartDisplay(reading))
			return
		if self._thermometer:
			self._updateGauge()
			self._show(describe(reading))
			return
		text = formatReading(reading.value, reading.unit)
@@@ END

@@@ PATCH 20/25 | globalPlugins/bluetoothScaleReader/window.py | Save each probe
@@@ OLD
		reading = self.lastStable
		if reading is None or (self._body and self._recordIndex is None):
@@@ NEW
		reading = self.lastStable
		if self._thermometer:
			self._saveTemperatures(reading, note)
			return
		if reading is None or (self._body and self._recordIndex is None):
@@@ END

@@@ PATCH 21/25 | globalPlugins/bluetoothScaleReader/window.py | Save temperatures method
@@@ OLD
	def _onClose(self, evt):
@@@ NEW
	def _saveTemperatures(self, reading, note):
		if reading is None:
			# Translators: spoken when there is no temperature to save.
			ui.message(_("No temperature to save."))
			return
		try:
			for number, temperature in enumerate(reading.probes, 1):
				if temperature is not None:
					# Translators: the device name of one probe in the history.
					name = _("{name} probe {number}").format(name=self.device["name"], number=number)
					store.addRecord(dict(self.device, name=name), reading._replace(value=temperature), note)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving. {weight} is the saved value.
		ui.message(_("Saved {weight}.").format(weight=describe(reading)))

	def _onClose(self, evt):
@@@ END

@@@ PATCH 22/25 | globalPlugins/bluetoothScaleReader/dialogs.py | Thermometer label
@@@ OLD
		return _("heart rate monitor")
@@@ NEW
		return _("heart rate monitor")
	if kind == "thermometer":
		# Translators: a type of sensor.
		return _("meat thermometer")
@@@ END

@@@ PATCH 23/25 | globalPlugins/bluetoothScaleReader/dialogs.py | Check the thermometer address
@@@ OLD
		if profile is None:
			return
		self._known.add(address)
@@@ NEW
		if profile is None:
			return
		if hasattr(profile, "matches") and not profile.matches(address, manufacturerData):
			return
		self._known.add(address)
@@@ END

@@@ PATCH 24/25 | globalPlugins/bluetoothScaleReader/__init__.py | Repeat names the probes
@@@ OLD
		ui.message(formatReading(current[1].value, current[1].unit))
@@@ NEW
		ui.message(describe(current[1]))
@@@ END

@@@ PATCH 25/25 | globalPlugins/bluetoothScaleReader/__init__.py | Import describe
@@@ OLD
from .session import formatReading
@@@ NEW
from .session import formatReading, describe
@@@ END
