# -*- coding: utf-8 -*-
import os
from collections import Counter

import addonHandler
import gui
import ui
import wx
from gui import guiHelper

from . import store
from .profiles import KIND_BODY, identify
from .scanner import Listener
from .session import formatReading

addonHandler.initTranslation()

_SEARCH_SECONDS = 60


def kindLabel(kind):
	if kind == KIND_BODY:
		# Translators: a type of scale.
		return _("body scale")
	# Translators: a type of scale.
	return _("kitchen scale")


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
		super().__init__(parent, title=_("Add scale"))
		self._known = set(knownAddresses)
		self._found = []
		self.device = None
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = makeList(
			self, helper,
			# Translators: label of the list of scales found while searching.
			_("&Scales found (step on the scale or put something on it):"),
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
		# Translators: label of the field for the name the user gives to a scale.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl)
		self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, self._onSelect)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self._listener = Listener(self._onData)
		self._timer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._onSecond, self._timer)
		self._startSearch()
		self.Bind(wx.EVT_WINDOW_DESTROY, self._onDestroy)
		self.list.SetFocus()

	def _onDestroy(self, evt):
		if evt.GetEventObject() is self:
			self._timer.Stop()
			self._listener.stop()
		evt.Skip()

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
		self._timer.Stop()
		self._listener.stop()
		self.again.Enable()
		# Translators: spoken when the search for scales ends. {count} is the number of scales found.
		ui.message(_("Search finished. Scales found: {count}").format(count=len(self._found)))

	def _onData(self, address, name, manufacturerData, serviceData, rssi):
		if not self.IsModal() or address in self._known:
			return
		profile, reading = identify(manufacturerData, serviceData)
		if profile is None:
			return
		self._known.add(address)
		self._found.append((address, profile))
		self.list.Append((kindLabel(profile.kind), address, str(rssi)))
		# Translators: spoken when a scale is found while searching.
		ui.message(_("Found: {kind}").format(kind=kindLabel(profile.kind)))
		if len(self._found) == 1:
			self.list.Select(0)
			self.list.Focus(0)

	def _onSelect(self, evt):
		index = self.list.GetFirstSelected()
		if 0 <= index < len(self._found):
			self.name.SetValue(kindLabel(self._found[index][1].kind))

	def _onOk(self, evt):
		index = self.list.GetFirstSelected()
		name = self.name.GetValue().strip()
		if not 0 <= index < len(self._found) or not name:
			# Translators: an error in the Add scale dialog.
			gui.messageBox(_("Choose a scale and enter a name."), _("Add scale"), wx.OK | wx.ICON_ERROR, self)
			return
		address, profile = self._found[index]
		self.device = {"address": address, "name": name, "profile": profile.profileId, "kind": profile.kind}
		self.EndModal(wx.ID_OK)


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
			self, helper,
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
		try:
			store.setNote(index, note)
			store.addNote(note)
		except OSError:
			self._saveError()
		self._fill(row)
		(self.list if self._rows else self.folder).SetFocus()

	def _onDelete(self, evt):
		selected = self._selected()
		if selected is None:
			return
		row, index = selected
		# Translators: asked before deleting a history record.
		if gui.messageBox(_("Delete this record?"), _("Weight history"), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		rows = store.loadHistory()
		if index < len(rows):
			del rows[index]
			try:
				store.saveHistory(rows)
			except OSError:
				self._saveError()
		self._fill(row)
		(self.list if self._rows else self.folder).SetFocus()

	def _saveError(self):
		# Translators: an error when the history file cannot be written.
		gui.messageBox(_("Could not save. Close the history file if it is open in another program."),
			_("Weight history"), wx.OK | wx.ICON_ERROR, self)

	def _onFolder(self, evt):
		os.makedirs(store.DATA_DIR, exist_ok=True)
		os.startfile(store.DATA_DIR)
