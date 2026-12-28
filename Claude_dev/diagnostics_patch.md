# Diagnostics, device wording, support status

@@@ PATCH 1/13 | globalPlugins/bluetoothScaleReader/__init__.py | change 1
@@@ OLD
			device = device or (devices[0] if devices else None)
		if device is None:
			# Translators: spoken when no scale has been added.
			ui.message(_("No scale yet. Add one in the settings of Bluetooth Scale Reader."))
			return
		gui.mainFrame.prePopup()
@@@ NEW
			device = device or (devices[0] if devices else None)
		if device is None:
			# Translators: spoken when no device has been added.
			ui.message(_("No device yet. Add one in the settings of Bluetooth Scale Reader."))
			return
		gui.mainFrame.prePopup()
@@@ END

@@@ PATCH 2/13 | globalPlugins/bluetoothScaleReader/dialogs.py | change 2
@@@ OLD
	def __init__(self, parent, knownAddresses):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Add scale"))
		self._known = set(knownAddresses)
		self._found = []
@@@ NEW
	def __init__(self, parent, knownAddresses):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Add device"))
		self._known = set(knownAddresses)
		self._found = []
@@@ END

@@@ PATCH 3/13 | globalPlugins/bluetoothScaleReader/dialogs.py | change 3
@@@ OLD
			self, helper,
			# Translators: label of the list of scales found while searching.
			_("&Scales found (step on the scale or put something on it):"),
			(
				# Translators: a column of the list of found scales.
@@@ NEW
			self, helper,
			# Translators: label of the list of scales found while searching.
			_("&Devices found (turn the device on and use it):"),
			(
				# Translators: a column of the list of found scales.
@@@ END

@@@ PATCH 4/13 | globalPlugins/bluetoothScaleReader/dialogs.py | change 4
@@@ OLD
		self.again.Enable()
		# Translators: spoken when the search for scales ends. {count} is the number of scales found.
		ui.message(_("Search finished. Scales found: {count}").format(count=len(self._found)))

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
@@@ NEW
		self.again.Enable()
		# Translators: spoken when the search for scales ends. {count} is the number of scales found.
		ui.message(_("Search finished. Devices found: {count}").format(count=len(self._found)))

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
@@@ END

@@@ PATCH 5/13 | globalPlugins/bluetoothScaleReader/dialogs.py | change 5
@@@ OLD
		if not 0 <= index < len(self._found) or not name:
			# Translators: an error in the Add scale dialog.
			gui.messageBox(_("Choose a scale and enter a name."), _("Add scale"), wx.OK | wx.ICON_ERROR, self)
			return
		self._stopScan()
@@@ NEW
		if not 0 <= index < len(self._found) or not name:
			# Translators: an error in the Add scale dialog.
			gui.messageBox(_("Choose a device and enter a name."), _("Add device"), wx.OK | wx.ICON_ERROR, self)
			return
		self._stopScan()
@@@ END

@@@ PATCH 6/13 | globalPlugins/bluetoothScaleReader/settings.py | change 6
@@@ OLD
from gui.settingsDialogs import SettingsPanel

from . import dialogs, store, xiaomiDialog

addonHandler.initTranslation()
@@@ NEW
from gui.settingsDialogs import SettingsPanel

from . import diagnosticsDialog, dialogs, store, xiaomiDialog
from .profiles import isTested

addonHandler.initTranslation()
@@@ END

@@@ PATCH 7/13 | globalPlugins/bluetoothScaleReader/settings.py | change 7
@@@ OLD
		# Translators: label of the list of saved scales.
		self.list = dialogs.makeList(
			self, helper, _("Sca&les:"),
			(
				# Translators: a column of the list of saved scales.
@@@ NEW
		# Translators: label of the list of saved scales.
		self.list = dialogs.makeList(
			self, helper, _("De&vices:"),
			(
				# Translators: a column of the list of saved scales.
@@@ END

@@@ PATCH 8/13 | globalPlugins/bluetoothScaleReader/settings.py | change 8
@@@ OLD
				# Translators: a column of the list of saved scales.
				(_("Default"), 80),
			),
			(410, 120),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
@@@ NEW
				# Translators: a column of the list of saved scales.
				(_("Default"), 80),
				# Translators: a column: whether this kind of device was tested with real hardware.
				(_("Support"), 120),
			),
			(530, 120),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
@@@ END

@@@ PATCH 9/13 | globalPlugins/bluetoothScaleReader/settings.py | change 9
@@@ OLD
		self.makeDefault.Bind(wx.EVT_BUTTON, self._onDefault)
		# Translators: a button that searches for a new scale.
		self.add = buttons.addButton(self, label=_("A&dd scale..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that adds a Xiaomi S200 or S400 scale.
@@@ NEW
		self.makeDefault.Bind(wx.EVT_BUTTON, self._onDefault)
		# Translators: a button that searches for a new scale.
		self.add = buttons.addButton(self, label=_("A&dd device..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that adds a Xiaomi S200 or S400 scale.
@@@ END

@@@ PATCH 10/13 | globalPlugins/bluetoothScaleReader/settings.py | change 10
@@@ OLD
			self, label=_("Move to the note field after wei&ghing on a body scale")))
		self.askNote.SetValue(config["askNote"])
		# Translators: a button that opens the note manager.
		helper.addItem(wx.Button(self, label=_("Ma&nage notes..."))).Bind(
@@@ NEW
			self, label=_("Move to the note field after wei&ghing on a body scale")))
		self.askNote.SetValue(config["askNote"])
		# Translators: a button that checks a device and writes a report to send to the developer.
		helper.addItem(wx.Button(self, label=_("Diagn&ostics..."))).Bind(
			wx.EVT_BUTTON, lambda evt: self._showChild(diagnosticsDialog.DiagnosticsDialog(self)))
		# Translators: a button that opens the note manager.
		helper.addItem(wx.Button(self, label=_("Ma&nage notes..."))).Bind(
@@@ END

@@@ PATCH 11/13 | globalPlugins/bluetoothScaleReader/settings.py | change 11
@@@ OLD
			# Translators: shown in the Default column for the default scale.
			_("Yes") if device["address"] == self._default else "",
		)

@@@ NEW
			# Translators: shown in the Default column for the default scale.
			_("Yes") if device["address"] == self._default else "",
			# Translators: this kind of device was tested with real hardware.
			_("Tested") if isTested(device["profile"]) else
			# Translators: this kind of device was never tested with real hardware.
			_("Not yet tested"),
		)

@@@ END

@@@ PATCH 12/13 | globalPlugins/bluetoothScaleReader/settings.py | change 12
@@@ OLD
			return
		# Translators: prompt and title when renaming a scale.
		with wx.TextEntryDialog(self, _("Name:"), _("Rename scale"), self._devices[index]["name"]) as dialog:
			if dialog.ShowModal() == wx.ID_OK and dialog.GetValue().strip():
				self._devices[index]["name"] = dialog.GetValue().strip()
@@@ NEW
			return
		# Translators: prompt and title when renaming a scale.
		with wx.TextEntryDialog(self, _("Name:"), _("Rename device"), self._devices[index]["name"]) as dialog:
			if dialog.ShowModal() == wx.ID_OK and dialog.GetValue().strip():
				self._devices[index]["name"] = dialog.GetValue().strip()
@@@ END

@@@ PATCH 13/13 | globalPlugins/bluetoothScaleReader/profiles.py | change 13
@@@ OLD


def identify(manufacturerData, serviceData, serviceUuids=()):
	"""Return (profile, reading) for a recognized device, or (None, None)."""
@@@ NEW


# Profiles that were checked with a real device. Add to this after a successful test.
_TESTED = {"miScale", "reflex", "heartRate"}


def isTested(profileId):
	return profileId in _TESTED


def identify(manufacturerData, serviceData, serviceUuids=()):
	"""Return (profile, reading) for a recognized device, or (None, None)."""
@@@ END
