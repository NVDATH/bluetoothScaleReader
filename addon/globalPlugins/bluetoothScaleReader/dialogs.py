# -*- coding: utf-8 -*-
import datetime
from collections import Counter

import addonHandler
import gui
import ui
import wx
from gui import guiHelper

from . import body, store
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, identify
from .scanner import Listener
from .session import formatReading

addonHandler.initTranslation()

_SEARCH_SECONDS = 60


def kindLabel(kind):
	if kind == KIND_BODY:
		# Translators: a type of scale.
		return _("body scale")
	if kind == KIND_HEART:
		# Translators: a type of sensor.
		return _("heart rate monitor")
	if kind == "thermometer":
		# Translators: a type of sensor.
		return _("thermometer")
	if kind == KIND_DISTANCE:
		# Translators: a type of sensor.
		return _("distance meter")
	# Translators: a type of scale.
	return _("kitchen scale")


def _detailFields():
	"""(history field, text with {value})."""
	return (
		# Translators: a value of a weighing.
		("userName", _("User: {value}")),
		# Translators: a value of a weighing.
		("user", _("User number on the scale: {value}")),
		# Translators: a value of a weighing.
		("heartRate", _("Heart rate: {value} bpm")),
		# Translators: a value of a weighing.
		("bmi", _("BMI: {value}")),
		# Translators: a value of a weighing.
		("bodyFat", _("Body fat: {value} %")),
		# Translators: a value of a weighing.
		("fatMass", _("Fat mass: {value} kg")),
		# Translators: a value of a weighing.
		("leanMass", _("Fat-free weight: {value} kg")),
		# Translators: a value of a weighing.
		("muscleMass", _("Muscle mass: {value} kg")),
		# Translators: a value of a weighing.
		("muscle", _("Muscle percentage: {value} %")),
		# Translators: a value of a weighing.
		("skeletalMuscle", _("Skeletal muscle mass: {value} kg")),
		# Translators: a value of a weighing.
		("waterMass", _("Body water mass: {value} kg")),
		# Translators: a value of a weighing.
		("water", _("Body water: {value} %")),
		# Translators: a value of a weighing.
		("proteinMass", _("Protein mass: {value} kg")),
		# Translators: a value of a weighing.
		("protein", _("Protein: {value} %")),
		# Translators: a value of a weighing.
		("bone", _("Bone mineral content: {value} kg")),
		# Translators: a value of a weighing.
		("bonePercent", _("Bone mineral percentage: {value} %")),
		# Translators: a value of a weighing.
		("visceralFat", _("Visceral fat rating: {value}")),
		# Translators: a value of a weighing.
		("bmr", _("Basal metabolic rate: {value} kcal")),
		# Translators: a value of a weighing.
		("bodyAge", _("Body age: {value}")),
		# Translators: a value of a weighing.
		("bodyScore", _("Body score: {value}")),
		# Translators: a value of a weighing.
		("waistHip", _("Estimated waist-to-hip ratio: {value}")),
		# Translators: a value of a weighing.
		("standardWeight", _("Standard weight: {value} kg")),
		# Translators: a value of a weighing: kilograms to lose or gain.
		("weightControl", _("Weight control: {value} kg")),
		# Translators: a value of a weighing: kilograms of fat to lose or gain.
		("fatControl", _("Fat control: {value} kg")),
		# Translators: a value of a weighing.
		("impedance50", _("Impedance at 50 kHz: {value} ohms")),
		# Translators: a value of a weighing.
		("impedance250", _("Impedance at 250 kHz: {value} ohms")),
	)


def detailLines(record):
	"""Every value of a history record as text, the weight first."""
	lines = [formatReading(record["value"], record["unit"])]
	lines += [text.format(value=record[key]) for key, text in _detailFields() if record.get(key)]
	if record.get("cloudId"):
		# Translators: where the values of a weighing come from.
		lines.append(_("Values from Xiaomi."))
	elif record.get("bodyFat"):
		# Translators: where the values of a weighing come from.
		lines.append(_("Body values estimated by the add-on."))
	return lines


