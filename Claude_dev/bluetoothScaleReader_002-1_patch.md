@@@ PATCH 1/49 | globalPlugins/bluetoothScaleReader/profiles.py | Distance meter kind
@@@ OLD
KIND_THERMOMETER = "thermometer"
@@@ NEW
KIND_THERMOMETER = "thermometer"
KIND_DISTANCE = "distance"
@@@ END

@@@ PATCH 2/49 | globalPlugins/bluetoothScaleReader/custom.py | Import the new kinds
@@@ OLD
from .profiles import KIND_BODY, KIND_KITCHEN, KIND_THERMOMETER, Reading
@@@ NEW
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER, Reading
@@@ END

@@@ PATCH 3/49 | globalPlugins/bluetoothScaleReader/custom.py | Kind follows the unit
@@@ OLD
ORDERS = ("little", "big")
UNITS = ("g", "kg", "lb", "C", "bpm", "mm")
@@@ NEW
ORDERS = ("little", "big")
_KINDS = {
	"g": KIND_KITCHEN, "kg": KIND_BODY, "lb": KIND_BODY,
	"C": KIND_THERMOMETER, "bpm": KIND_HEART, "mm": KIND_DISTANCE,
}
UNITS = tuple(_KINDS)
@@@ END

@@@ PATCH 4/49 | globalPlugins/bluetoothScaleReader/custom.py | Use the unit table
@@@ OLD
		self.kind = KIND_THERMOMETER if unit == "C" else KIND_BODY if unit in ("kg", "lb") else KIND_KITCHEN
@@@ NEW
		self.kind = _KINDS[unit]
@@@ END

@@@ PATCH 5/49 | globalPlugins/bluetoothScaleReader/custom.py | No heart rate of zero
@@@ OLD
			stable = stable and value >= 2
@@@ NEW
			stable = stable and value >= 2
		elif self.kind == KIND_HEART:
			stable = stable and value > 0
@@@ END

@@@ PATCH 6/49 | globalPlugins/bluetoothScaleReader/session.py | Remove the own GATT imports
@@@ OLD
import asyncio
import threading

from bleak import BleakClient
from logHandler import log

from . import
@@@ NEW
from . import
@@@ END

@@@ PATCH 7/49 | globalPlugins/bluetoothScaleReader/session.py | Import HeartRateProfile
@@@ OLD
from .profiles import KIND_BODY, KIND_HEART, KIND_THERMOMETER, PROFILES
@@@ NEW
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, KIND_THERMOMETER, PROFILES, HeartRateProfile
@@@ END

@@@ PATCH 8/49 | globalPlugins/bluetoothScaleReader/session.py | Drop the GATT state
@@@ OLD
		self._gattStopEvent = None
		self._gattFuture = None
		self._connecting = False
		self._timer = None
@@@ NEW
		self._timer = None
@@@ END

@@@ PATCH 9/49 | globalPlugins/bluetoothScaleReader/session.py | One connection class for every device
@@@ OLD
		self._listener.stop()
		self._closeGatt()
		if self._connection is not None:
			self._connection.close()
			self._connection = None
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)

	def _closeGatt(self):
		stopEv, self._gattStopEvent = self._gattStopEvent, None
		loop, self._gattFuture = self._gattFuture, None
		self._connecting = False
		if stopEv is not None and loop is not None:
			try:
				loop.call_soon_threadsafe(stopEv.set)
			except Exception:
				pass

	def _connectHeartRate(self, address):
		if self._connecting or self._gattFuture is not None or self._timer is None:
			return
		self._connecting = True
		threading.Thread(
			target=self._gattWorker,
			args=(address,),
			name="BluetoothScaleReaderGATT",
			daemon=True,
		).start()

	def _gattWorker(self, address):
		loop = asyncio.new_event_loop()
		asyncio.set_event_loop(loop)
		stopEv = asyncio.Event()
		self._gattStopEvent = stopEv
		self._gattFuture = loop
		try:
			loop.run_until_complete(self._runHeartRateClient(address, stopEv))
		finally:
			try:
				loop.close()
			except Exception:
				pass
			wx.CallAfter(self._onGattClosed)

	async def _runHeartRateClient(self, address, stopEv):
		from bleak import BleakScanner
		try:
			device = await BleakScanner.find_device_by_address(address, timeout=10.0)
			if device is None:
				return
			async with BleakClient(device, timeout=15.0) as client:
				self._connecting = False
				wx.CallAfter(ui.message, _("Connected."))
				await client.start_notify(self._profile.CHAR_UUID, self._onGattNotify)
				await stopEv.wait()
				try:
					await client.stop_notify(self._profile.CHAR_UUID)
				except Exception:
					pass
		except asyncio.CancelledError:
			pass
		except Exception:
			log.error("bluetoothScaleReader: GATT connection failed", exc_info=True)

	def _onGattClosed(self):
		self._connecting = False
		self._gattFuture = None
		self._gattStopEvent = None

	def _onGattNotify(self, sender, data):
		wx.CallAfter(self._handleHeartRateData, bytes(data))

	def _handleHeartRateData(self, data):
		if self._timer is None:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decodeCharacteristic(data)
		if reading is None:
			return
		self._processContinuousReading(reading, now)
