# -*- coding: utf-8 -*-
import addonHandler
import globalPluginHandler
import globalVars
import gui
import scriptHandler
import ui
import wx
from gui.settingsDialogs import NVDASettingsDialog
from scriptHandler import script

from . import dialogs, historyDialog, store
from .profiles import KIND_KITCHEN
from .session import describe
from .settings import BluetoothScalePanel
from .window import ReadWindow

addonHandler.initTranslation()

# How long a single press waits for a second one, in milliseconds.
_DOUBLE_PRESS_MS = 500

# Translators: the category of this add-on's commands in Input Gestures.
_CATEGORY = _("Bluetooth Scale Reader")


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		self._window = None
		self._last = None  # (device, reading) of the latest stable weight
		self._pressTimer = None
		self._choosing = False
		NVDASettingsDialog.categoryClasses.append(BluetoothScalePanel)
		self._menu = wx.Menu()
		self._readMenu = wx.Menu()
		self._readIds = {}
		self._readShown = None
		self._readMenu.Bind(wx.EVT_MENU, self._onReadItem)
		# Translators: a submenu that lists the scales to read.
		self._menu.AppendSubMenu(self._readMenu, _("&Read"))
		self._fillReadMenu()
		store.listeners.append(self._onConfigSaved)
		# Translators: a menu item.
		self._append(_("&History..."), lambda: dialogs.showModal(historyDialog.HistoryDialog(gui.mainFrame)))
		# Translators: a menu item.
		self._append(
			_("&Settings..."),
			lambda: gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, BluetoothScalePanel),
		)
		self._menuItem = gui.mainFrame.sysTrayIcon.toolsMenu.AppendSubMenu(
			# Translators: the submenu of this add-on in the NVDA Tools menu.
			self._menu,
			_("Bluetooth Sca&le Reader"),
		)

	def _append(self, label, action):
		item = self._menu.Append(wx.ID_ANY, label)
		self._menu.Bind(wx.EVT_MENU, lambda evt: wx.CallAfter(action), item)

	def terminate(self):
		if self._onConfigSaved in store.listeners:
			store.listeners.remove(self._onConfigSaved)
		self._cancelPress()
		if self._window is not None:
			self._window.shutdown()
		try:
			NVDASettingsDialog.categoryClasses.remove(BluetoothScalePanel)
		except ValueError:
			pass
		try:
			gui.mainFrame.sysTrayIcon.toolsMenu.Remove(self._menuItem)
		except (RuntimeError, AttributeError):
			pass
		super().terminate()

	def _toggle(self, device=None):
		"""Open the reading window, or close it when called without a device while it is open."""
		if self._window is not None:
			self._closeWindow()
			# The window stays while it asks about saving.
			if device is None or self._window is not None:
				return
		if device is None:
			config = store.loadConfig()
			devices = config["devices"]
			device = next((d for d in devices if d["address"] == config["defaultDevice"]), None)
			device = device or (devices[0] if devices else None)
		if device is None:
			# Translators: spoken when no device has been added.
			ui.message(_("No device yet. Add one in the settings of Bluetooth Scale Reader."))
			return
		gui.mainFrame.prePopup()
		self._window = ReadWindow(gui.mainFrame, device, self._onClosed)
		self._window.Show()
		self._window.Raise()
		gui.mainFrame.postPopup()
		self._window.startReading()

	def _closeWindow(self):
		if self._window is not None:
			self._window.Close()

	def _onClosed(self, window):
		if window.lastStable is not None:
			self._last = (window.device, window.lastStable)
		if self._window is window:
			self._window = None

	def _deviceLabels(self, config):
		"""Return (menu label, device) in the order of the list in the settings."""
		labels = []
		for number, device in enumerate(config["devices"], 1):
			label = device["name"].replace("&", "&&")
			if device["address"] == config["defaultDevice"]:
				# Translators: marks the default device in the menu of devices.
				label = _("{name} (default)").format(name=label)
			if number < 10:
				label = f"&{number} {label}"
			labels.append((label, device))
		return labels

	def _onConfigSaved(self):
		wx.CallAfter(self._fillReadMenu)

	def _fillReadMenu(self):
		labels = self._deviceLabels(store.loadConfig())
		shown = [(label, device["address"]) for label, device in labels]
		if shown == self._readShown:
			return
		self._readShown = shown
		for item in list(self._readMenu.GetMenuItems()):
			self._readMenu.DestroyItem(item)
		self._readIds = {}
		for label, device in labels:
			self._readIds[self._readMenu.Append(wx.ID_ANY, label).GetId()] = device["address"]
		if not labels:
			# Translators: shown in the Read submenu when no scale was added.
			self._readMenu.Append(wx.ID_ANY, _("No devices")).Enable(False)

	def _onReadItem(self, evt):
		address = self._readIds.get(evt.GetId())
		if address is not None:
			wx.CallAfter(self._read, address)

	def _read(self, address):
		"""From the menu: show the window of this device, opening it when needed."""
		if self._window is not None and self._window.device["address"] == address:
			gui.mainFrame.prePopup()
			self._window.Raise()
			gui.mainFrame.postPopup()
			return
		device = next((d for d in store.loadConfig()["devices"] if d["address"] == address), None)
		if device is not None:
			self._toggle(device)

	def _activeSession(self):
		"""Return the running session, or None."""
		session = None if self._window is None else self._window.session
		return session if session is not None and session.active else None

	def _speakCurrent(self):
		session = self._activeSession()
		if session is not None:
			session.speakNow()
			return
		window = self._window
		if window is not None and window.lastStable is not None:
			reading = window.lastStable
		elif self._last is not None:
			reading = self._last[1]
		else:
			# Translators: spoken when nothing has been read yet.
			ui.message(_("No reading yet."))
			return
		# Translators: spoken for a value read earlier, when nothing is being read now.
		ui.message(_("Last reading: {reading}").format(reading=describe(reading)))

	def _tare(self):
		session = self._activeSession()
		if session is None:
			# Translators: spoken when a command needs a scale that is being read.
			ui.message(_("Not reading."))
			return
		if self._window.device["kind"] != KIND_KITCHEN:
			# Translators: spoken when the zero is set while not reading a kitchen scale.
			ui.message(_("Only for a kitchen scale."))
			return
		session.tare()

	def _chooseScale(self):
		"""Show a menu of the saved devices and read the chosen one."""
		config = store.loadConfig()
		devices = config["devices"]
		if self._choosing:
			return
		if not devices:
			self._toggle()
			return
		menu = wx.Menu()
		ids = [menu.Append(wx.ID_ANY, label).GetId() for label, _device in self._deviceLabels(config)]
		self._choosing = True
		gui.mainFrame.prePopup()
		try:
			chosen = gui.mainFrame.GetPopupMenuSelectionFromUser(menu)
		finally:
			gui.mainFrame.postPopup()
			menu.Destroy()
			self._choosing = False
		if chosen in ids:
			wx.CallAfter(self._toggle, devices[ids.index(chosen)])

	def _cancelPress(self):
		if self._pressTimer is not None:
			self._pressTimer.Stop()
			self._pressTimer = None

	# Translators: describes a command.
	@script(
		description=_("Open or close the reading window; press twice to choose a device"),
		category=_CATEGORY,
	)
	def script_toggle(self, gesture):
		repeat = scriptHandler.getLastScriptRepeatCount()
		self._cancelPress()
		if repeat == 0:
			self._pressTimer = wx.CallLater(_DOUBLE_PRESS_MS, self._toggle)
		elif repeat == 1:
			wx.CallAfter(self._chooseScale)

	# Translators: describes a command.
	@script(description=_("Speak the current weight"), category=_CATEGORY)
	def script_speakCurrent(self, gesture):
		wx.CallAfter(self._speakCurrent)

	# Translators: describes a command.
	@script(description=_("Set the weight on the kitchen scale as zero (tare)"), category=_CATEGORY)
	def script_tare(self, gesture):
		wx.CallAfter(self._tare)


if globalVars.appArgs.secure:
	GlobalPlugin = globalPluginHandler.GlobalPlugin  # noqa: F811
