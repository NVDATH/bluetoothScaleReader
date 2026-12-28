# Bluetooth Scale Reader patch 8: CustomCheckListBox for heart rate fields, detailed workout session logging, and prompt on stop

Files to open before applying: store.py, window.py, dialogs.py, session.py

@@@ PATCH 1/6 | globalPlugins/bluetoothScaleReader/store.py | Add detailed session fields (duration, avg, min, max, samples) to history.csv schema
@@@ OLD
DATA_DIR = os.path.join(globalVars.appArgs.configPath, "bluetoothScaleReader")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
FIELDS = ("date", "time", "device", "kind", "value", "unit", "note")
@@@ NEW
DATA_DIR = os.path.join(globalVars.appArgs.configPath, "bluetoothScaleReader")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
FIELDS = ("date", "time", "device", "kind", "value", "unit", "duration", "avg", "min", "max", "samples", "note")
@@@ END

@@@ PATCH 2/6 | globalPlugins/bluetoothScaleReader/store.py | Support optional extra fields in addRecord and add renameRecord helper
@@@ OLD
def addRecord(device, reading, note=""):
	now = time.localtime()
	rows = loadHistory()
	rows.append({
		"date": time.strftime("%Y-%m-%d", now),
		"time": time.strftime("%H:%M:%S", now),
		"device": device["name"],
		"kind": device["kind"],
		"value": f"{reading.value:.2f}",
		"unit": reading.unit,
		"note": note,
	})
	saveHistory(rows)
	return len(rows) - 1


def setNote(index, note):
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index]["note"] = note
		saveHistory(rows)
@@@ NEW
def addRecord(device, reading, note="", extra=None):
	now = time.localtime()
	rows = loadHistory()
	record = {
		"date": time.strftime("%Y-%m-%d", now),
		"time": time.strftime("%H:%M:%S", now),
		"device": device["name"],
		"kind": device["kind"],
		"value": f"{reading.value:.2f}",
		"unit": reading.unit,
		"duration": "",
		"avg": "",
		"min": "",
		"max": "",
		"samples": "",
		"note": note,
	}
	if extra:
		record.update(extra)
	rows.append(record)
	saveHistory(rows)
	return len(rows) - 1


def setNote(index, note):
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index]["note"] = note
		saveHistory(rows)


def updateRecord(index, **fields):
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index].update(fields)
		saveHistory(rows)
@@@ END

@@@ PATCH 3/6 | globalPlugins/bluetoothScaleReader/session.py | Add userStopped flag to onEnded callback so ReadWindow can prompt to save on stop
@@@ OLD
	def stop(self, message=None):
		if self._timer is None:
			return
		self._timer.Stop()
		self._timer = None
		self._listener.stop()
		self._closeGatt()
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)
@@@ NEW
	def stop(self, message=None):
		if self._timer is None:
			return
		self._timer.Stop()
		self._timer = None
		self._listener.stop()
		self._closeGatt()
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)
@@@ END

@@@ PATCH 4/6 | globalPlugins/bluetoothScaleReader/window.py | Replace individual checkboxes with two CustomCheckListBox controls and prompt to save heart rate session on stop
@@@ OLD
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
@@@ NEW
import time

import addonHandler
import gui
import ui
import wx
from gui import guiHelper

from . import dialogs, store
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN
from .session import Session, formatReading

addonHandler.initTranslation()

_SPEECH = ("off", "change", "3", "5", "10")

_HR_METRIC_KEYS = ["current", "avg", "min", "max", "duration"]