@@@ NEW
		self._listener.stop()
		if self._connection is not None:
			self._connection.close()
			self._connection = None
		if self._profile.kind != KIND_BODY:
			tones.beep(440, 80)
		if message:
			ui.message(message)
		self._view.onEnded(message)

	def _connect(self, target, characteristic, callback, onConnected=None):
		"""Keep one connection; open a new one when the last one ended."""
		if self._timer is not None and (self._connection is None or self._connection.finished):
			self._connection = gatt.NotifyConnection(target, characteristic, callback, onConnected)

	def _onConnected(self):
		# Translators: spoken when a heart rate monitor is connected.
		ui.message(_("Connected."))

	def _handleHeartRateData(self, data):
		if self._timer is None:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decodeCharacteristic(data)
		if reading is None:
			return
		self._processContinuousReading(reading, now)
@@@ END

@@@ PATCH 10/49 | globalPlugins/bluetoothScaleReader/session.py | Only the standard profile takes any heart rate address
@@@ OLD
		if self._profile.kind == KIND_HEART:
			reading
@@@ NEW
		if isinstance(self._profile, HeartRateProfile):
			reading
@@@ END

@@@ PATCH 11/49 | globalPlugins/bluetoothScaleReader/session.py | Connect the monitor through gatt
@@@ OLD
			self._connectHeartRate(address)
@@@ NEW
			self._connect(
				bleDevice or address, self._profile.CHAR_UUID, self._handleHeartRateData, self._onConnected)
@@@ END

@@@ PATCH 12/49 | globalPlugins/bluetoothScaleReader/session.py | Imported devices use the same helper
@@@ OLD
			if self._connection is None or self._connection.finished:
				self._connection = gatt.NotifyConnection(
					bleDevice or address, self._profile.characteristic, self._onNotify)
@@@ NEW
			self._connect(bleDevice or address, self._profile.characteristic, self._onNotify)
@@@ END

@@@ PATCH 13/49 | globalPlugins/bluetoothScaleReader/session.py | Speak small changes of a single temperature
@@@ OLD
		spoken = self._spokenProbes
@@@ NEW
		spoken = self._spokenProbes
		# A body thermometer differs by tenths; two food probes would chatter at that step.
		step = 1 if len(reading.probes) > 1 else 0.05
@@@ END

@@@ PATCH 14/49 | globalPlugins/bluetoothScaleReader/session.py | Use the step
@@@ OLD
new is not None and abs(new - old) >= 1)
@@@ NEW
new is not None and abs(new - old) >= step)
@@@ END

@@@ PATCH 15/49 | globalPlugins/bluetoothScaleReader/session.py | No probe number for a single value
@@@ OLD
				# Translators: spoken when a probe reaches the target temperature.
				messages.append(_("Probe {number} reached the target.").format(number=number))
@@@ NEW
				if len(reading.probes) == 1:
					# Translators: spoken when the value reaches the target.
					messages.append(_("Target reached."))
				else:
					# Translators: spoken when a probe reaches the target temperature.
					messages.append(_("Probe {number} reached the target.").format(number=number))
@@@ END

@@@ PATCH 16/49 | globalPlugins/bluetoothScaleReader/session.py | Single temperature without probe name
@@@ OLD
	if reading.unit != "C":
		return
@@@ NEW
	if reading.unit != "C" or len(reading.probes) == 1:
		return
@@@ END

@@@ PATCH 17/49 | globalPlugins/bluetoothScaleReader/session.py | Wording for any device
@@@ OLD
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
			return
		formatter
@@@ NEW
			# Translators: spoken when nothing has been read yet.
			ui.message(_("No reading yet."))
			return
		formatter
@@@ END