class DetailsDialog(wx.Dialog):
	def __init__(self, parent, record):
		# Translators: title of the dialog with all values of one record.
		super().__init__(parent, title=_("Details"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		text = helper.addLabeledControl(
			# Translators: label of the read-only field with all values of one record.
			_("&Values:"),
			wx.TextCtrl,
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=(380, 260),
			value="\n".join([f"{record['date']} {record['time']}"] + detailLines(record)),
		)
		close = helper.addItem(wx.Button(self, wx.ID_CLOSE, label=_close()))
		close.Bind(wx.EVT_BUTTON, lambda evt: self.EndModal(wx.ID_CLOSE))
		self.SetEscapeId(wx.ID_CLOSE)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		text.SetFocus()


def showModal(dialog):
	"""Show a dialog opened from a menu or an event, then destroy it."""
	gui.mainFrame.prePopup()
	try:
		return dialog.ShowModal()
	finally:
		dialog.Destroy()
		gui.mainFrame.postPopup()


def makeList(parent, helper, label, columns, size):
	"""A labeled report list. columns is a sequence of (title, width).

	A list with columns is spoken correctly when empty, unlike a list box.
	"""
	control = helper.addLabeledControl(label, wx.ListCtrl, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=size)
	for index, (title, width) in enumerate(columns):
		control.InsertColumn(index, title, width=parent.FromDIP(width))
	return control


def fillList(control, rows, select=0):
	control.DeleteAllItems()
	for row in rows:
		control.Append(row)
	if rows:
		select = max(0, min(select, len(rows) - 1))
		control.Select(select)
		control.Focus(select)


class _Dialog(wx.Dialog):
	def _finish(self, helper, buttons=None):
		if buttons is None:
			close = wx.Button(self, wx.ID_CLOSE, label=_close())
			close.Bind(wx.EVT_BUTTON, lambda evt: self.EndModal(wx.ID_CLOSE))
			helper.addItem(close)
			self.SetEscapeId(wx.ID_CLOSE)
		else:
			helper.addDialogDismissButtons(self.CreateButtonSizer(buttons))
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()


def _close():
	# Translators: a button that closes a dialog.
	return _("C&lose")


class AddDeviceDialog(_Dialog):
	def __init__(self, parent, knownAddresses):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Add device"))
		self._known = set(knownAddresses)
		self._found = []
		self.device = None
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = makeList(
			self,
			helper,
			# Translators: label of the list of scales found while searching.
			_("&Devices found (turn the device on and use it):"),
			(
				# Translators: a column of the list of found scales.
				(_("Type"), 150),
				# Translators: a column of the list of found scales.
				(_("Address"), 180),
				# Translators: a column of the list of found scales.
				(_("Signal"), 80),
			),
			(450, 150),
		)
		# Translators: label of the progress bar of the search.
		helper.addItem(wx.StaticText(self, label=_("Search progress:")))
		self.progress = helper.addItem(wx.Gauge(self, range=_SEARCH_SECONDS))
		# Translators: a button that searches for scales again.
		self.again = helper.addItem(wx.Button(self, label=_("Search a&gain")))
		self.again.Bind(wx.EVT_BUTTON, lambda evt: self._startSearch())
		# Translators: a button that sets up a device from the answer of an AI about a report.
		helper.addItem(wx.Button(self, label=_("&Import device settings..."))).Bind(
			wx.EVT_BUTTON,
			self._onImport,
		)
		# Translators: label of the field for the name the user gives to a scale.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl)
		self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, self._onSelect)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.Bind(wx.EVT_BUTTON, self._onCancel, id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._onCancel)
		self._listener = Listener(self._onData)
		self._timer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._onSecond, self._timer)
		self._startSearch()
		self.list.SetFocus()

	def _stopScan(self):
		if self._timer.IsRunning():
			self._timer.Stop()
		self._listener.stop()

	def _onImport(self, evt):
		from .importDialog import ImportDialog

		with ImportDialog(self) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			self.device = dialog.device
		self._stopScan()
		self.EndModal(wx.ID_OK)

	def _onCancel(self, evt):
		self._stopScan()
		if self.IsModal():
			self.EndModal(wx.ID_CANCEL)

	def _startSearch(self):
		if not self._listener.start():
			# Translators: spoken when Bluetooth cannot be used.
			wx.CallAfter(ui.message, _("Bluetooth is not available."))
			return
		self.progress.SetValue(0)
		if self.again.HasFocus():
			self.list.SetFocus()
		self.again.Disable()
		self._timer.Start(1000)

	def _onSecond(self, evt):
		# NVDA beeps for a progress bar whose value changes.
		value = self.progress.GetValue() + 1
		self.progress.SetValue(min(value, _SEARCH_SECONDS))
		if value < _SEARCH_SECONDS:
			self._listener.ensureScanning()
			return
		self._stopScan()
		self.again.Enable()
		# Translators: spoken when the search for scales ends. {count} is the number of scales found.
		ui.message(_("Search finished. Devices found: {count}").format(count=len(self._found)))

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if not self.IsModal() or address in self._known:
			return
		profile, reading = identify(manufacturerData, serviceData, serviceUuids)
		if profile is None:
			return
		if hasattr(profile, "matches") and not profile.matches(address, manufacturerData):
			return
		self._known.add(address)
		label = name or kindLabel(profile.kind)
		self._found.append((address, profile, label))
		self.list.Append((kindLabel(profile.kind), address, str(rssi)))
		# Translators: spoken when a scale is found while searching.
		ui.message(_("Found: {kind}").format(kind=kindLabel(profile.kind)))
		if len(self._found) == 1:
			self.list.Select(0)
			self.list.Focus(0)

	def _onSelect(self, evt):
		index = self.list.GetFirstSelected()
		if 0 <= index < len(self._found):
			self.name.SetValue(self._found[index][2])

	def _onOk(self, evt):
		index = self.list.GetFirstSelected()
		name = self.name.GetValue().strip()
		if not 0 <= index < len(self._found) or not name:
			# Translators: an error in the Add scale dialog.
			gui.messageBox(
				_("Choose a device and enter a name."),
				_("Add device"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		self._stopScan()
		address, profile, _label = self._found[index]
		self.device = {"address": address, "name": name, "profile": profile.profileId, "kind": profile.kind}
		self.EndModal(wx.ID_OK)


class UserDialog(_Dialog):
	"""One person who uses the scale."""

	def __init__(self, parent, user, numbers):
		"""numbers are the free user numbers, the one of this user included."""
		# Translators: title of a dialog.
		super().__init__(parent, title=_("User"))
		self.result = None
		self._numbers = numbers
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: label of a field.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl, value=user.get("name", ""))
		self.number = helper.addLabeledControl(
			# Translators: label of the choice of the number the scale gives to this person.
			_("Scale &user number (as in Xiaomi Home):"),
			wx.Choice,
			choices=list(numbers),
		)
		number = user.get("number")
		self.number.SetSelection(numbers.index(number) if number in numbers else 0)
		self.height = helper.addLabeledControl(
			# Translators: label of a field.
			_("&Height in centimeters:"),
			wx.TextCtrl,
			value=str(user.get("height", "")),
		)
		self.birth = helper.addLabeledControl(
			# Translators: label of a field. The year is in the Christian era, for example 1990-12-31.
			_("&Birth date (year-month-day):"),
			wx.TextCtrl,
			value=user.get("birth", ""),
		)
		# Translators: a choice of sex, used by the body composition formulas.
		self.sex = helper.addLabeledControl(
			_("&Sex:"),
			wx.Choice,
			choices=[
				# Translators: a sex.
				_("Male"),
				# Translators: a sex.
				_("Female"),
			],
		)
		self.sex.SetSelection(1 if user.get("sex") == body.Gender.FEMALE else 0)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.name.SetFocus()

	def _onOk(self, evt):
		name = self.name.GetValue().strip()
		birth = self.birth.GetValue().strip()
		try:
			centimeters = float(self.height.GetValue().strip().replace(",", "."))
			years = body.age(birth, datetime.date.today())
		except ValueError:
			centimeters = years = 0
		if not name or not 90 <= centimeters <= 250 or not 6 <= years <= 100:
			# Translators: an error in the User dialog.
			gui.messageBox(
				_("Enter a name, a height from 90 to 250 and a birth date such as 1990-12-31."),
				self.GetTitle(),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		self.result = (
			self._numbers[self.number.GetSelection()],
			{
				"name": name,
				"height": centimeters,
				"birth": birth,
				"sex": body.Gender.FEMALE if self.sex.GetSelection() == 1 else body.Gender.MALE,
			},
		)
		self.EndModal(wx.ID_OK)


class UsersDialog(_Dialog):
	_NUMBERS = ("1", "2", "3", "4", "5")

	def __init__(self, parent, users):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Users of the scale"))
		self.users = dict(users)
		self._shown = []
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = makeList(
			self,
			helper,
			# Translators: label of the list of users of a scale.
			_("&Users:"),
			(
				# Translators: a column of the list of users.
				(_("Name"), 180),
				# Translators: a column: the number the scale gives to this person.
				(_("Number"), 70),
			),
			(300, 140),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that adds a user.
		self.add = buttons.addButton(self, label=_("&Add..."))
		self.add.Bind(wx.EVT_BUTTON, lambda evt: self._edit(None))
		# Translators: a button that changes a user.
		self.edit = buttons.addButton(self, label=_("&Edit..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that removes a user.
		self.remove = buttons.addButton(self, label=_("&Remove"))
		self.remove.Bind(wx.EVT_BUTTON, self._onRemove)
		helper.addItem(buttons)
		for event in (wx.EVT_LIST_ITEM_SELECTED, wx.EVT_LIST_ITEM_DESELECTED):
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self._finish(helper, wx.OK | wx.CANCEL)
		self._fill(None)
		(self.list if self._shown else self.add).SetFocus()

	def _fill(self, number):
		self._shown = sorted(self.users)
		if not self._shown and self.list.HasFocus():
			self.add.SetFocus()
		fillList(
			self.list,
			[(self.users[n].get("name", ""), n) for n in self._shown],
			self._shown.index(number) if number in self._shown else 0,
		)
		self._update()

	def _number(self):
		index = self.list.GetFirstSelected()
		return self._shown[index] if 0 <= index < len(self._shown) else None

	def _update(self):
		selected = self._number() is not None
		self.edit.Enable(selected)
		self.remove.Enable(selected)
		self.add.Enable(len(self.users) < len(self._NUMBERS))

	def _onEdit(self, evt):
		number = self._number()
		if number is not None:
			self._edit(number)

	def _edit(self, number):
		free = [n for n in self._NUMBERS if n == number or n not in self.users]
		if not free:
			return
		user = dict(self.users[number], number=number) if number else {}
		with UserDialog(self, user, free) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			newNumber, profile = dialog.result
		self.users.pop(number, None)
		self.users[newNumber] = profile
		self._fill(newNumber)
		self.list.SetFocus()

	def _onRemove(self, evt):
		number = self._number()
		if number is None:
			return
		# Translators: asked before removing a user.
		question = _("Remove {name}?").format(name=self.users[number].get("name", ""))
		if gui.messageBox(question, self.GetTitle(), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		del self.users[number]
		self._fill(None)
		(self.list if self._shown else self.add).SetFocus()


class NoteDialog(_Dialog):
	"""Choose a saved note or type a new one."""

	def __init__(self, parent, summary, current=""):
		# Translators: title of the dialog for the note of one history record.
		super().__init__(parent, title=_("Note"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		helper.addItem(wx.StaticText(self, label=summary))
		self.combo = helper.addLabeledControl(
			# Translators: label of an editable combo box for the note of a record.
			_("&Note (choose or type):"),
			wx.ComboBox,
			value=current,
			choices=store.loadConfig()["notes"],
			size=(300, -1),
		)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.combo.SetFocus()

	@property
	def note(self):
		return self.combo.GetValue().strip()


class NoteManagerDialog(_Dialog):
	def __init__(self, parent):
		# Translators: title of the dialog that manages the list of saved notes.
		super().__init__(parent, title=_("Note manager"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = makeList(
			self,
			helper,
			# Translators: label of the list of saved notes.
			_("&Saved notes:"),
			(
				# Translators: a column of the list of saved notes.
				(_("Note"), 220),
				# Translators: a column: how many history records use this note.
				(_("Records"), 80),
			),
			(320, 180),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that adds a saved note.
		self.add = buttons.addButton(self, label=_("&Add..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that renames a saved note.
		self.rename = buttons.addButton(self, label=_("&Rename..."))
		self.rename.Bind(wx.EVT_BUTTON, self._onRename)
		# Translators: a button that deletes a saved note.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		helper.addItem(buttons)
		for event in (wx.EVT_LIST_ITEM_SELECTED, wx.EVT_LIST_ITEM_DESELECTED):
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self._finish(helper)
		self._fill(store.loadConfig()["notes"], 0)
		(self.list if self._notes else self.add).SetFocus()

	def _fill(self, notes, select):
		self._notes = list(notes)
		# An emptied list that keeps the focus is spoken as "unknown", so leave it first.
		if not self._notes and self.list.HasFocus():
			self.add.SetFocus()
		used = Counter(row["note"] for row in store.loadHistory())
		fillList(self.list, [(note, str(used[note])) for note in self._notes], select)
		self._update()

	def _index(self):
		index = self.list.GetFirstSelected()
		return index if 0 <= index < len(self._notes) else None

	def _update(self):
		selected = self._index() is not None
		self.rename.Enable(selected)
		self.delete.Enable(selected)

	def _ask(self, value=""):
		# Translators: prompt and title when typing a note.
		with wx.TextEntryDialog(self, _("Note:"), _("Note"), value) as dialog:
			return dialog.GetValue().strip() if dialog.ShowModal() == wx.ID_OK else ""

	def _save(self, notes, select):
		config = store.loadConfig()
		config["notes"] = list(dict.fromkeys(notes))
		store.saveConfig(config)
		self._fill(config["notes"], select)
		(self.list if self._notes else self.add).SetFocus()

	def _onAdd(self, evt):
		note = self._ask()
		if note:
			notes = self._notes + [note]
			self._save(notes, len(notes) - 1)

	def _onRename(self, evt):
		index = self._index()
		if index is None:
			return
		notes = list(self._notes)
		note = self._ask(notes[index])
		if note:
			notes[index] = note
			self._save(notes, index)

	def _onDelete(self, evt):
		index = self._index()
		if index is None:
			return
		notes = list(self._notes)
		del notes[index]
		self._save(notes, index)
