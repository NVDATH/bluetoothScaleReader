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
		self.list = helper.addLabeledControl(_("Sca&les:"), wx.ListBox, choices=[])
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that searches for a new scale.
		buttons.addButton(self, label=_("A&dd scale...")).Bind(wx.EVT_BUTTON, self._onAdd)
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
			self, label=_("As&k for a note after weighing on a body scale")))
		self.askNote.SetValue(config["askNote"])
		self.repeat = helper.addItem(wx.CheckBox(
			# Translators: a setting.
			self, label=_("Repeat the kitchen scale weight every &5 seconds")))
		self.repeat.SetValue(config["repeatKitchen"])
		# Translators: a button that opens the note manager.
		helper.addItem(wx.Button(self, label=_("Ma&nage notes..."))).Bind(
			wx.EVT_BUTTON, lambda evt: self._showChild(dialogs.NoteManagerDialog(self)))
		self.list.Bind(wx.EVT_LISTBOX, lambda evt: self._update())
		self._fill(0)

	def _showChild(self, dialog):
		with dialog:
			return dialog.ShowModal()

	def _fill(self, select):
		labels = []
		for device in self._devices:
			label = f"{device['name']}, {dialogs.kindLabel(device['kind'])}"
			if device["address"] == self._default:
				# Translators: marks the default scale in the list.
				label = _("{scale}, default").format(scale=label)
			labels.append(label)
		self.list.Set(labels)
		if labels:
			self.list.SetSelection(max(0, min(select, len(labels) - 1)))
		self._update()

	def _update(self):
		selected = self.list.GetSelection() != wx.NOT_FOUND
		for button in (self.rename, self.makeDefault, self.remove):
			button.Enable(selected)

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
		index = self.list.GetSelection()
		if index == wx.NOT_FOUND:
			return
		# Translators: prompt and title when renaming a scale.
		with wx.TextEntryDialog(self, _("Name:"), _("Rename scale"), self._devices[index]["name"]) as dialog:
			if dialog.ShowModal() == wx.ID_OK and dialog.GetValue().strip():
				self._devices[index]["name"] = dialog.GetValue().strip()
		self._fill(index)
		self.list.SetFocus()

	def _onDefault(self, evt):
		index = self.list.GetSelection()
		if index != wx.NOT_FOUND:
			self._default = self._devices[index]["address"]
			self._fill(index)
			self.list.SetFocus()

	def _onRemove(self, evt):
		index = self.list.GetSelection()
		if index == wx.NOT_FOUND:
			return
		# Translators: asked before removing a scale.
		question = _("Remove {name}?").format(name=self._devices[index]["name"])
		if gui.messageBox(question, self.title, wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		if self._devices.pop(index)["address"] == self._default:
			self._default = self._devices[0]["address"] if self._devices else ""
		self._fill(index)
		self.list.SetFocus()

	def onSave(self):
		config = store.loadConfig()
		old = {d["address"]: d for d in config["devices"]}
		for device in self._devices:
			last = old.get(device["address"], {}).get("lastMeasurement")
			if last:
				device["lastMeasurement"] = last
		config.update(
			devices=self._devices, defaultDevice=self._default,
			askNote=self.askNote.GetValue(), repeatKitchen=self.repeat.GetValue())
		store.saveConfig(config)