@@@ PATCH 18/49 | globalPlugins/bluetoothScaleReader/session.py | Stop messages name the right device
@@@ OLD
			if now - self._lastSeen > limit:
				if self._everSeen and self._profile.kind == KIND_THERMOMETER:
					# Translators: spoken when the thermometer stops sending.
					self.stop(_("Thermometer is off. Reading stopped."))
				elif self._everSeen:
					# Translators: spoken when the scale was switched off and reading ends.
					self.stop(_("Scale is off. Reading stopped."))
				else:
					# Translators: spoken when nothing was received from the scale.
					self.stop(_("No signal from the scale. Stopped."))
@@@ NEW
			if now - self._lastSeen > limit:
				self.stop(self._stoppedMessage())
@@@ END

@@@ PATCH 19/49 | globalPlugins/bluetoothScaleReader/session.py | Message per kind
@@@ OLD
	def _tick(self):
		if
@@@ NEW
	def _stoppedMessage(self):
		if not self._everSeen:
			# Translators: spoken when nothing was received from the device.
			return _("No signal from the device. Stopped.")
		kind = self._profile.kind
		if kind == KIND_THERMOMETER:
			# Translators: spoken when the thermometer stops sending.
			return _("Thermometer is off. Reading stopped.")
		if kind == KIND_HEART:
			# Translators: spoken when the heart rate monitor stops sending.
			return _("Heart rate monitor stopped sending. Reading stopped.")
		if kind == KIND_DISTANCE:
			# Translators: spoken when the distance meter stops sending.
			return _("Distance meter is off. Reading stopped.")
		# Translators: spoken when the scale was switched off and reading ends.
		return _("Scale is off. Reading stopped.")

	def _tick(self):
		if
@@@ END

@@@ PATCH 20/49 | globalPlugins/bluetoothScaleReader/gatt.py | Callback after connecting
@@@ OLD
	def __init__(self, target, characteristic, callback):
		self._target
@@@ NEW
	def __init__(self, target, characteristic, callback, onConnected=None):
		self._onConnected = onConnected
		self._target
@@@ END

@@@ PATCH 21/49 | globalPlugins/bluetoothScaleReader/gatt.py | Report the connection
@@@ OLD
			await client.start_notify(self._characteristic, onData)
@@@ NEW
			await client.start_notify(self._characteristic, onData)
			if self._onConnected is not None:
				wx.CallAfter(self._deliverConnected)
@@@ END

@@@ PATCH 22/49 | globalPlugins/bluetoothScaleReader/gatt.py | Deliver only while open
@@@ OLD
	def _deliver(self, data):
@@@ NEW
	def _deliverConnected(self):
		if not self._closing.is_set():
			self._onConnected()

	def _deliver(self, data):
@@@ END

@@@ PATCH 23/49 | globalPlugins/bluetoothScaleReader/dialogs.py | Import distance kind
@@@ OLD
from .profiles import KIND_BODY, KIND_HEART, identify
@@@ NEW
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, identify
@@@ END

@@@ PATCH 24/49 | globalPlugins/bluetoothScaleReader/dialogs.py | Kind labels
@@@ OLD
		# Translators: a type of sensor.
		return _("meat thermometer")
@@@ NEW
		# Translators: a type of sensor.
		return _("thermometer")
	if kind == KIND_DISTANCE:
		# Translators: a type of sensor.
		return _("distance meter")
@@@ END

@@@ PATCH 25/49 | globalPlugins/bluetoothScaleReader/dialogs.py | Scales filter lists scales only
@@@ OLD
or (mode == "scale" and r.get("kind") != KIND_HEART)
@@@ NEW
or (mode == "scale" and r.get("kind") in (KIND_BODY, "kitchen", "", None))
@@@ END

