# -*- coding: utf-8 -*-
import addonHandler
import gui
import wx
from gui import guiHelper
from gui.settingsDialogs import SettingsPanel

from . import dialogs, store

addonHandler.initTranslation()


class BluetoothScalePanel(SettingsPanel):
	# Translators: title of the settings category of this add-on.
	title = _("Bluetooth Scale Reader")

	def makeSettings(self, settingsSizer):
		# Scale changes are kept here until Settings is saved. Notes are saved by their own dialog.
		config = store.loadConfig()
		self._devices = [dict(d) for d in config["devices"]]
		self._default = config["defaultDevice"]
		helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		# Translators: label of the list of saved scales.
		self.list = dialogs.makeList(
			self, helper, _("Sca&les:"),
			(
				# Translators: a column of the list of saved scales.
				(_("Name"), 180),
				# Translators: a column of the list of saved scales.
				(_("Type"), 130),
				# Translators: a column of the list of saved scales.
				(_("Default"), 80),
			),
			(410, 120),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that searches for a new scale.
		self.add = buttons.addButton(self, label=_("A&dd scale..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that renames a scale.
		self.rename = buttons.addButton(self, label=_("Rena&me..."))
		self.rename.Bind(wx.EVT_BUTTON, self._onRename)
		# Translators: a button that makes a scale the default one.
		self.makeDefault = buttons.addButton(self, label=_("Set as defaul&t"))
		self.makeDefault.Bind(wx.EVT_BUTTON, self._onDefault)
		# Translators: a button that removes a saved scale.
		self.remove = buttons.addButton(self, label=_("Remo&ve"))
		self.remove.Bind(wx.EVT_BUTTON, self._onRemove)
		helper.addItem(buttons)
		self.askNote = helper.addItem(wx.CheckBox(
			# Translators: a setting.
			self, label=_("Move to the note field after wei&ghing on a body scale")))
		self.askNote.SetValue(config["askNote"])
		# Translators: a button that opens the note manager.
		helper.addItem(wx.Button(self, label=_("Ma&nage notes..."))).Bind(
			wx.EVT_BUTTON, lambda evt: self._showChild(dialogs.NoteManagerDialog(self)))
		for event in (wx.EVT_LIST_ITEM_SELECTED, wx.EVT_LIST_ITEM_DESELECTED):
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self._fill(0)

	def _showChild(self, dialog):
		with dialog:
			return dialog.ShowModal()

	def _fill(self, select):
		rows = [
			(
				device["name"],
				dialogs.kindLabel(device["kind"]),
				# Translators: shown in the Default column for the default scale.
				_("Yes") if device["address"] == self._default else "",
			)
			for device in self._devices
		]
		# An emptied list that keeps the focus is spoken as "unknown", so leave it first.
		if not rows and self.list.HasFocus():
			self.add.SetFocus()
		dialogs.fillList(self.list, rows, select)
		self._update()

	def _update(self):
		selected = self._index() is not None
		for button in (self.rename, self.makeDefault, self.remove):
			button.Enable(selected)

	def _index(self):
		"""The selected scale, or None when nothing or only the placeholder is selected."""
		index = self.list.GetFirstSelected()
		return index if 0 <= index < len(self._devices) else None

	def _onAdd(self, evt):
		with dialogs.AddDeviceDialog(self, [d["address"] for d in self._devices]) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			self._devices.append(dialog.device)
		if not self._default:
			self._default = self._devices[-1]["address"]
		self._fill(len(self._devices) - 1)
		self.list.SetFocus()

	def _onRename(self, evt):
		index = self._index()
		if index is None:
			return
		# Translators: prompt and title when renaming a scale.
		with wx.TextEntryDialog(self, _("Name:"), _("Rename scale"), self._devices[index]["name"]) as dialog:
			if dialog.ShowModal() == wx.ID_OK and dialog.GetValue().strip():
				self._devices[index]["name"] = dialog.GetValue().strip()
		self._fill(index)
		self.list.SetFocus()

	def _onDefault(self, evt):
		index = self._index()
		if index is not None:
			self._default = self._devices[index]["address"]
			self._fill(index)
			self.list.SetFocus()

	def _onRemove(self, evt):
		index = self._index()
		if index is None:
			return
		# Translators: asked before removing a scale.
		question = _("Remove {name}?").format(name=self._devices[index]["name"])
		if gui.messageBox(question, self.title, wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		if self._devices.pop(index)["address"] == self._default:
			self._default = self._devices[0]["address"] if self._devices else ""
		self._fill(index)
		(self.list if self._devices else self.add).SetFocus()

	def onSave(self):
		config = store.loadConfig()
		old = {d["address"]: d for d in config["devices"]}
		for device in self._devices:
			# These are written while reading, possibly after this panel was opened.
			stored = old.get(device["address"], {})
			for key in ("lastMeasurement", "options"):
				if key in stored:
					device[key] = stored[key]
		config.update(
			devices=self._devices, defaultDevice=self._default,
			askNote=self.askNote.GetValue())
		store.saveConfig(config)
