# -*- coding: utf-8 -*-
import os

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
		self.list = helper.addLabeledControl(
			# Translators: label of the list of scales found while searching.
			_("&Scales found (step on the scale or put something on it):"),
			wx.ListBox,
			choices=[],
			size=(450, 150),
		)
		# Translators: label of the field for the name the user gives to a scale.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl)
		self.list.Bind(wx.EVT_LISTBOX, self._onSelect)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self._listener = Listener(self._onData)
		if not self._listener.start():
			# Translators: spoken when Bluetooth cannot be used.
			wx.CallAfter(ui.message, _("Bluetooth is not available."))
		self.Bind(wx.EVT_WINDOW_DESTROY, self._onDestroy)
		self.list.SetFocus()

	def _onDestroy(self, evt):
		if evt.GetEventObject() is self:
			self._listener.stop()
		evt.Skip()

	def _onData(self, address, name, manufacturerData, serviceData, rssi):
		if not self.IsModal() or address in self._known:
			return
		profile, reading = identify(manufacturerData, serviceData)
		if profile is None:
			return
		self._known.add(address)
		self._found.append((address, profile))
		# Translators: an entry in the list of found scales. {kind} is the type of scale,
		# {address} its Bluetooth address and {rssi} the signal strength.
		label = _("{kind}, {address}, signal {rssi}").format(
			kind=kindLabel(profile.kind), address=address, rssi=rssi)
		self.list.Append(label)
		# Translators: spoken when a scale is found while searching.
		ui.message(_("Found: {kind}").format(kind=kindLabel(profile.kind)))
		if self.list.GetSelection() == wx.NOT_FOUND:
			self.list.SetSelection(0)
			self._onSelect(None)

	def _onSelect(self, evt):
		index = self.list.GetSelection()
		if index != wx.NOT_FOUND:
			self.name.SetValue(kindLabel(self._found[index][1].kind))

	def _onOk(self, evt):
		index = self.list.GetSelection()
		name = self.name.GetValue().strip()
		if index == wx.NOT_FOUND or not name:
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
		self.list = helper.addLabeledControl(
			# Translators: label of the list of saved notes.
			_("&Saved notes:"), wx.ListBox, choices=store.loadConfig()["notes"], size=(300, 180))
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that adds a saved note.
		buttons.addButton(self, label=_("&Add...")).Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that renames a saved note.
		self.rename = buttons.addButton(self, label=_("&Rename..."))
		self.rename.Bind(wx.EVT_BUTTON, self._onRename)
		# Translators: a button that deletes a saved note.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		helper.addItem(buttons)
		self.list.Bind(wx.EVT_LISTBOX, lambda evt: self._update())
		self._finish(helper)
		if self.list.GetCount():
			self.list.SetSelection(0)
		self._update()
		self.list.SetFocus()

	def _update(self):
		selected = self.list.GetSelection() != wx.NOT_FOUND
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
		self.list.Set(config["notes"])
		if config["notes"]:
			self.list.SetSelection(max(0, min(select, len(config["notes"]) - 1)))
		self._update()
		self.list.SetFocus()

	def _onAdd(self, evt):
		note = self._ask()
		if note:
			notes = list(self.list.GetStrings()) + [note]
			self._save(notes, len(notes) - 1)

	def _onRename(self, evt):
		index = self.list.GetSelection()
		if index == wx.NOT_FOUND:
			return
		notes = list(self.list.GetStrings())
		note = self._ask(notes[index])
		if note:
			notes[index] = note
			self._save(notes, index)

	def _onDelete(self, evt):
		index = self.list.GetSelection()
		if index == wx.NOT_FOUND:
			return
		notes = list(self.list.GetStrings())
		del notes[index]
		self._save(notes, index)


class HistoryDialog(_Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Weight history"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = helper.addLabeledControl(
			# Translators: label of the history list.
			_("&Records, newest first:"), wx.ListCtrl, style=wx.LC_REPORT | wx.LC_SINGLE_SEL, size=(680, 300))
		columns = (
			# Translators: a column of the history list.
			(_("Date"), 140),
			# Translators: a column of the history list.
			(_("Weight"), 140),
			# Translators: a column of the history list.
			(_("Note"), 220),
			# Translators: a column of the history list.
			(_("Scale"), 160),
		)
		for index, (label, width) in enumerate(columns):
			self.list.InsertColumn(index, label, width=width)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that changes the note of a record.
		self.edit = buttons.addButton(self, label=_("&Edit note..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that deletes a history record.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		# Translators: a button that opens the folder of the history file.
		buttons.addButton(self, label=_("&Open folder")).Bind(wx.EVT_BUTTON, self._onFolder)
		helper.addItem(buttons)
		self._finish(helper)
		self._fill(0)
		self.list.SetFocus()

	def _fill(self, select):
		self._rows = store.loadHistory()
		self.list.DeleteAllItems()
		for row, record in enumerate(reversed(self._rows)):
			self.list.InsertItem(row, f"{record['date']} {record['time']}")
			self.list.SetItem(row, 1, formatReading(record["value"], record["unit"]))
			self.list.SetItem(row, 2, record["note"])
			self.list.SetItem(row, 3, record["device"])
		if self._rows:
			select = max(0, min(select, len(self._rows) - 1))
			self.list.Select(select)
			self.list.Focus(select)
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
		self.list.SetFocus()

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
		self.list.SetFocus()

	def _saveError(self):
		# Translators: an error when the history file cannot be written.
		gui.messageBox(_("Could not save. Close the history file if it is open in another program."),
			_("Weight history"), wx.OK | wx.ICON_ERROR, self)

	def _onFolder(self, evt):
		os.makedirs(store.DATA_DIR, exist_ok=True)
		os.startfile(store.DATA_DIR)