@@@ PATCH 26/49 | globalPlugins/bluetoothScaleReader/dialogs.py | History title for every kind
@@@ OLD
		# Translators: asked before deleting a history record.
		if gui.messageBox(_("Delete this record?"), _("Weight history"), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
@@@ NEW
		# Translators: asked before deleting a history record.
		if gui.messageBox(_("Delete this record?"), _("History"), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
@@@ END

@@@ PATCH 27/49 | globalPlugins/bluetoothScaleReader/dialogs.py | History title in the save error
@@@ OLD
		gui.messageBox(_("Could not save. Close the history file if it is open in another program."),
			_("Weight history"),
@@@ NEW
		gui.messageBox(_("Could not save. Close the history file if it is open in another program."),
			_("History"),
@@@ END

@@@ PATCH 28/49 | globalPlugins/bluetoothScaleReader/__init__.py | Stay when the window cannot close yet
@@@ OLD
			self._closeWindow()
			if device is None:
				return
@@@ NEW
			self._closeWindow()
			# The window stays while it asks about saving.
			if device is None or self._window is not None:
				return
@@@ END

@@@ PATCH 29/49 | globalPlugins/bluetoothScaleReader/__init__.py | No question while the add-on is unloading
@@@ OLD
		self._cancelPress()
		self._closeWindow()
@@@ NEW
		self._cancelPress()
		if self._window is not None:
			self._window.shutdown()
@@@ END

@@@ PATCH 30/49 | globalPlugins/bluetoothScaleReader/__init__.py | Wording for any device
@@@ OLD
			# Translators: spoken when no weight has been read yet.
			ui.message(_("No weight yet."))
@@@ NEW
			# Translators: spoken when nothing has been read yet.
			ui.message(_("No reading yet."))
@@@ END

@@@ PATCH 31/49 | globalPlugins/bluetoothScaleReader/importDialog.py | Count only filled fields
@@@ OLD
count=len(values), total=len(self._controls)))
@@@ NEW
count=sum(map(bool, values.values())), total=len(self._controls)))
@@@ END

@@@ PATCH 32/49 | globalPlugins/bluetoothScaleReader/diagnosticsDialog.py | Mnemonic of show all
@@@ OLD
_("My device is missing: show a&ll")
@@@ NEW
_("My device is missing: s&how all")
@@@ END

@@@ PATCH 33/49 | globalPlugins/bluetoothScaleReader/store.py | Find records by content
@@@ OLD
def updateRecord(index, **fields):
@@@ NEW
def setNoteOf(record, note):
	"""Set the note of this record wherever it is now. Return False when it was deleted."""
	rows = loadHistory()
	keys = ("date", "time", "device", "value")
	for row in reversed(rows):
		if all(row[k] == record[k] for k in keys):
			row["note"] = note
			saveHistory(rows)
			return True
	return False


def removeWorkout(filename):
	"""Delete the record of this workout log, and the log."""
	saveHistory([row for row in loadHistory() if row.get("workoutFile") != filename])
	deleteWorkoutLog(filename)


def updateRecord(index, **fields):
@@@ END

@@@ PATCH 34/49 | globalPlugins/bluetoothScaleReader/window.py | Import distance kind
@@@ OLD
from .profiles import KIND_BODY, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER
@@@ NEW
from .profiles import KIND_BODY, KIND_DISTANCE, KIND_HEART, KIND_KITCHEN, KIND_THERMOMETER
@@@ END

@@@ PATCH 35/49 | globalPlugins/bluetoothScaleReader/window.py | New window state
@@@ OLD
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._closing = False
@@@ NEW
		self._distance = self._kind == KIND_DISTANCE
		self._record = None
		self._samples = []
		self._savedSamples = 0
		self._savedWorkout = ""
		self._prompting = False
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._closing = False
@@@ END

@@@ PATCH 36/49 | globalPlugins/bluetoothScaleReader/window.py | Timer mnemonic
@@@ OLD
_("Workout &timer in minutes (empty for none):")
@@@ NEW
_("Workout ti&mer in minutes (empty for none):")
@@@ END

@@@ PATCH 37/49 | globalPlugins/bluetoothScaleReader/window.py | Auto stop mnemonic
@@@ OLD
_("Automatically &stop reading when workout timer finishes")
@@@ NEW
_("Automatically stop reading when workout timer &finishes")
@@@ END

@@@ PATCH 38/49 | globalPlugins/bluetoothScaleReader/window.py | Target label of a distance meter
@@@ OLD
				_("&Target temperature in Celsius (empty for none):")
				if self._thermometer else
@@@ NEW
				_("&Target temperature in Celsius (empty for none):")
				if self._thermometer else
				# Translators: label of the target distance field.
				_("&Target distance in millimeters (empty for none):")
				if self._distance else
@@@ END

@@@ PATCH 39/49 | globalPlugins/bluetoothScaleReader/window.py | Speech label of a distance meter
@@@ OLD
				_("&Speak the temperature:")
				if self._thermometer else
@@@ NEW
				_("&Speak the temperature:")
				if self._thermometer else
				# Translators: label of the choice of how the distance is spoken.
				_("&Speak the distance:")
				if self._distance else
@@@ END

@@@ PATCH 40/49 | globalPlugins/bluetoothScaleReader/window.py | Stop mnemonic
@@@ OLD
_("S&top")
@@@ NEW
_("Sto&p")
@@@ END

