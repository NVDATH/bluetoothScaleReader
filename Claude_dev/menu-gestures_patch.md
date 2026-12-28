# Simpler menu and commands, double press to choose a device

@@@ PATCH 1/6 | globalPlugins/bluetoothScaleReader/__init__.py | Imports
@@@ OLD
import globalVars
import gui
import ui
import wx
from gui.settingsDialogs import NVDASettingsDialog
from scriptHandler import script

from . import dialogs, store
from .profiles import KIND_KITCHEN
from .session import formatReading, describe
@@@ NEW
import globalVars
import gui
import scriptHandler
import ui
import wx
from gui.settingsDialogs import NVDASettingsDialog
from scriptHandler import script

from . import dialogs, store
from .profiles import KIND_KITCHEN
from .session import describe
@@@ END

@@@ PATCH 2/6 | globalPlugins/bluetoothScaleReader/__init__.py | Press timer
@@@ OLD
addonHandler.initTranslation()

# Translators: the category
@@@ NEW
addonHandler.initTranslation()

# How long a single press waits for a second one, in milliseconds.
_DOUBLE_PRESS_MS = 500

# Translators: the category
@@@ END

@@@ PATCH 3/6 | globalPlugins/bluetoothScaleReader/__init__.py | State
@@@ OLD
		self._last = None  # (device, reading) of the latest stable weight
@@@ NEW
		self._last = None  # (device, reading) of the latest stable weight
		self._pressTimer = None
		self._choosing = False
@@@ END

@@@ PATCH 4/6 | globalPlugins/bluetoothScaleReader/__init__.py | Three menu items
@@@ OLD
		# Translators: a menu item.
		self._append(_("&Read default scale"), lambda: self._toggle())
		# Translators: a menu item that lets the user choose which scale to read.
		self._append(_("Read a&nother scale..."), self._chooseScale)
		# Translators: a menu item.
		self._append(_("S&top reading"), self._stop)
		# Translators: a menu item.
		self._append(_("Re&peat last weight"), self._repeat)
		# Translators: a menu item.
		self._append(_("Speak &current weight"), self._speakCurrent)
		# Translators: a menu item that counts the weight from what is on the scale now (tare).
		self._append(_("Set &zero (tare)"), self._tare)
		# Translators: a menu item.
		self._append(_("Sa&ve last kitchen weight..."), self._saveLast)
		# Translators: a menu item.
		self._append(_("&History..."), lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))
		# Translators: a menu item.
		self._append(_("&Manage notes..."), lambda: dialogs.showModal(dialogs.NoteManagerDialog(gui.mainFrame)))
		# Translators: a menu item.
		self._append(_("&Settings..."), lambda: gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, BluetoothScalePanel))
@@@ NEW
		# Translators: a menu item.
		self._append(_("&Settings..."), lambda: gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, BluetoothScalePanel))
		# Translators: a menu item that opens the reading window of the default scale.
		self._append(_("&Read"), self._read)
		# Translators: a menu item.
		self._append(_("&History..."), lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))
@@@ END

@@@ PATCH 5/6 | globalPlugins/bluetoothScaleReader/__init__.py | Stop the timer on exit
@@@ OLD
	def terminate(self):
		self._closeWindow()
@@@ NEW
	def terminate(self):
		self._cancelPress()
		self._closeWindow()
@@@ END

@@@ PATCH 6/6 | globalPlugins/bluetoothScaleReader/__init__.py | Commands
@@@ OLD
	def _stop(self):
		if self._window is None or self._window.session is None or not self._window.session.active:
			# Translators: spoken when there is nothing to stop.
			ui.message(_("Not reading."))
			return
		self._window.stopReading()
		# Translators: spoken when reading stops.
		ui.message(_("Stopped."))

	def _activeSession(self):
		"""Return the running session, or None after saying that nothing is being read."""
		session = None if self._window is None else self._window.session
		if session is None or not session.active:
			# Translators: spoken when a command needs a scale that is being read.
			ui.message(_("Not reading."))
			return None
		return session

	def _speakCurrent(self):
		session = self._activeSession()
		if session is not None:
			session.speakNow()

	def _tare(self):
		session = self._activeSession()
		if session is None:
			return
		if self._window.device["kind"] != KIND_KITCHEN:
			# Translators: spoken when the zero is set while reading a body scale.
			ui.message(_("Only for a kitchen scale."))
			return
		session.tare()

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
		ui.message(describe(current[1]))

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
	@script(description=_("Speak the current weight"), category=_CATEGORY)
	def script_speakCurrent(self, gesture):
		wx.CallAfter(self._speakCurrent)

	# Translators: describes a command.
	@script(description=_("Set the weight on the kitchen scale as zero (tare)"), category=_CATEGORY)
	def script_tare(self, gesture):
		wx.CallAfter(self._tare)

	# Translators: describes a command.
	@script(description=_("Save the last kitchen weight with a note"), category=_CATEGORY)
	def script_save(self, gesture):
		wx.CallAfter(self._saveLast)

	# Translators: describes a command.
	@script(description=_("Open the weight history"), category=_CATEGORY)
	def script_history(self, gesture):
		wx.CallAfter(lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))
@@@ NEW
	def _read(self):
		"""From the menu: show the open reading window, or open the default scale."""
		if self._window is None:
			self._toggle()
			return
		gui.mainFrame.prePopup()
		self._window.Raise()
		gui.mainFrame.postPopup()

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
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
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
		ids = []
		for number, device in enumerate(devices, 1):
			label = device["name"].replace("&", "&&")
			if device["address"] == config["defaultDevice"]:
				# Translators: marks the default device in the menu of devices.
				label = _("{name} (default)").format(name=label)
			if number < 10:
				label = f"&{number} {label}"
			ids.append(menu.Append(wx.ID_ANY, label).GetId())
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
	@script(description=_("Open or close the reading window; press twice to choose a device"), category=_CATEGORY)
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
@@@ END
