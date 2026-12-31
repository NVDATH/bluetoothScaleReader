@@@ PATCH 1/9 | globalPlugins/bluetoothScaleReader/dialogs.py | History dialog moves to its own module
@@@ OLD
def _syncDevices():
	"""(name, address, users) of the Xiaomi scales that have users."""
	return [
		(d["name"], d["address"], body.users(d))
		for d in store.loadConfig()["devices"]
		if d["profile"] == xiaomi.PROFILE_ID and body.users(d)
	]


class HistoryDialog(_Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("History"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self._filterChoices = ("all", "scale", KIND_HEART)
		self.filterChoice = helper.addLabeledControl(
			# Translators: filter choice in the history dialog.
			_("&Show:"),
			wx.Choice,
			choices=[
				# Translators: filter option showing all history records.
				_("All records"),
				# Translators: filter option showing only scale records.
				_("Scales only"),
				# Translators: filter option showing only heart rate records.
				_("Heart rate only"),
			],
		)
		self.filterChoice.SetSelection(0)
		self.filterChoice.Bind(wx.EVT_CHOICE, lambda evt: self._fill(0))
		self.list = makeList(
			self, helper,
			# Translators: label of the history list.
			_("&Records, newest first:"),
			(
				# Translators: a column of the history list.
				(_("Date"), 140),
				# Translators: a column of the history list.
				(_("Value"), 140),
				# Translators: a column of the history list: who was weighed.
				(_("User"), 120),
				# Translators: a column of the history list.
				(_("Note"), 220),
				# Translators: a column of the history list.
				(_("Device"), 160),
			),
			(800, 300),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that changes the note of a record.
		self.edit = buttons.addButton(self, label=_("&Edit note..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that shows all values of a history record.
		self.details = buttons.addButton(self, label=_("Deta&ils..."))
		self.details.Bind(wx.EVT_BUTTON, self._onDetails)
		# Translators: a button that deletes a history record.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		# Translators: a button that opens the folder of the history file.
		self.folder = buttons.addButton(self, label=_("&Open folder"))
		self.folder.Bind(wx.EVT_BUTTON, self._onFolder)
		# Translators: a button that gets the weighings from the Xiaomi account.
		self.sync = buttons.addButton(self, label=_("S&ync from Xiaomi"))
		self.sync.Bind(wx.EVT_BUTTON, self._onSync)
		self._syncing = False
		if not _syncDevices():
			self.sync.Hide()
			self.sync.Disable()
		helper.addItem(buttons)
		self._finish(helper)
		self._fill(0)
		self.list.SetFocus()

	def _fill(self, select):
		allRows = store.loadHistory()
		mode = self._filterChoices[max(0, self.filterChoice.GetSelection())]
		self._filteredIndices = [
			i for i, r in enumerate(allRows)
			if mode == "all"
			or (mode == KIND_HEART and r.get("kind") == KIND_HEART)
			or (mode == "scale" and r.get("kind") in (KIND_BODY, "kitchen", "", None))
		]
		self._rows = allRows
		if not self._filteredIndices and self.list.HasFocus():
			self.folder.SetFocus()
		fillList(self.list, [
			(
				f"{allRows[i]['date']} {allRows[i]['time']}",
				self._formatHistoryValue(allRows[i]),
				allRows[i].get("userName") or allRows[i].get("user") or "",
				allRows[i]["note"],
				allRows[i]["device"],
			)
			for i in reversed(self._filteredIndices)
		], select)
		hasItems = bool(self._filteredIndices)
		self.edit.Enable(hasItems)
		self.details.Enable(hasItems)
		self.delete.Enable(hasItems)

	def _formatHistoryValue(self, record):
		base = formatReading(record["value"], record["unit"])
		if record.get("kind") == KIND_HEART and record.get("duration"):
			# Translators: detailed heart rate summary in history list.
			return _("Avg {avg} bpm (Min {min}, Max {max}, Time {duration})").format(
				avg=record.get("avg") or int(round(float(record["value"]))),
				min=record.get("min", "-"),
				max=record.get("max", "-"),
				duration=record.get("duration", "-"),
			)
		return base

	def _selected(self):
		"""Return (row in the list, index in the file) or None."""
		row = self.list.GetFirstSelected()
		if row < 0 or row >= len(self._filteredIndices):
			return None
		return (row, self._filteredIndices[len(self._filteredIndices) - 1 - row])

	def _onSync(self, evt):
		if self._syncing:
			return
		account = xiaomi_cloud.load_account(store.ACCOUNT_PATH)
		if account is None:
			# Translators: shown when syncing without a saved Xiaomi sign-in.
			self._syncFailed(_("Sign in first: in the settings, Add Xiaomi scale, then Get scales from the account."))
			return
		self._syncing = True
		self.list.SetFocus() if self._filteredIndices else self.folder.SetFocus()
		self.sync.Disable()
		# Translators: spoken while the weighings are fetched.
		ui.message(_("Connecting to Xiaomi."))
		threading.Thread(
			target=self._fetchCloud, args=(account, _syncDevices()),
			name="BluetoothScaleReaderSync", daemon=True).start()

	def _fetchCloud(self, account, devices):
		try:
			records = xiaomi_history.fetch(xiaomi_cloud.Session(*account), devices)
		except xiaomi_cloud.CloudError as e:
			wx.CallAfter(self._syncFailed, str(e))
		except Exception as e:
			# The text of the error can hold sign-in data.
			log.error("bluetoothScaleReader: sync failed: %s" % type(e).__name__)
			# Translators: an error when the Xiaomi server cannot be used.
			wx.CallAfter(self._syncFailed, _("Could not connect to Xiaomi."))
		else:
			wx.CallAfter(self._onSynced, records)

	def _syncEnded(self):
		self._syncing = False
		self.sync.Enable()

	def _syncFailed(self, message):
		if not self:
			return
		self._syncEnded()
		gui.messageBox(message, self.GetTitle(), wx.OK | wx.ICON_ERROR, self)

	def _onSynced(self, records):
		if not self:
			return
		self._syncEnded()
		rows, added, updated = xiaomi_history.merge(store.loadHistory(), records)
		if added or updated:
			try:
				store.saveHistory(rows)
			except OSError:
				self._saveError()
				return
			self._fill(0)
		# Translators: spoken after syncing. {added} and {updated} are numbers of records.
		ui.message(_("Sync finished. Added: {added}. Updated: {updated}.").format(added=added, updated=updated))

	def _onDetails(self, evt):
		selected = self._selected()
		if selected is None:
			return
		with DetailsDialog(self, self._rows[selected[1]]) as dialog:
			dialog.ShowModal()

	def _onEdit(self, evt):
		selected = self._selected()
		if selected is None:
			return
		row, index = selected
		record = self._rows[index]
		with NoteDialog(self, self._formatHistoryValue(record), record["note"]) as dialog:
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
		if gui.messageBox(_("Delete this record?"), _("History"), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		rows = store.loadHistory()
		if index < len(rows):
			workoutFile = rows[index].get("workoutFile", "")
			del rows[index]
			try:
				store.saveHistory(rows)
				if workoutFile:
					store.deleteWorkoutLog(workoutFile)
			except OSError:
				self._saveError()
		self._fill(row)
		(self.list if self._rows else self.folder).SetFocus()

	def _saveError(self):
		# Translators: an error when the history file cannot be written.
		gui.messageBox(_("Could not save. Close the history file if it is open in another program."),
			_("History"), wx.OK | wx.ICON_ERROR, self)

	def _onFolder(self, evt):
		os.makedirs(store.DATA_DIR, exist_ok=True)
		os.startfile(store.DATA_DIR)
@@@ NEW
@@@ END

@@@ PATCH 2/9 | globalPlugins/bluetoothScaleReader/dialogs.py | Unused imports
@@@ OLD
import datetime
import os
import threading
from collections import Counter
@@@ NEW
import datetime
from collections import Counter
@@@ END

@@@ PATCH 3/9 | globalPlugins/bluetoothScaleReader/dialogs.py | Unused logger
@@@ OLD
from gui import guiHelper
from logHandler import log
@@@ NEW
from gui import guiHelper
@@@ END

@@@ PATCH 4/9 | globalPlugins/bluetoothScaleReader/dialogs.py | Unused cloud imports
@@@ OLD
from . import body, store, xiaomi, xiaomi_cloud, xiaomi_history
@@@ NEW
from . import body, store
@@@ END

@@@ PATCH 5/9 | globalPlugins/bluetoothScaleReader/__init__.py | Import the history module
@@@ OLD
from . import dialogs, store
@@@ NEW
from . import dialogs, historyDialog, store
@@@ END

@@@ PATCH 6/9 | globalPlugins/bluetoothScaleReader/__init__.py | Open the new dialog
@@@ OLD
dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame))
@@@ NEW
dialogs.showModal(historyDialog.HistoryDialog(gui.mainFrame))
@@@ END

@@@ PATCH 7/9 | globalPlugins/bluetoothScaleReader/settings.py | Import the history module
@@@ OLD
from . import body, diagnosticsDialog, dialogs, store, xiaomi, xiaomiDialog
@@@ NEW
from . import body, diagnosticsDialog, dialogs, historyDialog, store, xiaomi, xiaomiDialog
@@@ END

@@@ PATCH 8/9 | globalPlugins/bluetoothScaleReader/settings.py | History button
@@@ OLD
		# Translators: a button that writes a report about a device, to send to the developer.
@@@ NEW
		# Translators: a button that opens the history.
		helper.addItem(wx.Button(self, label=_("&History..."))).Bind(
			wx.EVT_BUTTON, lambda evt: self._showChild(historyDialog.HistoryDialog(self)))
		# Translators: a button that writes a report about a device, to send to the developer.
@@@ END

@@@ PATCH 9/9 | globalPlugins/bluetoothScaleReader/historyDialog.py | New history dialog
@@@ FILE
# -*- coding: utf-8 -*-
"""The history as years, months, days and records."""

import os
import threading
import time

import addonHandler
import api
import gui
import ui
import wx
from gui import guiHelper
from logHandler import log

from . import body, dialogs, store, xiaomi, xiaomi_cloud, xiaomi_history
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER
from .session import formatReading

addonHandler.initTranslation()

# Where the list was left, kept until NVDA restarts.
_lastPath = ()
# Length of the date text that names a year, a month and a day.
_KEYS = (4, 7, 10)


def _syncDevices():
	"""(name, address, users) of the Xiaomi scales that have users."""
	return [
		(d["name"], d["address"], body.users(d))
		for d in store.loadConfig()["devices"]
		if d["profile"] == xiaomi.PROFILE_ID and body.users(d)
	]


def _person(record):
	if record.get("userName"):
		return record["userName"]
	if record.get("user"):
		# Translators: a user of a scale who has no name. {number} is given by the scale.
		return _("User {number}").format(number=record["user"])
	return ""


def _value(record):
	if record.get("kind") == KIND_HEART and record.get("duration"):
		# Translators: detailed heart rate summary in history list.
		return _("Avg {avg} bpm (Min {min}, Max {max}, Time {duration})").format(
			avg=record.get("avg") or record["value"],
			min=record.get("min", "-"),
			max=record.get("max", "-"),
			duration=record.get("duration", "-"),
		)
	return formatReading(record["value"], record["unit"])


def _periodLabel(key):
	try:
		if len(key) == 7:
			return time.strftime("%B %Y", time.strptime(key, "%Y-%m"))
		if len(key) == 10:
			day = time.strptime(key, "%Y-%m-%d")
			return f"{day.tm_mday} {time.strftime('%B %Y', day)}"
	except ValueError:
		pass
	return key


def _summary(records):
	"""One line about a period: the count, then each person or device."""
	# Translators: the number of records of a period.
	parts = [_("Records: {count}").format(count=len(records))]
	groups = {}
	for r in records:
		key = (_person(r) or r.get("device", ""), r.get("kind"), r.get("unit"))
		try:
			groups.setdefault(key, []).append(float(r["value"]))
		except (ValueError, KeyError):
			pass
	for (name, kind, unit), values in groups.items():
		if kind in (KIND_BODY, KIND_HEART):
			average = formatReading(sum(values) / len(values), unit)
			if len(values) > 1:
				# Translators: an average in the history. {value} is a weight or a heart rate.
				average = _("average {value}").format(value=average)
			parts.append(f"{name}: {average}")
		elif kind == KIND_THERMOMETER:
			# Translators: the highest temperature of a period.
			parts.append(_("{name}: highest {value}").format(name=name, value=formatReading(max(values), unit)))
		elif kind == KIND_KITCHEN:
			# Translators: the number of weighings of one kitchen scale in a period.
			parts.append(_("{name}: {count} weighings").format(name=name, count=len(values)))
	return ", ".join(parts)


def _recordText(record):
	parts = [_value(record), _person(record)]
	if record.get("bodyFat"):
		# Translators: body fat of a record in the history list.
		parts.append(_("body fat {value} %").format(value=record["bodyFat"]))
	parts += [record.get("note", ""), record.get("device", "")]
	return ", ".join(filter(None, parts))


class HistoryDialog(dialogs._Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("History"))
		self._path = _lastPath
		self._keys = []  # per row: the period, or the index in the file
		self._syncing = False
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self._filterChoices = ("all", "scale", KIND_HEART)
		self.filterChoice = helper.addLabeledControl(
			# Translators: filter choice in the history dialog.
			_("&Show:"),
			wx.Choice,
			choices=[
				# Translators: filter option showing all history records.
				_("All records"),
				# Translators: filter option showing only scale records.
				_("Scales only"),
				# Translators: filter option showing only heart rate records.
				_("Heart rate only"),
			],
		)
		self.filterChoice.SetSelection(0)
		self.filterChoice.Bind(wx.EVT_CHOICE, lambda evt: self._fill(focus=False))
		# Translators: label of the choice of whose records are shown.
		pair = guiHelper.LabeledControlHelper(self, _("&User:"), wx.Choice, choices=[])
		helper.addItem(pair.sizer)
		self.userChoice = pair.control
		self._userWindows = [item.GetWindow() for item in pair.sizer.GetChildren() if item.IsWindow()]
		self.userChoice.Bind(wx.EVT_CHOICE, lambda evt: self._fill(focus=False))
		self._fillUsers()
		self.list = dialogs.makeList(
			self, helper,
			# Translators: label of the history list.
			_("&Records, newest first:"),
			(
				# Translators: a column of the history list.
				(_("Year"), 170),
				# Translators: a column of the history list.
				(_("Summary"), 610),
			),
			(800, 320),
		)
		self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda evt: self._open())
		self.list.Bind(wx.EVT_KEY_DOWN, self._onKey)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that returns to the level above.
		self.back = buttons.addButton(self, label=_("&Back"))
		self.back.Bind(wx.EVT_BUTTON, lambda evt: self._goUp())
		# Translators: a button that changes the note of a record.
		self.edit = buttons.addButton(self, label=_("&Edit note..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that shows all values of a history record.
		self.details = buttons.addButton(self, label=_("Deta&ils..."))
		self.details.Bind(wx.EVT_BUTTON, lambda evt: self._showDetails())
		# Translators: a button that deletes a history record.
		self.delete = buttons.addButton(self, label=_("&Delete"))
		self.delete.Bind(wx.EVT_BUTTON, self._onDelete)
		# Translators: a button that opens the folder of the history file.
		self.folder = buttons.addButton(self, label=_("&Open folder"))
		self.folder.Bind(wx.EVT_BUTTON, self._onFolder)
		# Translators: a button that gets the weighings from the Xiaomi account.
		self.sync = buttons.addButton(self, label=_("S&ync from Xiaomi"))
		self.sync.Bind(wx.EVT_BUTTON, self._onSync)
		if not _syncDevices():
			self.sync.Hide()
			self.sync.Disable()
		helper.addItem(buttons)
		self._finish(helper)
		self._fill()
		self.list.SetFocus()

	def _fillUsers(self):
		"""The choice is shown only when two or more people have records."""
		current = self.userChoice.GetStringSelection()
		people = sorted({_person(r) for r in store.loadHistory()} - {""})
		# Translators: show the records of every user.
		self.userChoice.Set([_("All users")] + people)
		if not self.userChoice.SetStringSelection(current):
			self.userChoice.SetSelection(0)
		for window in self._userWindows:
			window.Show(len(people) > 1)
			window.Enable(len(people) > 1)

	def _filtered(self):
		"""[(index in the file, record)] of the chosen type and user."""
		mode = self._filterChoices[max(0, self.filterChoice.GetSelection())]
		person = self.userChoice.GetStringSelection() if self.userChoice.GetSelection() > 0 else None
		return [
			(i, r) for i, r in enumerate(store.loadHistory())
			if (mode == "all"
				or (mode == KIND_HEART and r.get("kind") == KIND_HEART)
				or (mode == "scale" and r.get("kind") in (KIND_BODY, KIND_KITCHEN, "", None)))
			and (person is None or _person(r) == person)
		]

	def _fill(self, select=None, focus=True):
		"""Show the current level. select is the key of the row to stand on, or a row number."""
		global _lastPath
		records = self._filtered()
		# Leave levels that have no record any more.
		while self._path and not any(r["date"].startswith(self._path[-1]) for _i, r in records):
			select, self._path = self._path[-1], self._path[:-1]
		_lastPath = self._path
		depth = len(self._path)
		if depth:
			records = [(i, r) for i, r in records if r["date"].startswith(self._path[-1])]
		if depth < len(_KEYS):
			periods = {}
			for _i, r in records:
				periods.setdefault(r["date"][:_KEYS[depth]], []).append(r)
			self._keys = sorted(periods, reverse=True)
			rows = [(_periodLabel(key), _summary(periods[key])) for key in self._keys]
		else:
			records.sort(key=lambda item: item[1]["time"], reverse=True)
			self._keys = [i for i, _r in records]
			rows = [(r["time"], _recordText(r)) for _i, r in records]
		column = self.list.GetColumn(0)
		column.SetText((
			# Translators: a column of the history list.
			_("Year"),
			# Translators: a column of the history list.
			_("Month"),
			# Translators: a column of the history list.
			_("Day"),
			# Translators: a column of the history list.
			_("Time"),
		)[depth])
		self.list.SetColumn(0, column)
		atRecords = depth == len(_KEYS) and bool(rows)
		focused = wx.Window.FindFocus()
		# An emptied list that keeps the focus is spoken as "unknown", so leave it first.
		if not rows and focused is self.list:
			self.folder.SetFocus()
		for button, shown in ((self.back, depth > 0), (self.edit, atRecords),
				(self.details, atRecords), (self.delete, atRecords)):
			if not shown and focused is button:
				(self.list if rows else self.folder).SetFocus()
			button.Show(shown)
			button.Enable(shown)
		index = self._keys.index(select) if select in self._keys else select if isinstance(select, int) else 0
		dialogs.fillList(self.list, rows, index)
		self.Layout()
		if focus and rows:
			self.list.SetFocus()

	def _key(self):
		row = self.list.GetFirstSelected()
		return self._keys[row] if 0 <= row < len(self._keys) else None

	def _open(self):
		key = self._key()
		if key is None:
			return
		if len(self._path) == len(_KEYS):
			self._showDetails()
			return
		self._path += (key,)
		self._fill()
		# Translators: spoken after opening a period of the history.
		ui.message(_("Opened {period}. Items: {count}").format(period=_periodLabel(key), count=len(self._keys)))

	def _goUp(self):
		if not self._path:
			return
		cameFrom, self._path = self._path[-1], self._path[:-1]
		self._fill(cameFrom)
		# Translators: spoken after returning to the level above.
		ui.message(_("Back from {item}. Items: {count}").format(item=_periodLabel(cameFrom), count=len(self._keys)))

	def _onKey(self, evt):
		key = evt.GetKeyCode()
		modifiers = evt.GetModifiers()
		if modifiers == wx.MOD_NONE and key == wx.WXK_BACK:
			self._goUp()
		elif modifiers == wx.MOD_NONE and key in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE):
			self._onDelete(None)
		elif modifiers == wx.MOD_NONE and key == wx.WXK_F5 and self.sync.IsEnabled():
			self._onSync(None)
		elif modifiers == wx.MOD_CONTROL and key == ord("C"):
			row = self.list.GetFirstSelected()
			if row >= 0 and api.copyToClip(
					f"{self.list.GetItemText(row, 0)}, {self.list.GetItemText(row, 1)}"):
				# Translators: spoken after a row of the history was copied.
				ui.message(_("Copied."))
		else:
			evt.Skip()

	def _selected(self):
		"""Return (row in the list, index in the file, record) at the record level, or None."""
		if len(self._path) != len(_KEYS):
			return None
		index = self._key()
		rows = store.loadHistory()
		if index is None or index >= len(rows):
			return None
		return self.list.GetFirstSelected(), index, rows[index]

	def _showDetails(self):
		selected = self._selected()
		if selected is None:
			return
		with dialogs.DetailsDialog(self, selected[2]) as dialog:
			dialog.ShowModal()

	def _onEdit(self, evt):
		selected = self._selected()
		if selected is None:
			return
		row, index, record = selected
		with dialogs.NoteDialog(self, _value(record), record["note"]) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			note = dialog.note
		try:
			store.setNote(index, note)
			store.addNote(note)
		except OSError:
			self._saveError()
		self._fill(row)

	def _onDelete(self, evt):
		selected = self._selected()
		if selected is None:
			return
		row, index, _record = selected
		# Translators: asked before deleting a history record.
		if gui.messageBox(_("Delete this record?"), _("History"), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		rows = store.loadHistory()
		if index < len(rows):
			workoutFile = rows[index].get("workoutFile", "")
			del rows[index]
			try:
				store.saveHistory(rows)
				if workoutFile:
					store.deleteWorkoutLog(workoutFile)
			except OSError:
				self._saveError()
		self._fillUsers()
		self._fill(row)

	def _saveError(self):
		# Translators: an error when the history file cannot be written.
		gui.messageBox(_("Could not save. Close the history file if it is open in another program."),
			_("History"), wx.OK | wx.ICON_ERROR, self)

	def _onFolder(self, evt):
		os.makedirs(store.DATA_DIR, exist_ok=True)
		os.startfile(store.DATA_DIR)

	def _onSync(self, evt):
		if self._syncing:
			return
		account = xiaomi_cloud.load_account(store.ACCOUNT_PATH)
		if account is None:
			# Translators: shown when syncing without a saved Xiaomi sign-in.
			self._syncFailed(_("Sign in first: in the settings, Add Xiaomi scale, then Get scales from the account."))
			return
		self._syncing = True
		(self.list if self._keys else self.folder).SetFocus()
		self.sync.Disable()
		# Translators: spoken while the weighings are fetched.
		ui.message(_("Connecting to Xiaomi."))
		threading.Thread(
			target=self._fetchCloud, args=(account, _syncDevices()),
			name="BluetoothScaleReaderSync", daemon=True).start()

	def _fetchCloud(self, account, devices):
		try:
			records = xiaomi_history.fetch(xiaomi_cloud.Session(*account), devices)
		except xiaomi_cloud.CloudError as e:
			wx.CallAfter(self._syncFailed, str(e))
		except Exception as e:
			# The text of the error can hold sign-in data.
			log.error("bluetoothScaleReader: sync failed: %s" % type(e).__name__)
			# Translators: an error when the Xiaomi server cannot be used.
			wx.CallAfter(self._syncFailed, _("Could not connect to Xiaomi."))
		else:
			wx.CallAfter(self._onSynced, records)

	def _syncEnded(self):
		self._syncing = False
		self.sync.Enable()

	def _syncFailed(self, message):
		if not self:
			return
		self._syncEnded()
		gui.messageBox(message, self.GetTitle(), wx.OK | wx.ICON_ERROR, self)

	def _onSynced(self, records):
		if not self:
			return
		self._syncEnded()
		rows, added, updated = xiaomi_history.merge(store.loadHistory(), records)
		if added or updated:
			try:
				store.saveHistory(rows)
			except OSError:
				self._saveError()
				return
			self._fillUsers()
			self._fill(self._key(), focus=False)
		# Translators: spoken after syncing. {added} and {updated} are numbers of records.
		ui.message(_("Sync finished. Added: {added}. Updated: {updated}.").format(added=added, updated=updated))
@@@ END
