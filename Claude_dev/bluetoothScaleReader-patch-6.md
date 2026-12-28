# Bluetooth Scale Reader patch 6: adapt ReadWindow and HistoryDialog UI for heart rate monitors

Files to open before applying: window.py, dialogs.py

@@@ PATCH 1/5 | globalPlugins/bluetoothScaleReader/window.py | Import KIND_HEART and format target label by device kind without tolerance field
@@@ OLD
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
		if not self._body:
			# Translators: a button that counts the weight from what is on the scale now (tare).
			buttons.addButton(self, label=_("Set &zero (tare)")).Bind(wx.EVT_BUTTON, self._onTare)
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
@@@ NEW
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
		self.note = helper.addLabeledControl(
			# Translators: label of an editable combo box for the note of a record.
			_("&Note (choose or type):"), wx.ComboBox, choices=store.loadConfig()["notes"], size=(340, -1))
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that saves the reading with the note.
		buttons.addButton(self, label=_("Sa&ve")).Bind(wx.EVT_BUTTON, self._onSave)
		# Translators: a button that speaks the current reading.
		buttons.addButton(self, label=_("Sa&y now")).Bind(wx.EVT_BUTTON, self._onSay)
		if self._kitchen:
			# Translators: a button that counts the weight from what is on the scale now (tare).
			buttons.addButton(self, label=_("Set &zero (tare)")).Bind(wx.EVT_BUTTON, self._onTare)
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
@@@ END

@@@ PATCH 2/5 | globalPlugins/bluetoothScaleReader/window.py | Reset heart rate samples on startReading
@@@ OLD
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
@@@ NEW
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
@@@ END

@@@ PATCH 3/5 | globalPlugins/bluetoothScaleReader/window.py | Remove tolerance handling in _apply and use appropriate unit when announcing target
@@@ OLD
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
@@@ NEW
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
@@@ END

@@@ PATCH 4/5 | globalPlugins/bluetoothScaleReader/window.py | Format heart rate status with Avg/Min/Max summary without stable label
@@@ OLD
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
@@@ NEW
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
@@@ END

@@@ PATCH 5/5 | globalPlugins/bluetoothScaleReader/dialogs.py | Update HistoryDialog column header to Value and add device type filter
@@@ OLD
class HistoryDialog(_Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Weight history"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = makeList(
			self, helper,
			# Translators: label of the history list.
			_("&Records, newest first:"),
			(
				# Translators: a column of the history list.
				(_("Date"), 140),
				# Translators: a column of the history list.
				(_("Weight"), 140),
				# Translators: a column of the history list.
				(_("Note"), 220),
				# Translators: a column of the history list.
				(_("Scale"), 160),
			),
			(680, 300),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that changes the note of a record.
		self.edit = buttons.addButton(self, label=_("&Edit note..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that deletes a history record.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		# Translators: a button that opens the folder of the history file.
		self.folder = buttons.addButton(self, label=_("&Open folder"))
		self.folder.Bind(wx.EVT_BUTTON, self._onFolder)
		helper.addItem(buttons)
		self._finish(helper)
		self._fill(0)
		self.list.SetFocus()

	def _fill(self, select):
		self._rows = store.loadHistory()
		if not self._rows and self.list.HasFocus():
			self.folder.SetFocus()
		fillList(self.list, [
			(
				f"{record['date']} {record['time']}",
				formatReading(record["value"], record["unit"]),
				record["note"],
				record["device"],
			)
			for record in reversed(self._rows)
		], select)
		self.edit.Enable(bool(self._rows))
		self.delete.Enable(bool(self._rows))

	def _selected(self):
		"""Return (row in the list, index in the file) or None."""
		row = self.list.GetFirstSelected()
		return None if row < 0 else (row, len(self._rows) - 1 - row)
@@@ NEW
class HistoryDialog(_Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("History"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self._filterChoices = ("all", "scale", KIND_HEART)
		self.filterChoice = helper.addLabeledControl(
			# Translators: filter choice in the history dialog.
			_("&Show:"),
			wx.Choice,
			choices=[
				# Translators: filter option showing all history records.
				_("All records"),
				# Translators: filter option showing only scale records.
				_("Scales only"),
				# Translators: filter option showing only heart rate records.
				_("Heart rate only"),
			],
		)
		self.filterChoice.SetSelection(0)
		self.filterChoice.Bind(wx.EVT_CHOICE, lambda evt: self._fill(0))
		self.list = makeList(
			self, helper,
			# Translators: label of the history list.
			_("&Records, newest first:"),
			(
				# Translators: a column of the history list.
				(_("Date"), 140),
				# Translators: a column of the history list.
				(_("Value"), 140),
				# Translators: a column of the history list.
				(_("Note"), 220),
				# Translators: a column of the history list.
				(_("Device"), 160),
			),
			(680, 300),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that changes the note of a record.
		self.edit = buttons.addButton(self, label=_("&Edit note..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that deletes a history record.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		# Translators: a button that opens the folder of the history file.
		self.folder = buttons.addButton(self, label=_("&Open folder"))
		self.folder.Bind(wx.EVT_BUTTON, self._onFolder)
		helper.addItem(buttons)
		self._finish(helper)
		self._fill(0)
		self.list.SetFocus()

	def _fill(self, select):
		allRows = store.loadHistory()
		mode = self._filterChoices[max(0, self.filterChoice.GetSelection())]
		self._filteredIndices = [
			i for i, r in enumerate(allRows)
			if mode == "all"
			or (mode == KIND_HEART and r.get("kind") == KIND_HEART)
			or (mode == "scale" and r.get("kind") != KIND_HEART)
		]
		self._rows = allRows
		if not self._filteredIndices and self.list.HasFocus():
			self.folder.SetFocus()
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
@@@ END