def _hrMetricChoices():
	return [
		# Translators: checkbox option for current heart rate.
		_("Current"),
		# Translators: checkbox option for average heart rate.
		_("Average"),
		# Translators: checkbox option for minimum heart rate.
		_("Minimum"),
		# Translators: checkbox option for maximum heart rate.
		_("Maximum"),
		# Translators: checkbox option for elapsed duration.
		_("Duration"),
	]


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
		self._hrEndTime = None
		self._lastReading = None
		self._closing = False
		self.session = None
		options = device.get("options", {})
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.current = helper.addLabeledControl(
			# Translators: label of the read-only field with the reading status and value.
			_("Stat&us:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(380, 65))
		if self._heart:
			choices = _hrMetricChoices()
			defaultShow = list(_HR_METRIC_KEYS)
			defaultSpeak = ["current"]
			savedShow = options.get("showMetrics", defaultShow)
			savedSpeak = options.get("speakMetrics", defaultSpeak)
			self.showMetricsList = helper.addLabeledControl(
				# Translators: label for CustomCheckListBox choosing metrics shown in status field.
				_("Sh&ow in status field:"),
				gui.nvdaControls.CustomCheckListBox,
				choices=choices,
			)
			self.showMetricsList.CheckedItems = [
				_HR_METRIC_KEYS.index(v) for v in savedShow if v in _HR_METRIC_KEYS
			]
			self.showMetricsList.SetSelection(0)
			self.showMetricsList.Bind(wx.EVT_CHECKLISTBOX, self._onFieldOptionChanged)

			self.speakMetricsList = helper.addLabeledControl(
				# Translators: label for CustomCheckListBox choosing metrics spoken automatically.
				_("Spea&k automatically:"),
				gui.nvdaControls.CustomCheckListBox,
				choices=choices,
			)
			self.speakMetricsList.CheckedItems = [
				_HR_METRIC_KEYS.index(v) for v in savedSpeak if v in _HR_METRIC_KEYS
			]
			self.speakMetricsList.SetSelection(0)
			self.speakMetricsList.Bind(wx.EVT_CHECKLISTBOX, self._onFieldOptionChanged)
@@@ END

@@@ PATCH 5/6 | globalPlugins/bluetoothScaleReader/window.py | Update metric formatting to read CustomCheckListBox, save full heart rate session stats, and prompt user when scanning stops
@@@ OLD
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

	def onRecorded(self, index, reading):
		self._recordIndex = index
		self._show(formatReading(reading.value, reading.unit))
		if store.loadConfig()["askNote"]:
			# Let the weight be spoken before the focus moves.
			wx.CallLater(1500, self._focusNote)

	def _focusNote(self):
		if self:
			self.note.SetFocus()

	def onEnded(self, message):
		self.again.Enable()
		if message:
			self._show(message)

	def _onSay(self, evt):
		if self.session is not None:
			self.session.speakNow()

	def _onTare(self, evt):
		if self.session is not None:
			self.session.tare()

	def _onSave(self, evt):
		note = self.note.GetValue().strip()
		reading = self.lastStable
		if reading is None or (self._body and self._recordIndex is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable weight to save."))
			return
		try:
			if self._body:
				store.setNote(self._recordIndex, note)
			else:
				store.addRecord(self.device, reading, note)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving. {weight} is the saved weight.
		ui.message(_("Saved {weight}.").format(weight=formatReading(reading.value, reading.unit)))

	def _onClose(self, evt):
		self.stopReading()
		self._onClosed(self)
		self.Destroy()
@@@ NEW
	def startReading(self):
		if self.session is not None and self.session.active:
			return
		session = Session(self.device, self)
		self.session = session
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._sessionSaved = False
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

	def _checkedMetricKeys(self, checkList):
		return [_HR_METRIC_KEYS[i] for i in checkList.CheckedItems if 0 <= i < len(_HR_METRIC_KEYS)]

	def _onFieldOptionChanged(self, evt):
		self._apply()
		if self._heart and self._lastReading is not None:
			self._show(self._formatHeartDisplay(self._lastReading))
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
		if self._heart:
			options["showMetrics"] = self._checkedMetricKeys(self.showMetricsList)
			options["speakMetrics"] = self._checkedMetricKeys(self.speakMetricsList)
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

	def _heartStats(self, reading=None):
		curVal = int(round(reading.value)) if reading is not None else (self._samples[-1] if self._samples else 0)
		if self._samples:
			avgVal = int(round(sum(self._samples) / len(self._samples)))
			minVal = min(self._samples)
			maxVal = max(self._samples)
		else:
			avgVal = minVal = maxVal = curVal
		endTime = self._hrEndTime if self._hrEndTime is not None else time.monotonic()
		elapsed = (endTime - self._hrStartTime) if self._hrStartTime is not None else 0
		return curVal, avgVal, minVal, maxVal, elapsed

	def _formatHeartParts(self, reading, selectedKeys, spoken=False):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(reading)
		parts = []
		if "current" in selectedKeys:
			parts.append(formatReading(curVal, "bpm"))
		if "avg" in selectedKeys:
			# Translators: average heart rate over elapsed session time.
			parts.append(_("Avg {value} bpm").format(value=avgVal))
		if "min" in selectedKeys:
			# Translators: minimum heart rate in session.
			parts.append(_("Min {value} bpm").format(value=minVal))
		if "max" in selectedKeys:
			# Translators: maximum heart rate in session.
			parts.append(_("Max {value} bpm").format(value=maxVal))
		if "duration" in selectedKeys:
			durText = _formatDurationSpoken(elapsed) if spoken else _formatDuration(elapsed)
			# Translators: elapsed duration of heart rate session.
			parts.append(_("Time {duration}").format(duration=durText))
		if not parts:
			parts.append(formatReading(curVal, "bpm"))
		return ", ".join(parts)

	def _formatHeartDisplay(self, reading):
		selected = self._checkedMetricKeys(self.showMetricsList)
		text = self._formatHeartParts(reading, selected, spoken=False)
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
		selected = self._checkedMetricKeys(self.speakMetricsList)
		return self._formatHeartParts(reading, selected, spoken=True)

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

	def onRecorded(self, index, reading):
		self._recordIndex = index
		self._show(formatReading(reading.value, reading.unit))
		if store.loadConfig()["askNote"]:
			# Let the weight be spoken before the focus moves.
			wx.CallLater(1500, self._focusNote)

	def _focusNote(self):
		if self:
			self.note.SetFocus()

	def onEnded(self, message):
		if self._heart and self._hrStartTime is not None and self._hrEndTime is None:
			self._hrEndTime = time.monotonic()
		self.again.Enable()
		if message:
			self._show(message)
		if self._heart and self._samples and not self._sessionSaved and not self._closing and not self.IsBeingDeleted():
			wx.CallAfter(self._promptSaveHeartSession)

	def _promptSaveHeartSession(self):
		if not self or self.IsBeingDeleted() or self._sessionSaved or not self._samples:
			return
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		summary = _(
			"Heart rate session ended.\n"
			"Duration: {duration}, Average: {avg} bpm, Min: {min} bpm, Max: {max} bpm ({samples} readings).\n"
			"Do you want to save this session?"
		).format(
			duration=_formatDuration(elapsed),
			avg=avgVal,
			min=minVal,
			max=maxVal,
			samples=len(self._samples),
		)
		# Translators: confirmation dialog after stopping a heart rate session.
		if gui.messageBox(summary, _("Save heart rate session"), wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION, self) != wx.YES:
			return
		defaultTitle = self.note.GetValue().strip() or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
		with dialogs.NoteDialog(self, f"Avg {avgVal} bpm, Min {minVal}, Max {maxVal}, Time {_formatDuration(elapsed)}", defaultTitle) as dlg:
			if dlg.ShowModal() != wx.ID_OK:
				return
			titleNote = dlg.note or defaultTitle
		self._saveHeartSession(titleNote)

	def _saveHeartSession(self, note):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		reading = (self._lastReading or self.lastStable)._replace(value=float(avgVal))
		extra = {
			"duration": _formatDuration(elapsed),
			"avg": str(avgVal),
			"min": str(minVal),
			"max": str(maxVal),
			"samples": str(len(self._samples)),
		}
		try:
			store.addRecord(self.device, reading, note, extra=extra)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return False
		self._sessionSaved = True
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving a heart rate session.
		ui.message(_("Saved session: average {avg} bpm, duration {duration}.").format(
			avg=avgVal, duration=_formatDurationSpoken(elapsed)))
		return True

	def _onSay(self, evt):
		if self.session is not None:
			self.session.speakNow()

	def _onTare(self, evt):
		if self.session is not None:
			self.session.tare()

	def _onSave(self, evt):
		note = self.note.GetValue().strip()
		if self._heart:
			if not self._samples:
				# Translators: spoken when there is no heart rate session to save.
				ui.message(_("No heart rate data to save."))
				return
			if not note:
				note = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
			self._saveHeartSession(note)
			return
		reading = self.lastStable
		if reading is None or (self._body and self._recordIndex is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable weight to save."))
			return
		try:
			if self._body:
				store.setNote(self._recordIndex, note)
			else:
				store.addRecord(self.device, reading, note)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving. {weight} is the saved weight.
		ui.message(_("Saved {weight}.").format(weight=formatReading(reading.value, reading.unit)))

	def _onClose(self, evt):
		self._closing = True
		self.stopReading()
		self._onClosed(self)
		self.Destroy()
@@@ END

@@@ PATCH 6/6 | globalPlugins/bluetoothScaleReader/dialogs.py | Display detailed heart rate session summary (Avg, Min, Max, Duration) in HistoryDialog and allow editing session title/note
@@@ OLD
		fillList(self.list, [
			(
				f"{allRows[i]['date']} {allRows[i]['time']}",
				formatReading(allRows[i]["value"], allRows[i]["unit"]),
				allRows[i]["note"],
				allRows[i]["device"],
			)
			for i in reversed(self._filteredIndices)
		], select)
		hasItems = bool(self._filteredIndices)
		self.edit.Enable(hasItems)
		self.delete.Enable(hasItems)

	def _selected(self):
		"""Return (row in the list, index in the file) or None."""
		row = self.list.GetFirstSelected()
		if row < 0 or row >= len(self._filteredIndices):
			return None
		return (row, self._filteredIndices[len(self._filteredIndices) - 1 - row])

	def _onEdit(self, evt):
		selected = self._selected()
		if selected is None:
			return
		row, index = selected
		record = self._rows[index]
		with NoteDialog(self, formatReading(record["value"], record["unit"]), record["note"]) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			note = dialog.note
@@@ NEW
		fillList(self.list, [
			(
				f"{allRows[i]['date']} {allRows[i]['time']}",
				self._formatHistoryValue(allRows[i]),
				allRows[i]["note"],
				allRows[i]["device"],
			)
			for i in reversed(self._filteredIndices)
		], select)
		hasItems = bool(self._filteredIndices)
		self.edit.Enable(hasItems)
		self.delete.Enable(hasItems)

	def _formatHistoryValue(self, record):
		base = formatReading(record["value"], record["unit"])
		if record.get("kind") == KIND_HEART and record.get("duration"):
			# Translators: detailed heart rate summary in history list.
			return _("Avg {avg} bpm (Min {min}, Max {max}, Time {duration})").format(
				avg=record.get("avg") or int(round(float(record["value"]))),
				min=record.get("min", "-"),
				max=record.get("max", "-"),
				duration=record.get("duration", "-"),
			)
		return base

	def _selected(self):
		"""Return (row in the list, index in the file) or None."""
		row = self.list.GetFirstSelected()
		if row < 0 or row >= len(self._filteredIndices):
			return None
		return (row, self._filteredIndices[len(self._filteredIndices) - 1 - row])

	def _onEdit(self, evt):
		selected = self._selected()
		if selected is None:
			return
		row, index = selected
		record = self._rows[index]
		with NoteDialog(self, self._formatHistoryValue(record), record["note"]) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			note = dialog.note
@@@ END
