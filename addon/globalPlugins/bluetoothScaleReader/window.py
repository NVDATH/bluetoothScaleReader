# -*- coding: utf-8 -*-
"""The reading window: current weight, target, speech options and the note."""

import time

import addonHandler
import gui
import ui
import wx
from gui import guiHelper

from . import dialogs, store
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER
from .session import Session, describe, formatReading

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
		self._thermometer = self._kind == KIND_THERMOMETER
		self._distance = self._kind == KIND_DISTANCE
		self._record = None
		self._samples = []
		self._savedSamples = 0
		self._savedWorkout = ""
		self._prompting = False
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._closing = False
		self.session = None
		options = device.get("options", {})
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.current = helper.addLabeledControl(
			# Translators: label of the read-only field with the reading status and value.
			_("Stat&us:"),
			wx.TextCtrl,
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=(380, 65),
		)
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

			self.workoutMinutes = helper.addLabeledControl(
				# Translators: target workout duration in minutes (0 or empty for no limit).
				_("Workout ti&mer in minutes (empty for none):"),
				wx.TextCtrl,
				value=options.get("workoutMinutes", ""),
				style=wx.TE_PROCESS_ENTER,
			)
			self.workoutMinutes.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.workoutMinutes.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)

			self.autoStopCheck = helper.addItem(
				wx.CheckBox(
					# Translators: checkbox to automatically stop scanning when workout timer finishes.
					self,
					label=_("Automatically stop reading when workout timer &finishes"),
				),
			)
			self.autoStopCheck.SetValue(bool(options.get("autoStopOnFinish", False)))
			self.autoStopCheck.Bind(wx.EVT_CHECKBOX, lambda evt: self._apply())

			self.intervalAlertCheck = helper.addItem(
				wx.CheckBox(
					# Translators: checkbox to enable periodic beep alerts during workout.
					self,
					label=_("Alert &every (minutes):"),
				),
			)
			self.intervalAlertCheck.SetValue(bool(options.get("intervalAlertEnabled", False)))
			self.intervalAlertMinutes = helper.addLabeledControl(
				# Translators: interval in minutes between periodic workout alerts.
				_("Alert &interval in minutes:"),
				wx.SpinCtrl,
				min=1,
				max=120,
				initial=max(1, int(options.get("intervalAlertMinutes", 1) or 1)),
			)
			self.intervalAlertCheck.Bind(wx.EVT_CHECKBOX, self._onIntervalOptionChanged)
			self.intervalAlertMinutes.Bind(wx.EVT_SPINCTRL, lambda evt: self._apply())
			self.intervalAlertMinutes.Bind(wx.EVT_TEXT, lambda evt: self._apply())
			self.intervalAlertMinutes.Enable(self.intervalAlertCheck.GetValue())
		if not self._body:
			# addLabeledControl does not support wx.Gauge.
			# Translators: label of the progress bar toward the target value.
			helper.addItem(wx.StaticText(self, label=_("Progress to target:")))
			self.gauge = helper.addItem(wx.Gauge(self, range=100, size=(380, 20)))
			targetLabel = (
				# Translators: label of the target heart rate field.
				_("&Target heart rate in bpm (empty for none):")
				if self._heart
				# Translators: label of the target temperature field.
				else _("&Target temperature in Celsius (empty for none):")
				if self._thermometer
				# Translators: label of the target distance field.
				else _("&Target distance in millimeters (empty for none):")
				if self._distance
				# Translators: label of the target weight field.
				else _("&Target in grams (empty for none):")
				if device.get("spec", {}).get("unit", "g") == "g"
				# Translators: label of the target field of an imported device.
				else _("&Target (empty for none):")
			)
			self.target = helper.addLabeledControl(
				targetLabel,
				wx.TextCtrl,
				value=options.get("target", ""),
				style=wx.TE_PROCESS_ENTER,
			)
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
				if self._heart
				# Translators: label of the choice of how the temperature is spoken.
				else _("&Speak the temperature:")
				if self._thermometer
				# Translators: label of the choice of how the distance is spoken.
				else _("&Speak the distance:")
				if self._distance
				# Translators: label of the choice of how the weight is spoken.
				else _("&Speak the weight:")
			)
			self.speech = helper.addLabeledControl(speechLabel, wx.Choice, choices=choices)
			defaultSpeech = "5" if self._heart else "10" if self._thermometer else "change"
			speech = options.get("speech", defaultSpeech)
			self.speech.SetSelection(_SPEECH.index(speech) if speech in _SPEECH else 1)
			self.target.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.target.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
			if device["profile"] == "mileseey_m130":
				# Its unit changes on the device, so one target number has no meaning.
				for control in (self.target, self.gauge):
					for window in (control.GetPrevSibling(), control):
						window.Hide()
						window.Disable()
		self.note = helper.addLabeledControl(
			# Translators: label of an editable combo box for the note of a record.
			_("&Note (choose or type):"),
			wx.ComboBox,
			choices=store.loadConfig()["notes"],
			size=(340, -1),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that saves the reading with the note.
		buttons.addButton(self, label=_("Sa&ve")).Bind(wx.EVT_BUTTON, self._onSave)
		# Translators: a button that speaks the current reading.
		buttons.addButton(self, label=_("Sa&y now")).Bind(wx.EVT_BUTTON, self._onSay)
		if self._kitchen:
			# Translators: a button that counts the weight from what is on the scale now (tare).
			buttons.addButton(self, label=_("Set &zero (tare)")).Bind(wx.EVT_BUTTON, self._onTare)
		# Translators: a button that stops the active reading session.
		self.stopBtn = buttons.addButton(self, label=_("Sto&p"))
		self.stopBtn.Bind(wx.EVT_BUTTON, lambda evt: self.stopReading())
		# Translators: a button that starts reading again after it stopped.
		self.again = buttons.addButton(self, label=_("&Read again"))
		self.again.Bind(wx.EVT_BUTTON, lambda evt: self.startReading())
		# Translators: a button that closes a dialog.
		close = buttons.addButton(self, id=wx.ID_CLOSE, label=_("C&lose"))
		close.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
		helper.addItem(buttons)
		self.SetEscapeId(wx.ID_CLOSE)
		self.Bind(wx.EVT_CLOSE, self._onClose)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		self.current.SetFocus()

	@property
	def lastStable(self):
		return None if self.session is None else self.session.lastStable

	def startReading(self):
		if self.session is not None and self.session.active:
			return
		session = Session(self.device, self)
		self.session = session
		self._record = None
		self._samples = []
		self._savedSamples = 0
		self._savedWorkout = ""
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._lastAlertMinute = 0
		self._workoutFinished = False
		self._lastAlignedBucket = 0
		if not self._body:
			self._apply()
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		waitText = (
			# Translators: shown before the first heart rate arrives.
			_("Waiting for the heart rate monitor")
			if self._heart
			# Translators: shown before the first temperature arrives.
			else _("Waiting for the thermometer")
			if self._thermometer
			# Translators: shown before the first distance arrives.
			else _("Waiting for the distance meter")
			if self._distance
			# Translators: shown before the first weight arrives.
			else _("Waiting for the scale")
		)
		self.current.SetValue(waitText)
		if self.again.HasFocus():
			self.current.SetFocus()
		self.stopBtn.Enable()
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

	def _onIntervalOptionChanged(self, evt):
		self.intervalAlertMinutes.Enable(self.intervalAlertCheck.GetValue())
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
		if self._heart:
			options["showMetrics"] = self._checkedMetricKeys(self.showMetricsList)
			options["speakMetrics"] = self._checkedMetricKeys(self.speakMetricsList)
			options["workoutMinutes"] = self.workoutMinutes.GetValue().strip()
			options["autoStopOnFinish"] = self.autoStopCheck.GetValue()
			options["intervalAlertEnabled"] = self.intervalAlertCheck.GetValue()
			options["intervalAlertMinutes"] = self.intervalAlertMinutes.GetValue()
		if options != self.device.get("options"):
			self.device["options"] = options
			try:
				store.updateDevice(self.device["address"], "options", options)
			except OSError:
				pass
		self._updateGauge()
		if announce:
			if target:
				unit = (
					"bpm"
					if self._heart
					else "C"
					if self._thermometer
					else self.device.get("spec", {}).get("unit", "g")
				)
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

	def shouldSpeakInterval(self, everySeconds, now, lastSpoke):
		if not self._heart or self._hrStartTime is None:
			return now - lastSpoke >= everySeconds - 0.5
		elapsedSec = int(round(now - self._hrStartTime))
		if elapsedSec <= 0:
			return False
		bucket = elapsedSec // everySeconds
		if bucket > self._lastAlignedBucket and (elapsedSec % everySeconds) == 0:
			self._lastAlignedBucket = bucket
			return True
		return False

	def onTick(self, now):
		if not self._heart or self._hrStartTime is None:
			return
		elapsed = now - self._hrStartTime
		if self._lastReading is not None:
			self._show(self._formatHeartDisplay(self._lastReading))
		workoutMins = _number(self.workoutMinutes.GetValue())
		if workoutMins > 0 and not self._workoutFinished and elapsed >= workoutMins * 60:
			self._workoutFinished = True
			import tones

			tones.beep(1200, 1200)
			if self.autoStopCheck.GetValue():
				# Translators: spoken when workout timer finishes and stops automatically.
				if self.session is not None:
					self.session.stop(_("Workout timer finished."))
			else:
				# Translators: spoken when workout timer finishes without stopping.
				ui.message(_("Workout timer finished."))
			return
		if self.intervalAlertCheck.GetValue():
			stepMins = max(1, self.intervalAlertMinutes.GetValue())
			currentMin = int(elapsed // 60)
			if currentMin > 0 and (currentMin % stepMins) == 0 and currentMin > self._lastAlertMinute:
				self._lastAlertMinute = currentMin
				import tones

				tones.beep(1100, 320)

	def _heartStats(self, reading=None):
		bpms = [bpm for _t, bpm in self._samples]
		curVal = int(round(reading.value)) if reading is not None else (bpms[-1] if bpms else 0)
		if bpms:
			avgVal = int(round(sum(bpms) / len(bpms)))
			minVal = min(bpms)
			maxVal = max(bpms)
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
		if self._thermometer:
			return describe(reading)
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
				now = time.monotonic()
				if self._hrStartTime is None:
					self._hrStartTime = now
				self._samples.append((now - self._hrStartTime, val))
			self._updateGauge()
			self._show(self._formatHeartDisplay(reading))
			return
		if self._thermometer:
			self._updateGauge()
			self._show(describe(reading))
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
		self._record = store.loadHistory()[index]
		self._show("\n".join(dialogs.detailLines(self._record)))
		if store.loadConfig()["askNote"]:
			# Let the weight be spoken before the focus moves.
			wx.CallLater(1500, self._focusNote)

	def _focusNote(self):
		if self:
			self.note.SetFocus()

	def onEnded(self, message):
		if self._heart and self._hrStartTime is not None and self._hrEndTime is None:
			self._hrEndTime = time.monotonic()
		self.stopBtn.Disable()
		self.again.Enable()
		if message:
			self._show(message)
		if self._hasUnsaved() and not self._closing and not self.IsBeingDeleted():
			wx.CallAfter(self._promptSaveHeartSession)

	def _hasUnsaved(self):
		return self._heart and len(self._samples) > self._savedSamples

	def _promptSaveHeartSession(self):
		if not self or self.IsBeingDeleted() or self._prompting or not self._hasUnsaved():
			return
		self._prompting = True
		try:
			self._askSaveHeartSession()
		finally:
			self._prompting = False

	def _askSaveHeartSession(self):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		summary = _(
			"Heart rate session ended.\n"
			"Duration: {duration}, Average: {avg} bpm, Min: {min} bpm, Max: {max} bpm ({samples} readings).\n"
			"Do you want to save this session?",
		).format(
			duration=_formatDuration(elapsed),
			avg=avgVal,
			min=minVal,
			max=maxVal,
			samples=len(self._samples),
		)
		# Translators: confirmation dialog after stopping a heart rate session.
		if (
			gui.messageBox(
				summary,
				_("Save heart rate session"),
				wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION,
				self,
			)
			!= wx.YES
		):
			self._samples = []
			return
		defaultTitle = self.note.GetValue().strip() or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
		with dialogs.NoteDialog(
			self,
			f"Avg {avgVal} bpm, Min {minVal}, Max {maxVal}, Time {_formatDuration(elapsed)}",
			defaultTitle,
		) as dlg:
			if dlg.ShowModal() != wx.ID_OK:
				self._samples = []
				return
			titleNote = dlg.note or defaultTitle
		self._saveHeartSession(titleNote)

	def _saveHeartSession(self, note):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		reading = (self._lastReading or self.lastStable)._replace(value=float(avgVal))
		try:
			workoutFile = store.saveWorkoutLog(self._samples)
			extra = {
				"duration": _formatDuration(elapsed),
				"avg": str(avgVal),
				"min": str(minVal),
				"max": str(maxVal),
				"samples": str(len(self._samples)),
				"workoutFile": workoutFile,
			}
			if self._savedWorkout:
				store.removeWorkout(self._savedWorkout)
			store.addRecord(self.device, reading, note, extra=extra)
			self._savedWorkout = workoutFile
			self._savedSamples = len(self._samples)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return False
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving a heart rate session.
		ui.message(
			_("Saved session: average {avg} bpm, duration {duration}.").format(
				avg=avgVal,
				duration=_formatDurationSpoken(elapsed),
			),
		)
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
		if self._thermometer:
			self._saveTemperatures(reading, note)
			return
		if reading is None or (self._body and self._record is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable value to save."))
			return
		try:
			if self._body:
				if not store.setNoteOf(self._record, note):
					# Translators: spoken when the record of this weighing no longer exists.
					ui.message(_("This record was deleted from the history."))
					return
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
		if self._prompting:
			if evt.CanVeto():
				evt.Veto()
			# Translators: spoken when the window cannot close because a question is open.
			ui.message(_("Answer the question about saving first."))
			return
		self._closing = True
		self.stopReading()
		self._promptSaveHeartSession()
		self._onClosed(self)
		self.Destroy()

	def shutdown(self):
		"""Close without questions while the add-on unloads; an unsaved session is kept."""
		self._closing = True
		self.stopReading()
		if self._hasUnsaved():
			self._saveHeartSession(time.strftime("%Y-%m-%d %H:%M:%S"))
		self._onClosed(self)
		self.Destroy()
