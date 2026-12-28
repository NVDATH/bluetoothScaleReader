# Bluetooth Scale Reader patch 7: add duration timer and display/speech checkboxes for heart rate metrics

Files to open before applying: session.py, window.py

@@@ PATCH 1/4 | globalPlugins/bluetoothScaleReader/session.py | Allow Session to provide custom spoken text via view.formatSpokenReading when available
@@@ OLD
			if self._spoken is None or abs(reading.value - self._spoken) >= 0.005:
				self._spoken = reading.value
				if self.speech == "change":
					text = formatReading(reading.value, reading.unit)
@@@ NEW
			if self._spoken is None or abs(reading.value - self._spoken) >= 0.005:
				self._spoken = reading.value
				if self.speech == "change":
					formatter = getattr(self._view, "formatSpokenReading", None)
					text = formatter(reading) if callable(formatter) else formatReading(reading.value, reading.unit)
@@@ END

@@@ PATCH 2/4 | globalPlugins/bluetoothScaleReader/session.py | Use custom spoken formatter in speakNow when available
@@@ OLD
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
@@@ NEW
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
@@@ END

@@@ PATCH 3/4 | globalPlugins/bluetoothScaleReader/window.py | Add time import and display/speech checkboxes for heart rate metrics (current, avg, min, max, duration)
@@@ OLD
import addonHandler
import ui
import wx
from gui import guiHelper

from . import store
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN
from .session import Session, formatReading

addonHandler.initTranslation()

_SPEECH = ("off", "change", "3", "5", "10")


def _number(text):
	try:
		value = float(text.strip().replace(",", "."))
	except ValueError:
		return 0.0
	return value if 0 < value < 100000 else 0.0