@@@ PATCH 41/49 | globalPlugins/bluetoothScaleReader/window.py | Reset state on a new session
@@@ OLD
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._sessionSaved = False
@@@ NEW
		self._record = None
		self._samples = []
		self._savedSamples = 0
		self._savedWorkout = ""
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
@@@ END

@@@ PATCH 42/49 | globalPlugins/bluetoothScaleReader/window.py | Waiting text of a distance meter
@@@ OLD
			_("Waiting for the thermometer")
			if self._thermometer else
@@@ NEW
			_("Waiting for the thermometer")
			if self._thermometer else
			# Translators: shown before the first distance arrives.
			_("Waiting for the distance meter")
			if self._distance else
@@@ END

@@@ PATCH 43/49 | globalPlugins/bluetoothScaleReader/window.py | Remember the weighed record
@@@ OLD
		self._recordIndex = index
@@@ NEW
		self._record = store.loadHistory()[index]
@@@ END

@@@ PATCH 44/49 | globalPlugins/bluetoothScaleReader/window.py | Ask when anything is unsaved
@@@ OLD
		if self._heart and self._samples and not self._sessionSaved and not self._closing and not self.IsBeingDeleted():
			wx.CallAfter(self._promptSaveHeartSession)
@@@ NEW
		if self._hasUnsaved() and not self._closing and not self.IsBeingDeleted():
			wx.CallAfter(self._promptSaveHeartSession)

	def _hasUnsaved(self):
		return self._heart and len(self._samples) > self._savedSamples
@@@ END

@@@ PATCH 45/49 | globalPlugins/bluetoothScaleReader/window.py | One prompt at a time
@@@ OLD
		if not self or self.IsBeingDeleted() or self._sessionSaved or not self._samples:
			return
@@@ NEW
		if not self or self.IsBeingDeleted() or self._prompting or not self._hasUnsaved():
			return
		self._prompting = True
		try:
			self._askSaveHeartSession()
		finally:
			self._prompting = False

	def _askSaveHeartSession(self):
@@@ END

@@@ PATCH 46/49 | globalPlugins/bluetoothScaleReader/window.py | Replace the earlier save of this session
@@@ OLD
			store.addRecord(self.device, reading, note, extra=extra)
			store.addNote(note)
@@@ NEW
			if self._savedWorkout:
				store.removeWorkout(self._savedWorkout)
			store.addRecord(self.device, reading, note, extra=extra)
			self._savedWorkout = workoutFile
			self._savedSamples = len(self._samples)
			store.addNote(note)
@@@ END

@@@ PATCH 47/49 | globalPlugins/bluetoothScaleReader/window.py | Drop the saved flag
@@@ OLD
		self._sessionSaved = True
		self.note.Set
@@@ NEW
		self.note.Set
@@@ END

@@@ PATCH 48/49 | globalPlugins/bluetoothScaleReader/window.py | Save the note on the right record
@@@ OLD
		if reading is None or (self._body and self._recordIndex is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable weight to save."))
			return
		try:
			if self._body:
				store.setNote(self._recordIndex, note)
			else:
@@@ NEW
		if reading is None or (self._body and self._record is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable value to save."))
			return
		try:
			if self._body:
				if not store.setNoteOf(self._record, note):
					# Translators: spoken when the record of this weighing no longer exists.
					ui.message(_("This record was deleted from the history."))
					return
			else:
@@@ END

@@@ PATCH 49/49 | globalPlugins/bluetoothScaleReader/window.py | Do not destroy while asking; save on unload
@@@ OLD
	def _onClose(self, evt):
		if self._heart and self._samples and not self._sessionSaved and not self._closing:
			self._closing = True
			self.stopReading()
			self._promptSaveHeartSession()
			self._onClosed(self)
			self.Destroy()
			return
		self._closing = True
		self.stopReading()
		self._onClosed(self)
		self.Destroy()
@@@ NEW
	def _onClose(self, evt):
		if self._prompting:
			if evt.CanVeto():
				evt.Veto()
			# Translators: spoken when the window cannot close because a question is open.
			ui.message(_("Answer the question about saving first."))
			return
		self._closing = True
		self.stopReading()
		self._promptSaveHeartSession()
		self._onClosed(self)
		self.Destroy()

	def shutdown(self):
		"""Close without questions while the add-on unloads; an unsaved session is kept."""
		self._closing = True
		self.stopReading()
		if self._hasUnsaved():
			self._saveHeartSession(time.strftime("%Y-%m-%d %H:%M:%S"))
		self._onClosed(self)
		self.Destroy()
@@@ END

