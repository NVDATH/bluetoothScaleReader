# -*- coding: utf-8 -*-
"""One reading session: a single weighing for body scales, continuous for kitchen scales."""

import datetime
import time

import addonHandler
import tones
import ui
import wx
from logHandler import log

from . import body, custom, gatt, store, xiaomi
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, KIND_THERMOMETER, PROFILES, HeartRateProfile
from .scanner import Listener
from .target import TargetTracker

addonHandler.initTranslation()

_BODY_TIMEOUT = 120
_BEEP_EVERY = 2
_SIGNAL_TIMEOUT = 30
_FIRST_SIGNAL_TIMEOUT = 60
_SECOND_PACKET_MS = 5000


def formatReading(value, unit):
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
		# Translators: a distance.
		return _("{value} millimeters").format(value=f"{float(value):g}")
	if unit == "bpm":
		# Translators: heart rate in beats per minute.
		return _("{value} bpm").format(value=int(round(float(value))))
	if unit == "C":
		# Translators: a temperature.
		return _("{value} degrees").format(value=f"{float(value):.1f}")
	units = {
		# Translators: a unit of weight.
		"kg": _("kilograms"),
		# Translators: a unit of weight.
		"lb": _("pounds"),
		# Translators: a Chinese unit of weight.
		"jin": _("jin"),
		# Translators: a unit of weight.
		"g": _("grams"),
	}
	return f"{float(value):.2f} {units.get(unit, unit)}"


def describe(reading):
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
	if reading.unit != "C" or len(reading.probes) == 1:
		return formatReading(reading.value, reading.unit)
	parts = [
		# Translators: the temperature of one probe of a thermometer.
		_("Probe {number} {temperature}").format(number=number, temperature=formatReading(t, "C"))
		for number, t in enumerate(reading.probes, 1)
		if t is not None
	]
	# Translators: a thermometer with no probe plugged in.
	return ", ".join(parts) or _("No probe connected.")