class ReadWindow(wx.Dialog):
	def __init__(self, parent, device, onClosed):
		# Translators: title of the reading window. {name} is the name of the device.
		super().__init__(parent, title=_("Read {name}").format(name=device["name"]))
		self.device = device
		self._onClosed = onClosed
		self._kind = device["kind"]
		self._body = self._kind == KIND_BODY
		self._kitchen = self._kind == KIND_KITCHEN
		self._heart = self._kind == KIND_HEART
		self._recordIndex = None
		self._samples = []
		self.session = None
		options = device.get("options", {})
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.current = helper.addLabeledControl(
			# Translators: label of the read-only field with the reading status and value.
			_("Stat&us:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(340, 60))
		if not self._body:
			# addLabeledControl does not support wx.Gauge.
			# Translators: label of the progress bar toward the target value.
			helper.addItem(wx.StaticText(self, label=_("Progress to target:")))
			self.gauge = helper.addItem(wx.Gauge(self, range=100, size=(340, 20)))
			targetLabel = (
				# Translators: label of the target heart rate field.
				_("&Target heart rate in bpm (empty for none):")
				if self._heart else
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):")
			)
			self.target = helper.addLabeledControl(
				targetLabel, wx.TextCtrl,
				value=options.get("target", ""), style=wx.TE_PROCESS_ENTER)
			choices = [
				# Translators: a choice of how the reading is spoken.
				_("Off"),
				# Translators: a choice of how the reading is spoken.
				_("When it changes"),
			]
			# Translators: a choice of how the reading is spoken.
			choices += [_("Every {seconds} seconds").format(seconds=s) for s in _SPEECH[2:]]
			speechLabel = (
				# Translators: label of the choice of how heart rate is spoken.
				_("&Speak heart rate:")
				if self._heart else
				# Translators: label of the choice of how the weight is spoken.
				_("&Speak the weight:")
			)
			self.speech = helper.addLabeledControl(speechLabel, wx.Choice, choices=choices)
			defaultSpeech = "5" if self._heart else "change"
			speech = options.get("speech", defaultSpeech)
			self.speech.SetSelection(_SPEECH.index(speech) if speech in _SPEECH else 1)
			self.target.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.target.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
@@@ NEW
import time

import addonHandler
import ui
import wx
from gui import guiHelper

from . import store
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN
from .session import Session, formatReading

addonHandler.initTranslation()

_SPEECH = ("off", "change", "3", "5", "10")

_HR_METRICS = (
	# Translators: checkbox label for current heart rate.
	("current", _("Current")),
	# Translators: checkbox label for average heart rate.
	("avg", _("Average")),
	# Translators: checkbox label for minimum heart rate.
	("min", _("Minimum")),
	# Translators: checkbox label for maximum heart rate.
	("max", _("Maximum")),
	# Translators: checkbox label for elapsed duration.
	("duration", _("Duration")),
)


def _number(text):
	try:
		value = float(text.strip().replace(",", "."))
	except ValueError:
		return 0.0
	return value if 0 < value < 100000 else 0.0


def _formatDuration(seconds):
	seconds = max(0, int(round(seconds)))
	hours, rem = divmod(seconds, 3600)
	minutes, secs = divmod(rem, 60)
	if hours:
		return f"{hours}:{minutes:02d}:{secs:02d}"
	return f"{minutes:02d}:{secs:02d}"


def _formatDurationSpoken(seconds):
	seconds = max(0, int(round(seconds)))
	hours, rem = divmod(seconds, 3600)
	minutes, secs = divmod(rem, 60)
	parts = []
	if hours:
		# Translators: hours in elapsed duration.
		parts.append(_("{hours} hr").format(hours=hours))
	if minutes:
		# Translators: minutes in elapsed duration.
		parts.append(_("{minutes} min").format(minutes=minutes))
	if secs or not parts:
		# Translators: seconds in elapsed duration.
		parts.append(_("{seconds} sec").format(seconds=secs))
	return " ".join(parts)


class ReadWindow(wx.Dialog):
	def __init__(self, parent, device, onClosed):
		# Translators: title of the reading window. {name} is the name of the device.
		super().__init__(parent, title=_("Read {name}").format(name=device["name"]))
		self.device = device
		self._onClosed = onClosed
		self._kind = device["kind"]
		self._body = self._kind == KIND_BODY
		self._kitchen = self._kind == KIND_KITCHEN
		self._heart = self._kind == KIND_HEART
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._lastReading = None
		self.session = None
		options = device.get("options", {})
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.current = helper.addLabeledControl(
			# Translators: label of the read-only field with the reading status and value.
			_("Stat&us:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(380, 65))
		if self._heart:
			showDefaults = {"current": True, "avg": True, "min": True, "max": True, "duration": True}
			speakDefaults = {"current": True, "avg": False, "min": False, "max": False, "duration": False}
			savedShow = options.get("showFields", showDefaults)
			savedSpeak = options.get("speakFields", speakDefaults)
			self._showChecks = {}
			self._speakChecks = {}
			# Translators: group label for checkboxes controlling what appears in the status field.
			helper.addItem(wx.StaticText(self, label=_("Show in status field:")))
			showRow = wx.BoxSizer(wx.HORIZONTAL)
			for key, label in _HR_METRICS:
				cb = wx.CheckBox(self, label=label)
				cb.SetValue(bool(savedShow.get(key, showDefaults[key])))
				cb.Bind(wx.EVT_CHECKBOX, self._onFieldOptionChanged)
				showRow.Add(cb, flag=wx.RIGHT, border=8)
				self._showChecks[key] = cb
			helper.addItem(showRow)
			# Translators: group label for checkboxes controlling what is spoken automatically.
			helper.addItem(wx.StaticText(self, label=_("Speak automatically:")))
			speakRow = wx.BoxSizer(wx.HORIZONTAL)
			for key, label in _HR_METRICS:
				cb = wx.CheckBox(self, label=label)
				cb.SetValue(bool(savedSpeak.get(key, speakDefaults[key])))
				cb.Bind(wx.EVT_CHECKBOX, self._onFieldOptionChanged)
				speakRow.Add(cb, flag=wx.RIGHT, border=8)
				self._speakChecks[key] = cb
			helper.addItem(speakRow)
		if not self._body:
			# addLabeledControl does not support wx.Gauge.
			# Translators: label of the progress bar toward the target value.
			helper.addItem(wx.StaticText(self, label=_("Progress to target:")))
			self.gauge = helper.addItem(wx.Gauge(self, range=100, size=(380, 20)))
			targetLabel = (
				# Translators: label of the target heart rate field.
				_("&Target heart rate in bpm (empty for none):")
				if self._heart else
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):")
			)
			self.target = helper.addLabeledControl(
				targetLabel, wx.TextCtrl,
				value=options.get("target", ""), style=wx.TE_PROCESS_ENTER)
			choices = [
				# Translators: a choice of how the reading is spoken.
				_("Off"),
				# Translators: a choice of how the reading is spoken.
				_("When it changes"),
			]
			# Translators: a choice of how the reading is spoken.
			choices += [_("Every {seconds} seconds").format(seconds=s) for s in _SPEECH[2:]]
			speechLabel = (
				# Translators: label of the choice of how heart rate is spoken.
				_("&Speak interval:")
				if self._heart else
				# Translators: label of the choice of how the weight is spoken.
				_("&Speak the weight:")
			)
			self.speech = helper.addLabeledControl(speechLabel, wx.Choice, choices=choices)
			defaultSpeech = "5" if self._heart else "change"
			speech = options.get("speech", defaultSpeech)
			self.speech.SetSelection(_SPEECH.index(speech) if speech in _SPEECH else 1)
			self.target.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.target.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
@@@ END

@@@ PATCH 4/4 | globalPlugins/bluetoothScaleReader/window.py | Format heart rate status and speech according to checked metrics and track elapsed time
@@@ OLD
	def startReading(self):
		if self.session is not None and self.session.active:
			return
		session = Session(self.device, self)
		self.session = session
		self._recordIndex = None
		self._samples = []
		if not self._body:
			self._apply()
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		waitText = (
			# Translators: shown before the first heart rate arrives.
			_("Waiting for the heart rate monitor")
			if self._heart else
			# Translators: shown before the first weight arrives.
			_("Waiting for the scale")
		)
		self.current.SetValue(waitText)
		if self.again.HasFocus():
			self.current.SetFocus()
		self.again.Disable()

	def stopReading(self):
		if self.session is not None:
			self.session.stop()

	def _onLeaveField(self, evt):
		# Focus also leaves a field while the window is being destroyed.
		if self and not self.IsBeingDeleted():
			self._apply()
		evt.Skip()

	def _apply(self, announce=False):
		session = self.session
		if session is None:
			return
		tracker = session.tracker
		target = _number(self.target.GetValue())
		if (target, 0.0) != (tracker.target, tracker.tolerance):
			weight = tracker.weight
			tracker.reset()
			tracker.weight = weight
			tracker.target, tracker.tolerance = target, 0.0
		session.speech = _SPEECH[max(0, self.speech.GetSelection())]
		options = {
			"target": self.target.GetValue().strip(),
			"speech": session.speech,
		}
		if options != self.device.get("options"):
			self.device["options"] = options
			try:
				store.updateDevice(self.device["address"], "options", options)
			except OSError:
				pass
		self._updateGauge()
		if announce:
			if target:
				unit = "bpm" if self._heart else "g"
				# Translators: spoken after setting the target.
				ui.message(_("Target {weight}.").format(weight=formatReading(target, unit)))
			else:
				# Translators: spoken when the target is empty or not a number.
				ui.message(_("No target."))

	def _show(self, text):
		# Unchanged text is not set again, so a braille display does not jump.
		if self.current.GetValue() != text:
			self.current.SetValue(text)

	def _updateGauge(self):
		"""NVDA beeps for the progress bar of the focused window when its value changes."""
		state = self.session.tracker.gauge()
		if state is None:
			self.gauge.SetValue(0)
			return
		value, full = state
		if self.gauge.GetRange() != full:
			self.gauge.SetRange(full)
		self.gauge.Show(True)
		self.gauge.Enable(True)
		self.gauge.SetValue(value)

	def onReading(self, reading):
		text = formatReading(reading.value, reading.unit)
		if self._heart:
			val = int(round(reading.value))
			if val > 0:
				self._samples.append(val)
			if self._samples:
				avgVal = int(round(sum(self._samples) / len(self._samples)))
				minVal = min(self._samples)
				maxVal = max(self._samples)
				# Translators: heart rate reading with session average, minimum, and maximum.
				text = _("{current} (Avg: {avg}, Min: {min}, Max: {max})").format(
					current=text, avg=avgVal, min=minVal, max=maxVal)
		elif not reading.stable:
			# Translators: shown for a weight that is still changing.
			text = _("{weight}, settling").format(weight=text)
		else:
			# Translators: shown for a weight that is no longer changing.
			text = _("{weight}, stable").format(weight=text)
		if not self._body:
			self._updateGauge()
		percent = self.session.tracker.percent()
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		self._show(text)
@@@ NEW
	def startReading(self):
		if self.session is not None and self.session.active:
			return
		session = Session(self.device, self)
		self.session = session
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._lastReading = None
		if not self._body:
			self._apply()
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		waitText = (
			# Translators: shown before the first heart rate arrives.
			_("Waiting for the heart rate monitor")
			if self._heart else
			# Translators: shown before the first weight arrives.
			_("Waiting for the scale")
		)
		self.current.SetValue(waitText)
		if self.again.HasFocus():
			self.current.SetFocus()
		self.again.Disable()

	def stopReading(self):
		if self.session is not None:
			self.session.stop()

	def _onLeaveField(self, evt):
		# Focus also leaves a field while the window is being destroyed.
		if self and not self.IsBeingDeleted():
			self._apply()
		evt.Skip()

	def _onFieldOptionChanged(self, evt):
		self._apply()
		if self._heart and self._lastReading is not None:
			self._show(self._formatHeartDisplay(self._lastReading))

	def _apply(self, announce=False):
		session = self.session
		if session is None:
			return
		tracker = session.tracker
		target = _number(self.target.GetValue())
		if (target, 0.0) != (tracker.target, tracker.tolerance):
			weight = tracker.weight
			tracker.reset()
			tracker.weight = weight
			tracker.target, tracker.tolerance = target, 0.0
		session.speech = _SPEECH[max(0, self.speech.GetSelection())]
		options = {
			"target": self.target.GetValue().strip(),
			"speech": session.speech,
		}
		if self._heart:
			options["showFields"] = {k: cb.GetValue() for k, cb in self._showChecks.items()}
			options["speakFields"] = {k: cb.GetValue() for k, cb in self._speakChecks.items()}
		if options != self.device.get("options"):
			self.device["options"] = options
			try:
				store.updateDevice(self.device["address"], "options", options)
			except OSError:
				pass
		self._updateGauge()
		if announce:
			if target:
				unit = "bpm" if self._heart else "g"
				# Translators: spoken after setting the target.
				ui.message(_("Target {weight}.").format(weight=formatReading(target, unit)))
			else:
				# Translators: spoken when the target is empty or not a number.
				ui.message(_("No target."))

	def _show(self, text):
		# Unchanged text is not set again, so a braille display does not jump.
		if self.current.GetValue() != text:
			self.current.SetValue(text)

	def _updateGauge(self):
		"""NVDA beeps for the progress bar of the focused window when its value changes."""
		state = self.session.tracker.gauge()
		if state is None:
			self.gauge.SetValue(0)
			return
		value, full = state
		if self.gauge.GetRange() != full:
			self.gauge.SetRange(full)
		self.gauge.Show(True)
		self.gauge.Enable(True)
		self.gauge.SetValue(value)

	def _heartStats(self, reading):
		curVal = int(round(reading.value))
		if self._samples:
			avgVal = int(round(sum(self._samples) / len(self._samples)))
			minVal = min(self._samples)
			maxVal = max(self._samples)
		else:
			avgVal = minVal = maxVal = curVal
		elapsed = (time.monotonic() - self._hrStartTime) if self._hrStartTime is not None else 0
		return curVal, avgVal, minVal, maxVal, elapsed

	def _formatHeartParts(self, reading, checks, spoken=False):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(reading)
		parts = []
		if checks["current"].GetValue():
			parts.append(formatReading(curVal, "bpm"))
		if checks["avg"].GetValue():
			# Translators: average heart rate over elapsed session time.
			parts.append(_("Avg {value} bpm").format(value=avgVal))
		if checks["min"].GetValue():
			# Translators: minimum heart rate in session.
			parts.append(_("Min {value} bpm").format(value=minVal))
		if checks["max"].GetValue():
			# Translators: maximum heart rate in session.
			parts.append(_("Max {value} bpm").format(value=maxVal))
		if checks["duration"].GetValue():
			durText = _formatDurationSpoken(elapsed) if spoken else _formatDuration(elapsed)
			# Translators: elapsed duration of heart rate session.
			parts.append(_("Time {duration}").format(duration=durText))
		if not parts:
			parts.append(formatReading(curVal, "bpm"))
		return ", ".join(parts)

	def _formatHeartDisplay(self, reading):
		text = self._formatHeartParts(reading, self._showChecks, spoken=False)
		percent = self.session.tracker.percent() if self.session is not None else None
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		return text

	def formatSpokenReading(self, reading):
		if not self._heart:
			text = formatReading(reading.value, reading.unit)
			if not reading.stable:
				text = _("{weight}, settling").format(weight=text)
			return text
		return self._formatHeartParts(reading, self._speakChecks, spoken=True)

	def onReading(self, reading):
		self._lastReading = reading
		if self._heart:
			val = int(round(reading.value))
			if val > 0:
				if self._hrStartTime is None:
					self._hrStartTime = time.monotonic()
				self._samples.append(val)
			self._updateGauge()
			self._show(self._formatHeartDisplay(reading))
			return
		text = formatReading(reading.value, reading.unit)
		if not reading.stable:
			# Translators: shown for a weight that is still changing.
			text = _("{weight}, settling").format(weight=text)
		else:
			# Translators: shown for a weight that is no longer changing.
			text = _("{weight}, stable").format(weight=text)
		if not self._body:
			self._updateGauge()
		percent = self.session.tracker.percent()
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		self._show(text)
@@@ END
