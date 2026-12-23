# -*- coding: utf-8 -*-
"""The reading window: current weight, target, speech options and the note."""

import addonHandler
import ui
import wx
from gui import guiHelper

from . import store
from .profiles import KIND_BODY
from .session import Session, formatReading

addonHandler.initTranslation()

_SPEECH = ("off", "change", "3", "5", "10")


def _number(text):
	try:
		value = float(text.strip().replace(",", "."))
	except ValueError:
		return 0.0
	return value if 0 < value < 100000 else 0.0


def _tolerance(stored):
	"""The stored tolerance as a whole number for the spin box; 2 when unreadable."""
	try:
		return max(0, min(100, int(round(float(stored)))))
	except (TypeError, ValueError, OverflowError):
		return 2


class ReadWindow(wx.Dialog):
	def __init__(self, parent, device, onClosed):
		# Translators: title of the reading window. {name} is the name of the scale.
		super().__init__(parent, title=_("Read {name}").format(name=device["name"]))
		self.device = device
		self._onClosed = onClosed
		self._body = device["kind"] == KIND_BODY
		self._recordIndex = None
		self.session = None
		options = device.get("options", {})
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.current = helper.addLabeledControl(
			# Translators: label of the read-only field with the reading status and the weight.
			_("Stat&us:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(320, 50))
		if not self._body:
			# addLabeledControl does not support wx.Gauge.
			# Translators: label of the progress bar toward the target weight.
			helper.addItem(wx.StaticText(self, label=_("Progress to target:")))
			self.gauge = helper.addItem(wx.Gauge(self, range=100, size=(320, 20)))
			self.target = helper.addLabeledControl(
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):"), wx.TextCtrl,
				value=options.get("target", ""), style=wx.TE_PROCESS_ENTER)
			self.tolerance = helper.addLabeledControl(
				# Translators: label of the field: how far from the target still counts as reached.
				_("Toleran&ce in grams:"), wx.SpinCtrl,
				min=0, max=100, initial=_tolerance(options.get("tolerance", 2)))
			choices = [
				# Translators: a choice of how the weight is spoken.
				_("Off"),
				# Translators: a choice of how the weight is spoken.
				_("When it changes"),
			]
			# Translators: a choice of how the weight is spoken.
			choices += [_("Every {seconds} seconds").format(seconds=s) for s in _SPEECH[2:]]
			# Translators: label of the choice of how the weight is spoken.
			self.speech = helper.addLabeledControl(_("&Speak the weight:"), wx.Choice, choices=choices)
			speech = options.get("speech", "change")
			self.speech.SetSelection(_SPEECH.index(speech) if speech in _SPEECH else 1)
			self.target.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.target.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)
			# Arrow keys send EVT_SPINCTRL, typed digits send EVT_TEXT.
			for event in (wx.EVT_SPINCTRL, wx.EVT_TEXT):
				self.tolerance.Bind(event, lambda evt: self._apply())
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
		self.note = helper.addLabeledControl(
			# Translators: label of an editable combo box for the note of a record.
			_("&Note (choose or type):"), wx.ComboBox, choices=store.loadConfig()["notes"], size=(300, -1))
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that saves the weight with the note.
		buttons.addButton(self, label=_("Sa&ve")).Bind(wx.EVT_BUTTON, self._onSave)
		# Translators: a button that speaks the current weight.
		buttons.addButton(self, label=_("Sa&y now")).Bind(wx.EVT_BUTTON, self._onSay)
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
		self._recordIndex = None
		if not self._body:
			self._apply()
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		# Translators: shown before the first weight arrives.
		self.current.SetValue(_("Waiting for the scale"))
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
		tolerance = self.tolerance.GetValue()
		if (target, tolerance) != (tracker.target, tracker.tolerance):
			weight = tracker.weight
			tracker.reset()
			tracker.weight = weight
			tracker.target, tracker.tolerance = target, tolerance
		session.speech = _SPEECH[max(0, self.speech.GetSelection())]
		options = {
			"target": self.target.GetValue().strip(),
			"tolerance": tolerance,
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
				# Translators: spoken after setting the target.
				ui.message(_("Target {weight}.").format(weight=formatReading(target, "g")))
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
			# Translators: {weight} is a weight, {percent} how much of the target it is.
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
