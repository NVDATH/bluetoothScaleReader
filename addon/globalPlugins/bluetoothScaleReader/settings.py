# -*- coding: utf-8 -*-
import addonHandler
import gui
import wx
from gui import guiHelper
from gui.settingsDialogs import SettingsPanel

from . import body, diagnosticsDialog, dialogs, historyDialog, store, xiaomi, xiaomiDialog
from .profiles import isTested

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
			self,
			helper,
			_("De&vices:"),
			(
				# Translators: a column of the list of saved scales.
				(_("Name"), 180),
				# Translators: a column of the list of saved scales.
				(_("Type"), 130),
				# Translators: a column of the list of saved scales.
				(_("Default"), 80),
				# Translators: a column: whether this kind of device was tested with real hardware.
				(_("Support"), 120),
			),
			(530, 120),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that makes a scale the default one.
		self.makeDefault = buttons.addButton(self, label=_("Set as defaul&t"))
		self.makeDefault.Bind(wx.EVT_BUTTON, self._onDefault)
		# Translators: a button that searches for a new scale.
		self.add = buttons.addButton(self, label=_("A&dd device..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that adds a Xiaomi S200 or S400 scale.
		self.addXiaomi = buttons.addButton(self, label=_("Add &Xiaomi scale..."))
		self.addXiaomi.Bind(wx.EVT_BUTTON, self._onAddXiaomi)
		# Translators: a button that sets who uses the scale, for body composition.
		self.users = buttons.addButton(self, label=_("User&s..."))
		self.users.Bind(wx.EVT_BUTTON, self._onUsers)
		helper.addItem(buttons)
		self.askNote = helper.addItem(
			wx.CheckBox(
				# Translators: a setting.
				self,
				label=_("Move to the note field after wei&ghing on a body scale"),
			),
		)
		self.askNote.SetValue(config["askNote"])
		# Translators: a button that opens the history.
		helper.addItem(wx.Button(self, label=_("&History..."))).Bind(
			wx.EVT_BUTTON,
			lambda evt: self._showChild(historyDialog.HistoryDialog(self)),
		)
		# Translators: a button that writes a report about a device, to send to the developer.
		helper.addItem(wx.Button(self, label=_("Rep&ort an unsupported or failing device..."))).Bind(
			wx.EVT_BUTTON,
			self._onReport,
		)
		# Translators: a button that opens the note manager.
		helper.addItem(wx.Button(self, label=_("Ma&nage notes..."))).Bind(
			wx.EVT_BUTTON,
			lambda evt: self._showChild(dialogs.NoteManagerDialog(self)),
		)
		for event in (wx.EVT_LIST_ITEM_SELECTED, wx.EVT_LIST_ITEM_DESELECTED):
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self.list.Bind(wx.EVT_KEY_DOWN, self._onListKey)
		self.list.Bind(wx.EVT_CONTEXT_MENU, self._onContextMenu)
		self._fill(0)

	def _onReport(self, evt):
		known = [d["address"] for d in self._devices]
		with diagnosticsDialog.DiagnosticsDialog(self, known) as dialog:
			dialog.ShowModal()
			device, xiaomiWanted = dialog.addDevice, dialog.addXiaomi
		if xiaomiWanted:
			self._onAddXiaomi(None)
		elif device is not None:
			self._devices.append(device)
			if not self._default:
				self._default = device["address"]
			self._fill(len(self._devices) - 1)
			self.list.SetFocus()

	def _showChild(self, dialog):
		with dialog:
			return dialog.ShowModal()

	def _row(self, device):
		return (
			device["name"],
			dialogs.kindLabel(device["kind"]),
			# Translators: shown in the Default column for the default scale.
			_("Yes") if device["address"] == self._default else "",
			# Translators: this kind of device was tested with real hardware.
			_("Tested")
			if isTested(device["profile"])
			# Translators: this kind of device was never tested with real hardware.
			else _("Not yet tested"),
		)

	def _fill(self, select):
		rows = [self._row(device) for device in self._devices]
		# An emptied list that keeps the focus is spoken as "unknown", so leave it first.
		if not rows and self.list.HasFocus():
			self.add.SetFocus()
		dialogs.fillList(self.list, rows, select)
		self._update()

	def _update(self):
		index = self._index()
		self.makeDefault.Enable(index is not None)
		self.users.Enable(index is not None and self._devices[index]["profile"] == xiaomi.PROFILE_ID)

	def _onUsers(self, evt):
		index = self._index()
		if index is None or self._devices[index]["profile"] != xiaomi.PROFILE_ID:
			return
		device = self._devices[index]
		with dialogs.UsersDialog(self, body.users(device)) as dialog:
			if dialog.ShowModal() == wx.ID_OK:
				device["users"] = dialog.users
				device.pop("bodyProfile", None)
		self.list.SetFocus()

	def _index(self):
		"""The selected scale, or None when nothing or only the placeholder is selected."""
		index = self.list.GetFirstSelected()
		return index if 0 <= index < len(self._devices) else None

	def _onAdd(self, evt):
		with dialogs.AddDeviceDialog(self, [d["address"] for d in self._devices]) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			self._devices = [d for d in self._devices if d["address"] != dialog.device["address"]]
			self._devices.append(dialog.device)
		if not self._default:
			self._default = self._devices[-1]["address"]
		self._fill(len(self._devices) - 1)
		self.list.SetFocus()

	def _onAddXiaomi(self, evt):
		with xiaomiDialog.XiaomiScaleDialog(self) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			device = dialog.device
		# Adding a saved scale again replaces it, for a changed bindkey.
		addresses = [d["address"] for d in self._devices]
		if device["address"] in addresses:
			index = addresses.index(device["address"])
			for key in ("users", "bodyProfile"):
				if key in self._devices[index]:
					device[key] = self._devices[index][key]
			self._devices[index] = device
		else:
			index = len(self._devices)
			self._devices.append(device)
		if not self._default:
			self._default = device["address"]
		self._fill(index)
		self.list.SetFocus()

	def _onListKey(self, evt):
		key = evt.GetKeyCode()
		modifiers = evt.GetModifiers()
		if modifiers == wx.MOD_CONTROL and key in (wx.WXK_UP, wx.WXK_DOWN):
			self._move(-1 if key == wx.WXK_UP else 1)
		elif modifiers == wx.MOD_NONE and key == wx.WXK_F2:
			self._onRename(None)
		elif modifiers == wx.MOD_NONE and key in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE):
			self._onRemove(None)
		else:
			evt.Skip()

	def _move(self, step):
		index = self._index()
		if index is None or not 0 <= index + step < len(self._devices):
			return
		other = index + step
		devices = self._devices
		devices[index], devices[other] = devices[other], devices[index]
		# Changing the text of the focused row is spoken, so each row changes while unfocused.
		self._setRow(other)
		self.list.Select(index, False)
		self.list.Select(other)
		self.list.Focus(other)
		self._setRow(index)

	def _setRow(self, row):
		for column, text in enumerate(self._row(self._devices[row])):
			self.list.SetItem(row, column, text)

	def _onContextMenu(self, evt):
		index = self._index()
		if index is None:
			return
		menu = wx.Menu()
		actions = {}

		def add(label, action, enabled=True, check=None):
			if check is None:
				item = menu.Append(wx.ID_ANY, label)
			else:
				item = menu.AppendCheckItem(wx.ID_ANY, label)
				item.Check(check)
			item.Enable(enabled)
			actions[item.GetId()] = action

		isDefault = self._devices[index]["address"] == self._default
		# Translators: a menu item of the list of saved scales.
		add(_("Set as defaul&t"), self._toggleDefault, check=isDefault)
		if self._devices[index]["profile"] == xiaomi.PROFILE_ID:
			# Translators: a menu item of the list of saved scales.
			add(_("User&s..."), lambda: self._onUsers(None))
		# Translators: a menu item of the list of saved scales.
		add(_("Rena&me...") + "\tF2", lambda: self._onRename(None))
		# Translators: a menu item of the list of saved scales.
		add(_("Remo&ve") + "\tDel", lambda: self._onRemove(None))
		# Translators: a menu item of the list of saved scales.
		add(_("Move &up") + "\tCtrl+Up", lambda: self._move(-1), index > 0)
		# Translators: a menu item of the list of saved scales.
		add(_("Move do&wn") + "\tCtrl+Down", lambda: self._move(1), index < len(self._devices) - 1)
		position = self.list.GetItemRect(index).GetBottomLeft()
		try:
			chosen = self.list.GetPopupMenuSelectionFromUser(menu, position)
		finally:
			menu.Destroy()
		if chosen in actions:
			wx.CallAfter(actions[chosen])

	def _toggleDefault(self):
		index = self._index()
		if index is None:
			return
		address = self._devices[index]["address"]
		self._default = "" if address == self._default else address
		self._fill(index)
		self.list.SetFocus()

	def _onRename(self, evt):
		index = self._index()
		if index is None:
			return
		# Translators: prompt and title when renaming a scale.
		with wx.TextEntryDialog(self, _("Name:"), _("Rename device"), self._devices[index]["name"]) as dialog:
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
			devices=self._devices,
			defaultDevice=self._default,
			askNote=self.askNote.GetValue(),
		)
		store.saveConfig(config)
