# -*- coding: utf-8 -*-
import addonHandler
import globalPluginHandler
import globalVars
import gui
import ui
import wx
from gui.settingsDialogs import NVDASettingsDialog
from scriptHandler import script

from . import dialogs, store
from .profiles import KIND_KITCHEN
from .session import formatReading
from .settings import BluetoothScalePanel
from .window import ReadWindow

addonHandler.initTranslation()

# Translators: the category of this add-on's commands in Input Gestures.
_CATEGORY = _("Bluetooth Scale Reader")


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		self._window = None
		self._last = None  # (device, reading) of the latest stable weight
		NVDASettingsDialog.categoryClasses.append(BluetoothScalePanel)
		self._menu = wx.Menu()
		# Translators: a menu item.
		self._append(_("&Read default scale"), lambda: self._toggle())
		# Translators: a menu item that lets the user choose which scale to read.
		self._append(_("Read a&nother scale..."), self._chooseScale)
		# Translators: a menu item.
		self._append(_("S&top reading"), self._stop)
		# Translators: a menu item.
		self._append(_("Re&peat last weight"), self._repeat)
		# Translators: a menu item.
		self._append(_("Sa&ve last kitchen weight..."), self._saveLast)
		# Translators: a menu item.
		self._append(_("&History..."), lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))
		# Translators: a menu item.
		self._append(_("&Manage notes..."), lambda: dialogs.showModal(dialogs.NoteManagerDialog(gui.mainFrame)))
		# Translators: a menu item.
		self._append(_("&Settings..."), lambda: gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, BluetoothScalePanel))
		self._menuItem = gui.mainFrame.sysTrayIcon.toolsMenu.AppendSubMenu(
			# Translators: the submenu of this add-on in the NVDA Tools menu.
			self._menu, _("Bluetooth Sca&le Reader"))

	def _append(self, label, action):
		item = self._menu.Append(wx.ID_ANY, label)
		self._menu.Bind(wx.EVT_MENU, lambda evt: wx.CallAfter(action), item)

	def terminate(self):
		self._closeWindow()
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
			if device is None:
				return
		if device is None:
			config = store.loadConfig()
			devices = config["devices"]
			device = next((d for d in devices if d["address"] == config["defaultDevice"]), None)
			device = device or (devices[0] if devices else None)
		if device is None:
			# Translators: spoken when no scale has been added.
			ui.message(_("No scale yet. Add one in the settings of Bluetooth Scale Reader."))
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

	def _stop(self):
		if self._window is None or self._window.session is None or not self._window.session.active:
			# Translators: spoken when there is nothing to stop.
			ui.message(_("Not reading."))
			return
		self._window.stopReading()
		# Translators: spoken when reading stops.
		ui.message(_("Stopped."))

	def _chooseScale(self):
		devices = store.loadConfig()["devices"]
		if not devices:
			self._toggle()
			return
		# Translators: prompt and title of the dialog that chooses a scale.
		dialog = wx.SingleChoiceDialog(gui.mainFrame, _("Scale:"), _("Read a scale"), [d["name"] for d in devices])
		gui.mainFrame.prePopup()
		try:
			index = dialog.GetSelection() if dialog.ShowModal() == wx.ID_OK else None
		finally:
			dialog.Destroy()
			gui.mainFrame.postPopup()
		if index is not None:
			wx.CallAfter(self._toggle, devices[index])

	def _current(self):
		window = self._window
		if window is not None and window.lastStable is not None:
			return window.device, window.lastStable
		return self._last

	def _repeat(self):
		current = self._current()
		if current is None:
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
			return
		ui.message(formatReading(current[1].value, current[1].unit))

	def _saveLast(self):
		current = self._current()
		if current is None or current[0]["kind"] != KIND_KITCHEN:
			# Translators: spoken when there is no kitchen weight to save.
			ui.message(_("No kitchen weight to save."))
			return
		device, reading = current
		dialog = dialogs.NoteDialog(gui.mainFrame, formatReading(reading.value, reading.unit))
		gui.mainFrame.prePopup()
		try:
			if dialog.ShowModal() != wx.ID_OK:
				return
			try:
				store.addRecord(device, reading, dialog.note)
				store.addNote(dialog.note)
			except OSError:
				# Translators: spoken when the history file cannot be written.
				ui.message(_("Could not save to the history."))
				return
		finally:
			dialog.Destroy()
			gui.mainFrame.postPopup()
		# Translators: spoken after a record was saved.
		wx.CallLater(500, ui.message, _("Saved."))

	# Translators: describes a command.
	@script(description=_("Open or close the reading window of the default scale"), category=_CATEGORY)
	def script_toggle(self, gesture):
		wx.CallAfter(self._toggle)

	# Translators: describes a command.
	@script(description=_("Repeat the last weight"), category=_CATEGORY)
	def script_repeat(self, gesture):
		wx.CallAfter(self._repeat)

	# Translators: describes a command.
	@script(description=_("Save the last kitchen weight with a note"), category=_CATEGORY)
	def script_save(self, gesture):
		wx.CallAfter(self._saveLast)

	# Translators: describes a command.
	@script(description=_("Open the weight history"), category=_CATEGORY)
	def script_history(self, gesture):
		wx.CallAfter(lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))


if globalVars.appArgs.secure:
	GlobalPlugin = globalPluginHandler.GlobalPlugin  # noqa: F811
