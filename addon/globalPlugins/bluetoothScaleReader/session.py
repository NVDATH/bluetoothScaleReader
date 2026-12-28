# -*- coding: utf-8 -*-
"""One reading session: a single weighing for body scales, continuous for kitchen scales."""

import time

import addonHandler
import tones
import ui
import wx

import asyncio
import threading

from bleak import BleakClient
from logHandler import log

from . import custom, gatt, store, xiaomi
from .profiles import KIND_BODY, KIND_HEART, KIND_THERMOMETER, PROFILES
from .scanner import Listener
from .target import TargetTracker

addonHandler.initTranslation()

_BODY_TIMEOUT = 120
_BEEP_EVERY = 2
_SIGNAL_TIMEOUT = 15
_FIRST_SIGNAL_TIMEOUT = 60


def formatReading(value, unit):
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
	"""view receives onReading(reading), onRecorded(index, reading) and onEnded(message)."""

	def __init__(self, device, view):
		self.device = device
		self._view = view
		if device["profile"] == xiaomi.PROFILE_ID:
			self._profile = xiaomi.XiaomiScaleProfile(device["address"], store.unprotect(device.get("bindkey", "")))
		elif device["profile"] == custom.PROFILE_ID:
			self._profile = custom.CustomProfile(device["spec"])
		else:
			self._profile = PROFILES[device["profile"]]
		self._connection = None
		self._warnedKey = False
		self._listener = Listener(self._onData)
		self._gattStopEvent = None
		self._gattFuture = None
		self._connecting = False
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
		self._alertTarget = 0.0
		self._spokenProbes = ()
		self._warnedProbe = False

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
		self._listener.stop()
		self._closeGatt()
		if self._connection is not None:
			self._connection.close()
			self._connection = None
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)

	def _closeGatt(self):
		stopEv, self._gattStopEvent = self._gattStopEvent, None
		loop, self._gattFuture = self._gattFuture, None
		self._connecting = False
		if stopEv is not None and loop is not None:
			try:
				loop.call_soon_threadsafe(stopEv.set)
			except Exception:
				pass

	def _connectHeartRate(self, address):
		if self._connecting or self._gattFuture is not None or self._timer is None:
			return
		self._connecting = True
		threading.Thread(
			target=self._gattWorker,
			args=(address,),
			name="BluetoothScaleReaderGATT",
			daemon=True,
		).start()

	def _gattWorker(self, address):
		loop = asyncio.new_event_loop()
		asyncio.set_event_loop(loop)
		stopEv = asyncio.Event()
		self._gattStopEvent = stopEv
		self._gattFuture = loop
		try:
			loop.run_until_complete(self._runHeartRateClient(address, stopEv))
		finally:
			try:
				loop.close()
			except Exception:
				pass
			wx.CallAfter(self._onGattClosed)

	async def _runHeartRateClient(self, address, stopEv):
		from bleak import BleakScanner
		try:
			device = await BleakScanner.find_device_by_address(address, timeout=10.0)
			if device is None:
				return
			async with BleakClient(device, timeout=15.0) as client:
				self._connecting = False
				wx.CallAfter(ui.message, _("Connected."))
				await client.start_notify(self._profile.CHAR_UUID, self._onGattNotify)
				await stopEv.wait()
				try:
					await client.stop_notify(self._profile.CHAR_UUID)
				except Exception:
					pass
		except asyncio.CancelledError:
			pass
		except Exception:
			log.error("bluetoothScaleReader: GATT connection failed", exc_info=True)

	def _onGattClosed(self):
		self._connecting = False
		self._gattFuture = None
		self._gattStopEvent = None

	def _onGattNotify(self, sender, data):
		wx.CallAfter(self._handleHeartRateData, bytes(data))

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
		if self._profile.kind == KIND_HEART:
			reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
			if address != self.device["address"] and reading is None:
				return
			self._lastSeen = now
			self._everSeen = True
			if reading is not None and reading.stable and reading.value > 0:
				self._processContinuousReading(reading, now)
			self._connectHeartRate(address)
			return
		if address != self.device["address"]:
			return
		self._lastSeen = now
		self._everSeen = True
		if getattr(self._profile, "notifies", False) and custom.NOTIFY_KEY not in serviceData:
			if self._connection is None or self._connection.finished:
				self._connection = gatt.NotifyConnection(
					bleDevice or address, self._profile.characteristic, self._onNotify)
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
			if reading.stable and not reading.removed:
				self._finishWeighing(reading)
			return
		self._raw = reading
		# Adding 0.0 turns -0.0 into 0.0.
		reading = reading._replace(value=round(reading.value - self._offset, 2) + 0.0)
		self._processContinuousReading(reading, now)

	def _processContinuousReading(self, reading, now):
		self.latest = reading
		event = self.tracker.update(reading.value, reading.stable)
		text = None
		if reading.stable:
			# An emptied pan must not replace the weight that can still be saved.
			if reading.value > 0:
				self.lastStable = reading
			if self._spoken is None or abs(reading.value - self._spoken) >= 0.005:
				self._spoken = reading.value
				if self.speech == "change":
					formatter = getattr(self._view, "formatSpokenReading", None)
					text = formatter(reading) if callable(formatter) else formatReading(reading.value, reading.unit)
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
				amount=formatReading(reading.value - self.tracker.target, reading.unit))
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
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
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

	def _finishWeighing(self, reading):
		# The scale keeps advertising the previous result, so skip one that was already saved.
		config = store.loadConfig()
		stored = next((d for d in config["devices"] if d["address"] == self.device["address"]), None)
		if stored is not None and reading.measurementId == stored.get("lastMeasurement"):
			return
		self.latest = self.lastStable = reading
		tones.beep(880, 80)
		self.stop(formatReading(reading.value, reading.unit))
		try:
			if stored is not None:
				stored["lastMeasurement"] = reading.measurementId
				store.saveConfig(config)
			index = store.addRecord(self.device, reading)
		except OSError:
			# Translators: spoken when the history file cannot be written, for example while it is open in Excel.
			ui.message(_("Could not save to the history."))
			return
		self._view.onRecorded(index, reading)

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
			if now - self._startTime >= _BODY_TIMEOUT:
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
			if getattr(self._profile, "notifies", False):
				# A connected device may stop advertising and send only when it measures.
				limit = 120
			if now - self._lastSeen > limit:
				if self._everSeen and self._profile.kind == KIND_THERMOMETER:
					# Translators: spoken when the thermometer stops sending.
					self.stop(_("Thermometer is off. Reading stopped."))
				elif self._everSeen:
					# Translators: spoken when the scale was switched off and reading ends.
					self.stop(_("Scale is off. Reading stopped."))
				else:
					# Translators: spoken when nothing was received from the scale.
					self.stop(_("No signal from the scale. Stopped."))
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
