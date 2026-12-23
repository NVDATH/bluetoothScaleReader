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
from .session import Session, formatReading
from .settings import BluetoothScalePanel

addonHandler.initTranslation()

# Translators: the category of this add-on's commands in Input Gestures.
_CATEGORY = _("Bluetooth Scale Reader")


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	def __init__(self):
		super().__init__()
		self._session = None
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
		self._stop(announce=False)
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
		if self._session is not None:
			self._stop()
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
		session = Session(device, self._onEnd, lambda index, reading: self._onRecorded(device, index, reading))
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		self._session = session
		# Translators: spoken when reading starts.
		ui.message(_("Reading {name}.").format(name=device["name"]))

	def _onEnd(self, session):
		if session.lastStable is not None:
			self._last = (session.device, session.lastStable)
		if self._session is session:
			self._session = None

	def _onRecorded(self, device, index, reading):
		if not store.loadConfig()["askNote"]:
			return
		# Let the weight be spoken before the dialog takes the focus.
		wx.CallLater(1500, self._askNote, index, reading)

	def _askNote(self, index, reading):
		dialog = dialogs.NoteDialog(gui.mainFrame, formatReading(reading.value, reading.unit))
		gui.mainFrame.prePopup()
		try:
			if dialog.ShowModal() == wx.ID_OK and dialog.note:
				try:
					store.setNote(index, dialog.note)
					store.addNote(dialog.note)
				except OSError:
					# Translators: spoken when the history file cannot be written.
					ui.message(_("Could not save to the history."))
		finally:
			dialog.Destroy()
			gui.mainFrame.postPopup()

	def _stop(self, announce=True):
		if self._session is None:
			if announce:
				# Translators: spoken when there is nothing to stop.
				ui.message(_("Not reading."))
			return
		self._session.stop()
		if announce:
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
		session = self._session
		if session is not None and session.lastStable is not None:
			return session.device, session.lastStable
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
	@script(description=_("Start or stop reading the default scale"), category=_CATEGORY)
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