class Session:
	"""view receives onReading(reading), onRecorded(index, reading) and onEnded(message)."""

	def __init__(self, device, view):
		self.device = device
		self._view = view
		if device["profile"] == xiaomi.PROFILE_ID:
			self._profile = xiaomi.XiaomiScaleProfile(
				device["address"],
				store.unprotect(device.get("bindkey", "")),
			)
		elif device["profile"] == custom.PROFILE_ID:
			self._profile = custom.CustomProfile(device["spec"])
			standard = PROFILES["healthThermometer"]
			# An imported setup cannot follow the unit or the decimals the device sends.
			if self._profile.characteristic == standard.characteristic:
				self._profile = standard
		else:
			self._profile = PROFILES[device["profile"]]
		self._connection = None
		self._warnedKey = False
		self._listener = Listener(self._onData)
		self._timer = None
		self.tracker = TargetTracker()
		# "off", "change", or a number of seconds as text.
		self.speech = "change"
		self.latest = None
		self.lastStable = None
		self._spoken = None
		# Latest reading of the scale itself, and the weight subtracted from it.
		self._raw = None
		self._offset = 0.0
		self._alerted = set()  # probes that already reached the target
		# probe: -1 below the target, 1 above it, 0 reached and not yet away again
		self._sides = {}
		self._barProbe = None  # (number, falling) of the probe the progress bar follows
		self._alertTarget = 0.0
		self._spokenProbes = ()
		self._warnedProbe = False
		# (reading, timer) of a weight that waits for its second impedance.
		self._pending = None

	@property
	def active(self):
		return self._timer is not None

	def start(self):
		if not self._listener.start():
			return False
		self._startTime = self._lastSeen = self._lastSpoke = time.monotonic()
		self._ticks = 0
		self._everSeen = False
		self._warnedUnit = False
		self._timer = wx.CallLater(1000, self._tick)
		if self._profile.kind != KIND_BODY:
			tones.beep(660, 80)
		return True

	def stop(self, message=None):
		if self._timer is None:
			return
		self._timer.Stop()
		self._timer = None
		if self._pending is not None:
			self._pending[1].Stop()
			self._pending = None
		self._listener.stop()
		if self._connection is not None:
			self._connection.close()
			self._connection = None
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)

	def _connect(self, target, characteristic, callback, onConnected=None):
		"""Keep one connection; open a new one when the last one ended."""
		if self._timer is not None and (self._connection is None or self._connection.finished):
			self._connection = gatt.NotifyConnection(target, characteristic, callback, onConnected)

	def _onConnected(self):
		# Translators: spoken when a heart rate monitor is connected.
		ui.message(_("Connected."))

	def _handleHeartRateData(self, data):
		if self._timer is None:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decodeCharacteristic(data)
		if reading is None:
			return
		self._processContinuousReading(reading, now)

	def _onNotify(self, data):
		self._onData(self.device["address"], "", {}, {custom.NOTIFY_KEY: data}, [], 0)

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None:
			return
		now = time.monotonic()
		if isinstance(self._profile, HeartRateProfile):
			reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
			if address != self.device["address"] and reading is None:
				return
			self._lastSeen = now
			self._everSeen = True
			if reading is not None and reading.stable and reading.value > 0:
				self._processContinuousReading(reading, now)
			self._connect(
				bleDevice or address,
				self._profile.CHAR_UUID,
				self._handleHeartRateData,
				self._onConnected,
			)
			return
		if address != self.device["address"]:
			return
		self._lastSeen = now
		self._everSeen = True
		if getattr(self._profile, "notifies", False) and custom.NOTIFY_KEY not in serviceData:
			self._connect(bleDevice or address, self._profile.characteristic, self._onNotify)
			return
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
		if reading is None:
			if getattr(self._profile, "badKey", False) and not self._warnedKey:
				self._warnedKey = True
				# Translators: spoken when the data of a Xiaomi scale cannot be decrypted.
				ui.message(_("The bindkey does not work. Add the scale again to get a new one."))
			return
		if not reading.unit:
			if not self._warnedUnit:
				self._warnedUnit = True
				# Translators: spoken when the scale uses a unit that cannot be read.
				ui.message(_("Set the scale unit to grams."))
			return
		if self._profile.kind == KIND_THERMOMETER:
			self._processTemperature(reading, now)
			return
		if self._profile.kind == KIND_BODY:
			self._onBodyReading(reading)
			return
		self._raw = reading
		# Adding 0.0 turns -0.0 into 0.0.
		reading = reading._replace(value=round(reading.value - self._offset, 3) + 0.0)
		self._processContinuousReading(reading, now)

	def _processContinuousReading(self, reading, now):
		self.latest = reading
		event = self.tracker.update(reading.value, reading.stable)
		text = None
		if reading.stable:
			# An emptied pan must not replace the weight that can still be saved.
			if reading.value > 0:
				self.lastStable = reading
			if (
				self._spoken is None
				or getattr(self._profile, "everyReading", False)
				or abs(reading.value - self._spoken) >= 0.005
			):
				self._spoken = reading.value
				if self.speech == "change":
					formatter = getattr(self._view, "formatSpokenReading", None)
					text = (
						formatter(reading)
						if callable(formatter)
						else formatReading(reading.value, reading.unit)
					)
		# The progress bar is updated first, so that its beep does not cut off the target sound.
		self._view.onReading(reading)
		message = None
		if event == "reached":
			wx.CallLater(250, tones.beep, 1000, 800)
			# Translators: spoken when the weight reaches the target.
			message = _("Target reached.")
		elif event == "over":
			wx.CallLater(250, tones.beep, 220, 120)
			wx.CallLater(470, tones.beep, 220, 120)
			# Translators: spoken when the weight is above the target.
			message = _("Over by {amount}.").format(
				amount=formatReading(reading.value - self.tracker.target, reading.unit),
			)
		# "Off" silences everything about the weight; only the sounds remain.
		if self.speech != "off":
			text = ", ".join(filter(None, (text, message)))
		if text:
			self._lastSpoke = now
			ui.message(text)

	def _processTemperature(self, reading, now):
		self.latest = reading
		if not reading.stable:
			self._view.onReading(reading)
			if not self._warnedProbe or reading.details:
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
			self._sides.clear()
			self._barProbe = None
		messages = []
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
			if temperature >= target and number not in self._alerted:
				self._alerted.add(number)
				# Translators: spoken when the value reaches the target.
				messages.append(_("Target reached."))
			elif temperature < target - 3:
				self._alerted.discard(number)
		spoken = self._spokenProbes
		# A body thermometer differs by tenths; two food probes would chatter at that step.
		step = 1 if len(reading.probes) > 1 else 0.05
		changed = (
			getattr(self._profile, "everyReading", False)
			or len(spoken) != len(reading.probes)
			or any(
				(old is None) != (new is None) or (new is not None and abs(new - old) >= step)
				for old, new in zip(spoken, reading.probes)
			)
		)
		text = None
		if changed:
			self._spokenProbes = reading.probes
			if self.speech == "change":
				text = describe(reading)
		if probes and target > 0:
			self._aimBar(reading.probes, target)
		self._view.onReading(reading)
		if messages:
			wx.CallLater(250, tones.beep, 1000, 800)
			if self.speech != "off":
				text = ", ".join(filter(None, [text] + messages))
		if text:
			self._lastSpoke = now
			ui.message(text)

	def _aimBar(self, temperatures, target):
		"""Point the progress bar at the waiting probe closest to the target."""
		waiting = [
			(abs(t - target), number, t)
			for number, t in enumerate(temperatures, 1)
			if t is not None and self._sides.get(number)
		]
		if waiting:
			_apart, number, temperature = min(waiting)
			self._barProbe = (number, self._sides[number] == 1)
		elif self._barProbe is not None and temperatures[self._barProbe[0] - 1] is not None:
			temperature = temperatures[self._barProbe[0] - 1]
		else:
			return
		self.tracker.weight = temperature
		falling = self._barProbe[1]
		start = self.tracker.start
		self.tracker.start = (temperature if start is None else max(start, temperature)) if falling else None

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
		"""Count the weight from what is on the scale now. Kitchen scales only."""
		if not self.active:
			# Translators: spoken when the zero cannot be set because nothing is being read.
			ui.message(_("Not reading."))
			return
		if self._raw is None:
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
			return
		if not self._raw.stable:
			# Translators: spoken when the zero cannot be set because the weight is still changing.
			ui.message(_("Wait until the weight is stable."))
			return
		self._offset = self._raw.value
		self.latest = self._raw._replace(value=0.0)
		self._spoken = 0.0
		self.tracker.reset()
		self.tracker.weight = 0.0
		self._view.onReading(self.latest)
		self._lastSpoke = time.monotonic()
		# Translators: spoken after the current weight was set as zero.
		ui.message(_("Zero set."))

	def speakNow(self):
		reading = self.latest or self.lastStable
		if reading is None:
			# Translators: spoken when nothing has been read yet.
			ui.message(_("No reading yet."))
			return
		formatter = getattr(self._view, "formatSpokenReading", None)
		if callable(formatter):
			text = formatter(reading)
		else:
			text = formatReading(reading.value, reading.unit)
			if not reading.stable:
				# Translators: spoken for a weight that is still changing.
				text = _("{weight}, settling").format(weight=text)
		self._lastSpoke = time.monotonic()
		ui.message(text)

	def _isSaved(self, reading):
		"""The scale keeps advertising the previous result."""
		stored = next(
			(d for d in store.loadConfig()["devices"] if d["address"] == self.device["address"]),
			None,
		)
		return stored is not None and reading.measurementId == stored.get("lastMeasurement")

	def _onBodyReading(self, reading):
		details = reading.details or {}
		if self._pending is not None:
			first = self._pending[0]
			if not reading.stable and "impedance" in details and details["user"] == first.details["user"]:
				self._finishWeighing(first, details["impedance"])
			return
		if not reading.stable or reading.removed or self._isSaved(reading):
			return
		if "impedance" in details:
			timer = wx.CallLater(_SECOND_PACKET_MS, self._finishWeighing, reading)
			self._pending = (reading, timer)
			self.latest = reading
			self._view.onReading(reading)
			# Translators: spoken while the scale still measures the body. {weight} is the weight.
			ui.message(
				_("{weight}. Stay on the scale.").format(weight=formatReading(reading.value, reading.unit)),
			)
			return
		self._finishWeighing(reading)

	def _values(self, reading, second):
		"""The history fields beside the weight."""
		details = reading.details or {}
		values = {key: details[key] for key in ("user", "heartRate") if key in details}
		impedances = [z for z in (details.get("impedance"), second) if z]
		if impedances:
			values["impedance50"] = max(impedances)
		if len(impedances) > 1:
			values["impedance250"] = min(impedances)
		profile = body.users(self.device).get(str(details.get("user")))
		if profile and profile.get("name"):
			values["userName"] = profile["name"]
		if profile and reading.unit == "kg":
			try:
				values.update(body.compute(profile, reading.value, impedances, datetime.date.today()))
			except (KeyError, ValueError, ZeroDivisionError):
				log.error("bluetoothScaleReader: cannot compute body composition", exc_info=True)
		return values

	def _finishWeighing(self, reading, second=None):
		if self._timer is None:
			return
		# The scale keeps advertising the previous result, so skip one that was already saved.
		config = store.loadConfig()
		stored = next((d for d in config["devices"] if d["address"] == self.device["address"]), None)
		if stored is not None and reading.measurementId == stored.get("lastMeasurement"):
			return
		waited = self._pending is not None
		extra = self._values(reading, second)
		spoken = [] if waited else [formatReading(reading.value, reading.unit)]
		users = body.users(self.device)
		if "userName" in extra:
			spoken.append(extra["userName"])
		elif users and str(extra.get("user")) not in users:
			# Translators: spoken when the weighed user has no profile. {number} is given by the scale.
			spoken.append(_("No profile for user number {number}").format(number=extra.get("user")))
		if "heartRate" in extra:
			# Translators: heart rate measured while weighing.
			spoken.append(_("heart rate {value}").format(value=extra["heartRate"]))
		if "bodyFat" in extra:
			# Translators: body fat percentage after weighing.
			spoken.append(_("body fat {value} percent").format(value=extra["bodyFat"]))
		self.latest = self.lastStable = reading
		tones.beep(880, 80)
		self.stop(", ".join(spoken))
		try:
			if stored is not None:
				stored["lastMeasurement"] = reading.measurementId
				store.saveConfig(config)
			index = store.addRecord(self.device, reading, extra=extra)
		except OSError:
			# Translators: spoken when the history file cannot be written, for example while it is open in Excel.
			ui.message(_("Could not save to the history."))
			return
		self._view.onRecorded(index, reading)

	def _stoppedMessage(self):
		if not self._everSeen:
			# Translators: spoken when nothing was received from the device.
			return _("No signal from the device. Stopped.")
		kind = self._profile.kind
		if kind == KIND_THERMOMETER:
			# Translators: spoken when the thermometer stops sending.
			return _("Thermometer is off. Reading stopped.")
		if kind == KIND_HEART:
			# Translators: spoken when the heart rate monitor stops sending.
			return _("Heart rate monitor stopped sending. Reading stopped.")
		if kind == KIND_DISTANCE:
			# Translators: spoken when the distance meter stops sending.
			return _("Distance meter is off. Reading stopped.")
		# Translators: spoken when the scale was switched off and reading ends.
		return _("Scale is off. Reading stopped.")

	def _tick(self):
		if self._timer is None:
			return
		now = time.monotonic()
		self._ticks += 1
		try:
			self._listener.ensureScanning()
		except Exception:
			pass
		if self._profile.kind == KIND_BODY:
			if now - self._startTime >= _BODY_TIMEOUT and self._pending is None:
				if self._everSeen:
					# Translators: spoken when the scale was heard but gave no new settled weight.
					self.stop(_("Scale found, but no new stable weight. Stopped."))
				else:
					# Translators: spoken when nothing was received from the scale.
					self.stop(_("No signal from the scale. Stopped."))
				return
			if self._ticks % _BEEP_EVERY == 0:
				tones.beep(550, 40)
		else:
			# A scale that was switched off stops sending, so end the session by itself.
			limit = _SIGNAL_TIMEOUT if self._everSeen else _FIRST_SIGNAL_TIMEOUT
			if self._profile.kind == KIND_THERMOMETER:
				# It is often watched from another room, where packets get lost.
				limit = max(limit, 60)
			if getattr(self._profile, "notifies", False):
				# A connected device may stop advertising and send only when it measures.
				limit = 120
			if now - self._lastSeen > limit:
				self.stop(self._stoppedMessage())
				return
			onTick = getattr(self._view, "onTick", None)
			if callable(onTick):
				onTick(now)
			every = int(self.speech) if self.speech.isdigit() else 0
			if every and self.latest:
				checker = getattr(self._view, "shouldSpeakInterval", None)
				if callable(checker):
					if checker(every, now, self._lastSpoke):
						self.speakNow()
				elif now - self._lastSpoke >= every - 0.5:
					self.speakNow()
		self._timer = wx.CallLater(1000, self._tick)
