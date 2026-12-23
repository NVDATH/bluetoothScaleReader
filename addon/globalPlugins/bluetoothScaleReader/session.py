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

addonHandler.initTranslation()

_BODY_TIMEOUT = 120
_BEEP_EVERY = 2
_SIGNAL_TIMEOUT = 7
_REPEAT_EVERY = 5
_IDLE_STOP = 600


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
	def __init__(self, device, onEnd, onRecorded):
		self.device = device
		self._profile = PROFILES[device["profile"]]
		self._onEnd = onEnd
		self._onRecorded = onRecorded
		self._listener = Listener(self._onData)
		self._timer = None
		self.lastStable = None
		self._spoken = None

	def start(self):
		if not self._listener.start():
			return False
		self._startTime = self._lastSeen = self._lastSpoke = time.monotonic()
		self._ticks = 0
		self._signal = False
		self._everSeen = False
		self._warnedUnit = False
		self._timer = wx.CallLater(1000, self._tick)
		return True

	def stop(self):
		if self._timer is not None:
			self._timer.Stop()
			self._timer = None
		self._listener.stop()
		self._onEnd(self)

	def _onData(self, address, name, manufacturerData, serviceData, rssi):
		if self._timer is None or address != self.device["address"]:
			return
		self._lastSeen = time.monotonic()
		self._signal = self._everSeen = True
		reading = self._profile.decode(manufacturerData, serviceData)
		if reading is None:
			return
		if not reading.unit:
			if not self._warnedUnit:
				self._warnedUnit = True
				# Translators: spoken when the scale uses a unit that cannot be read.
				ui.message(_("Set the scale unit to grams."))
			return
		if not reading.stable or reading.removed:
			return
		if self._profile.kind == KIND_BODY:
			self._finishWeighing(reading)
			return
		self.lastStable = reading
		if self._spoken is None or abs(reading.value - self._spoken) >= 0.005:
			self._spoken = reading.value
			tones.beep(880, 40)
			self._speakLast()

	def _speakLast(self):
		self._lastSpoke = time.monotonic()
		ui.message(formatReading(self.lastStable.value, self.lastStable.unit))

	def _finishWeighing(self, reading):
		# The scale keeps advertising the previous result, so skip one that was already saved.
		config = store.loadConfig()
		stored = next((d for d in config["devices"] if d["address"] == self.device["address"]), None)
		if stored is not None and reading.measurementId == stored.get("lastMeasurement"):
			return
		self.lastStable = reading
		self.stop()
		tones.beep(880, 80)
		ui.message(formatReading(reading.value, reading.unit))
		try:
			if stored is not None:
				stored["lastMeasurement"] = reading.measurementId
				store.saveConfig(config)
			index = store.addRecord(self.device, reading)
		except OSError:
			# Translators: spoken when the history file cannot be written, for example while it is open in Excel.
			ui.message(_("Could not save to the history."))
			return
		self._onRecorded(index, reading)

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
				everSeen = self._everSeen
				self.stop()
				if everSeen:
					# Translators: spoken when the scale was heard but gave no new settled weight.
					ui.message(_("Scale found, but no new stable weight. Stopped."))
				else:
					# Translators: spoken when nothing was received from the scale.
					ui.message(_("No signal from the scale. Stopped."))
				return
			if self._ticks % _BEEP_EVERY == 0:
				tones.beep(550, 40)
		else:
			if self._signal and now - self._lastSeen > _SIGNAL_TIMEOUT:
				self._signal = False
				self._spoken = None
				# Translators: spoken when the scale stops sending, for example when it switches off.
				ui.message(_("No signal from the scale."))
			if now - self._lastSeen > _IDLE_STOP:
				self.stop()
				# Translators: spoken when reading stops by itself after a long time without signal.
				ui.message(_("Scale reading stopped."))
				return
			repeat = store.loadConfig()["repeatKitchen"] if self._ticks % _REPEAT_EVERY == 0 else False
			if repeat and self._signal and self.lastStable and now - self._lastSpoke >= _REPEAT_EVERY - 1:
				self._speakLast()
		self._timer = wx.CallLater(1000, self._tick)
