# -*- coding: utf-8 -*-
"""One reading session: a single weighing for body scales, continuous for kitchen scales."""

import time

import addonHandler
import tones
import ui
import wx

from . import store
from .profiles import KIND_BODY, PROFILES
from .scanner import Listener
from .target import TargetTracker

addonHandler.initTranslation()

_BODY_TIMEOUT = 120
_BEEP_EVERY = 2
_SIGNAL_TIMEOUT = 15
_FIRST_SIGNAL_TIMEOUT = 60


def formatReading(value, unit):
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


class Session:
	"""view receives onReading(reading), onRecorded(index, reading) and onEnded(message)."""

	def __init__(self, device, view):
		self.device = device
		self._view = view
		self._profile = PROFILES[device["profile"]]
		self._listener = Listener(self._onData)
		self._timer = None
		self.tracker = TargetTracker()
		# "off", "change", or a number of seconds as text.
		self.speech = "change"
		self.latest = None
		self.lastStable = None
		self._spoken = None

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
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)

	def _onData(self, address, name, manufacturerData, serviceData, rssi):
		if self._timer is None or address != self.device["address"]:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decode(manufacturerData, serviceData)
		if reading is None:
			return
		if not reading.unit:
			if not self._warnedUnit:
				self._warnedUnit = True
				# Translators: spoken when the scale uses a unit that cannot be read.
				ui.message(_("Set the scale unit to grams."))
			return
		if self._profile.kind == KIND_BODY:
			if reading.stable and not reading.removed:
				self._finishWeighing(reading)
			return
		self.latest = reading
		event = self.tracker.update(reading.value, reading.stable)
		text = None
		if reading.stable:
			self.lastStable = reading
			if self._spoken is None or abs(reading.value - self._spoken) >= 0.005:
				self._spoken = reading.value
				if self.speech == "change":
					text = formatReading(reading.value, reading.unit)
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

	def speakNow(self):
		reading = self.latest or self.lastStable
		if reading is None:
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
			return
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
			if now - self._lastSeen > limit:
				if self._everSeen:
					# Translators: spoken when the scale was switched off and reading ends.
					self.stop(_("Scale is off. Reading stopped."))
				else:
					# Translators: spoken when nothing was received from the scale.
					self.stop(_("No signal from the scale. Stopped."))
				return
			every = int(self.speech) if self.speech.isdigit() else 0
			if every and self.latest and now - self._lastSpoke >= every - 0.5:
				self.speakNow()
		self._timer = wx.CallLater(1000, self._tick)
