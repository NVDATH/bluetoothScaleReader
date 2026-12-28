# Bluetooth Scale Reader patch 9: fix HistoryDialog TypeError, save button & close prompt, remove debug logs, add workout timer & interval alerts, and align speech cadence to elapsed time

Files to open before applying: session.py, window.py

@@@ PATCH 1/5 | globalPlugins/bluetoothScaleReader/session.py | Cast value to float in formatReading, remove debug logs, and allow view.shouldSpeakTick(elapsed) for aligned speech timing
@@@ OLD
def formatReading(value, unit):
	if unit == "bpm":
		# Translators: heart rate in beats per minute.
		return _("{value} bpm").format(value=int(round(value)))
	units = {
		# Translators: a unit of weight.
		"kg": _("kilograms"),
		# Translators: a unit of weight.
		"lb": _("pounds"),
		# Translators: a Chinese unit of weight.
		"jin": _("jin"),
		# Translators: a unit of weight.
		"g": _("grams"),
	}
	return f"{float(value):.2f} {units.get(unit, unit)}"
@@@ NEW
def formatReading(value, unit):
	if unit == "bpm":
		# Translators: heart rate in beats per minute.
		return _("{value} bpm").format(value=int(round(float(value))))
	units = {
		# Translators: a unit of weight.
		"kg": _("kilograms"),
		# Translators: a unit of weight.
		"lb": _("pounds"),
		# Translators: a Chinese unit of weight.
		"jin": _("jin"),
		# Translators: a unit of weight.
		"g": _("grams"),
	}
	return f"{float(value):.2f} {units.get(unit, unit)}"
@@@ END

@@@ PATCH 2/5 | globalPlugins/bluetoothScaleReader/session.py | Remove debug info logs from _connectHeartRate and _runHeartRateClient
@@@ OLD
	def _connectHeartRate(self, address):
		if self._connecting or self._gattFuture is not None or self._timer is None:
			return
		self._connecting = True
		log.info(f"bluetoothScaleReader: starting GATT connection to {address}")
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
				log.warning(f"bluetoothScaleReader: device {address} not found by BleakScanner")
				return
			log.info(f"bluetoothScaleReader: found {address}, connecting BleakClient...")
			async with BleakClient(device, timeout=15.0) as client:
				self._connecting = False
				log.info(f"bluetoothScaleReader: connected to {address}, subscribing to {self._profile.CHAR_UUID}")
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
@@@ NEW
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
@@@ END

@@@ PATCH 3/5 | globalPlugins/bluetoothScaleReader/session.py | Align periodic speech timing to clean multiples of interval (e.g. 5s, 10s, 15s) and call view.onTick(now)
@@@ OLD
			every = int(self.speech) if self.speech.isdigit() else 0
			if every and self.latest and now - self._lastSpoke >= every - 0.5:
				self.speakNow()
		self._timer = wx.CallLater(1000, self._tick)
@@@ NEW
			onTick = getattr(self._view, "onTick", None)
			if callable(onTick):
				onTick(now)
			every = int(self.speech) if self.speech.isdigit() else 0
			if every and self.latest:
				checker = getattr(self._view, "shouldSpeakInterval", None)
				if callable(checker):
					if checker(every, now, self._lastSpoke):
						self.speakNow()
				elif now - self._lastSpoke >= every - 0.5:
					self.speakNow()
		self._timer = wx.CallLater(1000, self._tick)
@@@ END

@@@ PATCH 4/5 | globalPlugins/bluetoothScaleReader/window.py | Add workout duration timer (minutes), interval alert checkbox & minutes, and fix close/save prompt
@@@ OLD
		if self._heart:
			choices = _hrMetricChoices()
			defaultShow = list(_HR_METRIC_KEYS)
			defaultSpeak = ["current"]
			savedShow = options.get("showMetrics", defaultShow)
			savedSpeak = options.get("speakMetrics", defaultSpeak)
			self.showMetricsList = helper.addLabeledControl(
				# Translators: label for CustomCheckListBox choosing metrics shown in status field.
				_("Sh&ow in status field:"),
				gui.nvdaControls.CustomCheckListBox,
				choices=choices,
			)
			self.showMetricsList.CheckedItems = [
				_HR_METRIC_KEYS.index(v) for v in savedShow if v in _HR_METRIC_KEYS
			]
			self.showMetricsList.SetSelection(0)
			self.showMetricsList.Bind(wx.EVT_CHECKLISTBOX, self._onFieldOptionChanged)

			self.speakMetricsList = helper.addLabeledControl(
				# Translators: label for CustomCheckListBox choosing metrics spoken automatically.
				_("Spea&k automatically:"),
				gui.nvdaControls.CustomCheckListBox,
				choices=choices,
			)
			self.speakMetricsList.CheckedItems = [
				_HR_METRIC_KEYS.index(v) for v in savedSpeak if v in _HR_METRIC_KEYS
			]
			self.speakMetricsList.SetSelection(0)
			self.speakMetricsList.Bind(wx.EVT_CHECKLISTBOX, self._onFieldOptionChanged)
		if not self._body:
			# addLabeledControl does not support wx.Gauge.
			# Translators: label of the progress bar toward the target value.
			helper.addItem(wx.StaticText(self, label=_("Progress to target:")))
			self.gauge = helper.addItem(wx.Gauge(self, range=100, size=(380, 20)))
			targetLabel = (
				# Translators: label of the target heart rate field.
				_("&Target heart rate in bpm (empty for none):")
				if self._heart else
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):")
			)
			self.target = helper.addLabeledControl(
				targetLabel, wx.TextCtrl,
				value=options.get("target", ""), style=wx.TE_PROCESS_ENTER)
			choices = [
				# Translators: a choice of how the reading is spoken.
				_("Off"),
				# Translators: a choice of how the reading is spoken.
				_("When it changes"),
			]
			# Translators: a choice of how the reading is spoken.
			choices += [_("Every {seconds} seconds").format(seconds=s) for s in _SPEECH[2:]]
			speechLabel = (
				# Translators: label of the choice of how heart rate is spoken.
				_("&Speak interval:")
				if self._heart else
				# Translators: label of the choice of how the weight is spoken.
				_("&Speak the weight:")
			)
			self.speech = helper.addLabeledControl(speechLabel, wx.Choice, choices=choices)
			defaultSpeech = "5" if self._heart else "change"
			speech = options.get("speech", defaultSpeech)
			self.speech.SetSelection(_SPEECH.index(speech) if speech in _SPEECH else 1)
			self.target.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.target.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
		self.note = helper.addLabeledControl(
			# Translators: label of an editable combo box for the note of a record.
			_("&Note (choose or type):"), wx.ComboBox, choices=store.loadConfig()["notes"], size=(340, -1))
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that saves the reading with the note.
		buttons.addButton(self, label=_("Sa&ve")).Bind(wx.EVT_BUTTON, self._onSave)
		# Translators: a button that speaks the current reading.
		buttons.addButton(self, label=_("Sa&y now")).Bind(wx.EVT_BUTTON, self._onSay)
		if self._kitchen:
			# Translators: a button that counts the weight from what is on the scale now (tare).
			buttons.addButton(self, label=_("Set &zero (tare)")).Bind(wx.EVT_BUTTON, self._onTare)
		# Translators: a button that starts reading again after it stopped.
		self.again = buttons.addButton(self, label=_("&Read again"))
		self.again.Bind(wx.EVT_BUTTON, lambda evt: self.startReading())
		# Translators: a button that closes a dialog.
		close = buttons.addButton(self, id=wx.ID_CLOSE, label=_("C&lose"))
		close.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
@@@ NEW
		if self._heart:
			choices = _hrMetricChoices()
			defaultShow = list(_HR_METRIC_KEYS)
			defaultSpeak = ["current"]
			savedShow = options.get("showMetrics", defaultShow)
			savedSpeak = options.get("speakMetrics", defaultSpeak)
			self.showMetricsList = helper.addLabeledControl(
				# Translators: label for CustomCheckListBox choosing metrics shown in status field.
				_("Sh&ow in status field:"),
				gui.nvdaControls.CustomCheckListBox,
				choices=choices,
			)
			self.showMetricsList.CheckedItems = [
				_HR_METRIC_KEYS.index(v) for v in savedShow if v in _HR_METRIC_KEYS
			]
			self.showMetricsList.SetSelection(0)
			self.showMetricsList.Bind(wx.EVT_CHECKLISTBOX, self._onFieldOptionChanged)

			self.speakMetricsList = helper.addLabeledControl(
				# Translators: label for CustomCheckListBox choosing metrics spoken automatically.
				_("Spea&k automatically:"),
				gui.nvdaControls.CustomCheckListBox,
				choices=choices,
			)
			self.speakMetricsList.CheckedItems = [
				_HR_METRIC_KEYS.index(v) for v in savedSpeak if v in _HR_METRIC_KEYS
			]
			self.speakMetricsList.SetSelection(0)
			self.speakMetricsList.Bind(wx.EVT_CHECKLISTBOX, self._onFieldOptionChanged)

			self.workoutMinutes = helper.addLabeledControl(
				# Translators: target workout duration in minutes (0 or empty for no limit).
				_("Workout &timer in minutes (empty for none):"),
				wx.TextCtrl,
				value=options.get("workoutMinutes", ""),
				style=wx.TE_PROCESS_ENTER,
			)
			self.workoutMinutes.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.workoutMinutes.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)

			self.intervalAlertCheck = helper.addItem(wx.CheckBox(
				# Translators: checkbox to enable periodic beep alerts during workout.
				self, label=_("Alert &every (minutes):")))
			self.intervalAlertCheck.SetValue(bool(options.get("intervalAlertEnabled", False)))
			self.intervalAlertMinutes = helper.addLabeledControl(
				# Translators: interval in minutes between periodic workout alerts.
				_("Alert &interval in minutes:"),
				wx.SpinCtrl,
				min=1, max=120,
				initial=max(1, int(options.get("intervalAlertMinutes", 1) or 1)),
			)
			self.intervalAlertCheck.Bind(wx.EVT_CHECKBOX, self._onIntervalOptionChanged)
			self.intervalAlertMinutes.Bind(wx.EVT_SPINCTRL, lambda evt: self._apply())
			self.intervalAlertMinutes.Bind(wx.EVT_TEXT, lambda evt: self._apply())
			self.intervalAlertMinutes.Enable(self.intervalAlertCheck.GetValue())
		if not self._body:
			# addLabeledControl does not support wx.Gauge.
			# Translators: label of the progress bar toward the target value.
			helper.addItem(wx.StaticText(self, label=_("Progress to target:")))
			self.gauge = helper.addItem(wx.Gauge(self, range=100, size=(380, 20)))
			targetLabel = (
				# Translators: label of the target heart rate field.
				_("&Target heart rate in bpm (empty for none):")
				if self._heart else
				# Translators: label of the target weight field.
				_("&Target in grams (empty for none):")
			)
			self.target = helper.addLabeledControl(
				targetLabel, wx.TextCtrl,
				value=options.get("target", ""), style=wx.TE_PROCESS_ENTER)
			choices = [
				# Translators: a choice of how the reading is spoken.
				_("Off"),
				# Translators: a choice of how the reading is spoken.
				_("When it changes"),
			]
			# Translators: a choice of how the reading is spoken.
			choices += [_("Every {seconds} seconds").format(seconds=s) for s in _SPEECH[2:]]
			speechLabel = (
				# Translators: label of the choice of how heart rate is spoken.
				_("&Speak interval:")
				if self._heart else
				# Translators: label of the choice of how the weight is spoken.
				_("&Speak the weight:")
			)
			self.speech = helper.addLabeledControl(speechLabel, wx.Choice, choices=choices)
			defaultSpeech = "5" if self._heart else "change"
			speech = options.get("speech", defaultSpeech)
			self.speech.SetSelection(_SPEECH.index(speech) if speech in _SPEECH else 1)
			self.target.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.target.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)
			self.speech.Bind(wx.EVT_CHOICE, lambda evt: self._apply())
		self.note = helper.addLabeledControl(
			# Translators: label of an editable combo box for the note of a record.
			_("&Note (choose or type):"), wx.ComboBox, choices=store.loadConfig()["notes"], size=(340, -1))
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that saves the reading with the note.
		buttons.addButton(self, label=_("Sa&ve")).Bind(wx.EVT_BUTTON, self._onSave)
		# Translators: a button that speaks the current reading.
		buttons.addButton(self, label=_("Sa&y now")).Bind(wx.EVT_BUTTON, self._onSay)
		if self._kitchen:
			# Translators: a button that counts the weight from what is on the scale now (tare).
			buttons.addButton(self, label=_("Set &zero (tare)")).Bind(wx.EVT_BUTTON, self._onTare)
		# Translators: a button that stops the active reading session.
		self.stopBtn = buttons.addButton(self, label=_("S&top"))
		self.stopBtn.Bind(wx.EVT_BUTTON, lambda evt: self.stopReading())
		# Translators: a button that starts reading again after it stopped.
		self.again = buttons.addButton(self, label=_("&Read again"))
		self.again.Bind(wx.EVT_BUTTON, lambda evt: self.startReading())
		# Translators: a button that closes a dialog.
		close = buttons.addButton(self, id=wx.ID_CLOSE, label=_("C&lose"))
		close.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
@@@ END

@@@ PATCH 5/5 | globalPlugins/bluetoothScaleReader/window.py | Implement workout timer alerts, interval beep, clean-multiple speech timing, and reliable save prompt on stop/close
@@@ OLD
	def startReading(self):
		if self.session is not None and self.session.active:
			return
		session = Session(self.device, self)
		self.session = session
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._sessionSaved = False
		if not self._body:
			self._apply()
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		waitText = (
			# Translators: shown before the first heart rate arrives.
			_("Waiting for the heart rate monitor")
			if self._heart else
			# Translators: shown before the first weight arrives.
			_("Waiting for the scale")
		)
		self.current.SetValue(waitText)
		if self.again.HasFocus():
			self.current.SetFocus()
		self.again.Disable()

	def stopReading(self):
		if self.session is not None:
			self.session.stop()

	def _onLeaveField(self, evt):
		# Focus also leaves a field while the window is being destroyed.
		if self and not self.IsBeingDeleted():
			self._apply()
		evt.Skip()

	def _checkedMetricKeys(self, checkList):
		return [_HR_METRIC_KEYS[i] for i in checkList.CheckedItems if 0 <= i < len(_HR_METRIC_KEYS)]

	def _onFieldOptionChanged(self, evt):
		self._apply()
		if self._heart and self._lastReading is not None:
			self._show(self._formatHeartDisplay(self._lastReading))
		evt.Skip()

	def _apply(self, announce=False):
		session = self.session
		if session is None:
			return
		tracker = session.tracker
		target = _number(self.target.GetValue())
		if (target, 0.0) != (tracker.target, tracker.tolerance):
			weight = tracker.weight
			tracker.reset()
			tracker.weight = weight
			tracker.target, tracker.tolerance = target, 0.0
		session.speech = _SPEECH[max(0, self.speech.GetSelection())]
		options = {
			"target": self.target.GetValue().strip(),
			"speech": session.speech,
		}
		if self._heart:
			options["showMetrics"] = self._checkedMetricKeys(self.showMetricsList)
			options["speakMetrics"] = self._checkedMetricKeys(self.speakMetricsList)
		if options != self.device.get("options"):
			self.device["options"] = options
			try:
				store.updateDevice(self.device["address"], "options", options)
			except OSError:
				pass
		self._updateGauge()
		if announce:
			if target:
				unit = "bpm" if self._heart else "g"
				# Translators: spoken after setting the target.
				ui.message(_("Target {weight}.").format(weight=formatReading(target, unit)))
			else:
				# Translators: spoken when the target is empty or not a number.
				ui.message(_("No target."))

	def _show(self, text):
		# Unchanged text is not set again, so a braille display does not jump.
		if self.current.GetValue() != text:
			self.current.SetValue(text)

	def _updateGauge(self):
		"""NVDA beeps for the progress bar of the focused window when its value changes."""
		state = self.session.tracker.gauge()
		if state is None:
			self.gauge.SetValue(0)
			return
		value, full = state
		if self.gauge.GetRange() != full:
			self.gauge.SetRange(full)
		self.gauge.Show(True)
		self.gauge.Enable(True)
		self.gauge.SetValue(value)

	def _heartStats(self, reading=None):
		curVal = int(round(reading.value)) if reading is not None else (self._samples[-1] if self._samples else 0)
		if self._samples:
			avgVal = int(round(sum(self._samples) / len(self._samples)))
			minVal = min(self._samples)
			maxVal = max(self._samples)
		else:
			avgVal = minVal = maxVal = curVal
		endTime = self._hrEndTime if self._hrEndTime is not None else time.monotonic()
		elapsed = (endTime - self._hrStartTime) if self._hrStartTime is not None else 0
		return curVal, avgVal, minVal, maxVal, elapsed

	def _formatHeartParts(self, reading, selectedKeys, spoken=False):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(reading)
		parts = []
		if "current" in selectedKeys:
			parts.append(formatReading(curVal, "bpm"))
		if "avg" in selectedKeys:
			# Translators: average heart rate over elapsed session time.
			parts.append(_("Avg {value} bpm").format(value=avgVal))
		if "min" in selectedKeys:
			# Translators: minimum heart rate in session.
			parts.append(_("Min {value} bpm").format(value=minVal))
		if "max" in selectedKeys:
			# Translators: maximum heart rate in session.
			parts.append(_("Max {value} bpm").format(value=maxVal))
		if "duration" in selectedKeys:
			durText = _formatDurationSpoken(elapsed) if spoken else _formatDuration(elapsed)
			# Translators: elapsed duration of heart rate session.
			parts.append(_("Time {duration}").format(duration=durText))
		if not parts:
			parts.append(formatReading(curVal, "bpm"))
		return ", ".join(parts)

	def _formatHeartDisplay(self, reading):
		selected = self._checkedMetricKeys(self.showMetricsList)
		text = self._formatHeartParts(reading, selected, spoken=False)
		percent = self.session.tracker.percent() if self.session is not None else None
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		return text

	def formatSpokenReading(self, reading):
		if not self._heart:
			text = formatReading(reading.value, reading.unit)
			if not reading.stable:
				text = _("{weight}, settling").format(weight=text)
			return text
		selected = self._checkedMetricKeys(self.speakMetricsList)
		return self._formatHeartParts(reading, selected, spoken=True)

	def onReading(self, reading):
		self._lastReading = reading
		if self._heart:
			val = int(round(reading.value))
			if val > 0:
				if self._hrStartTime is None:
					self._hrStartTime = time.monotonic()
				self._samples.append(val)
			self._updateGauge()
			self._show(self._formatHeartDisplay(reading))
			return
		text = formatReading(reading.value, reading.unit)
		if not reading.stable:
			# Translators: shown for a weight that is still changing.
			text = _("{weight}, settling").format(weight=text)
		else:
			# Translators: shown for a weight that is no longer changing.
			text = _("{weight}, stable").format(weight=text)
		if not self._body:
			self._updateGauge()
		percent = self.session.tracker.percent()
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		self._show(text)

	def onRecorded(self, index, reading):
		self._recordIndex = index
		self._show(formatReading(reading.value, reading.unit))
		if store.loadConfig()["askNote"]:
			# Let the weight be spoken before the focus moves.
			wx.CallLater(1500, self._focusNote)

	def _focusNote(self):
		if self:
			self.note.SetFocus()

	def onEnded(self, message):
		if self._heart and self._hrStartTime is not None and self._hrEndTime is None:
			self._hrEndTime = time.monotonic()
		self.again.Enable()
		if message:
			self._show(message)
		if self._heart and self._samples and not self._sessionSaved and not self._closing and not self.IsBeingDeleted():
			wx.CallAfter(self._promptSaveHeartSession)

	def _promptSaveHeartSession(self):
		if not self or self.IsBeingDeleted() or self._sessionSaved or not self._samples:
			return
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		summary = _(
			"Heart rate session ended.\n"
			"Duration: {duration}, Average: {avg} bpm, Min: {min} bpm, Max: {max} bpm ({samples} readings).\n"
			"Do you want to save this session?"
		).format(
			duration=_formatDuration(elapsed),
			avg=avgVal,
			min=minVal,
			max=maxVal,
			samples=len(self._samples),
		)
		# Translators: confirmation dialog after stopping a heart rate session.
		if gui.messageBox(summary, _("Save heart rate session"), wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION, self) != wx.YES:
			return
		defaultTitle = self.note.GetValue().strip() or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
		with dialogs.NoteDialog(self, f"Avg {avgVal} bpm, Min {minVal}, Max {maxVal}, Time {_formatDuration(elapsed)}", defaultTitle) as dlg:
			if dlg.ShowModal() != wx.ID_OK:
				return
			titleNote = dlg.note or defaultTitle
		self._saveHeartSession(titleNote)

	def _saveHeartSession(self, note):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		reading = (self._lastReading or self.lastStable)._replace(value=float(avgVal))
		extra = {
			"duration": _formatDuration(elapsed),
			"avg": str(avgVal),
			"min": str(minVal),
			"max": str(maxVal),
			"samples": str(len(self._samples)),
		}
		try:
			store.addRecord(self.device, reading, note, extra=extra)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return False
		self._sessionSaved = True
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving a heart rate session.
		ui.message(_("Saved session: average {avg} bpm, duration {duration}.").format(
			avg=avgVal, duration=_formatDurationSpoken(elapsed)))
		return True

	def _onSay(self, evt):
		if self.session is not None:
			self.session.speakNow()

	def _onTare(self, evt):
		if self.session is not None:
			self.session.tare()

	def _onSave(self, evt):
		note = self.note.GetValue().strip()
		if self._heart:
			if not self._samples:
				# Translators: spoken when there is no heart rate session to save.
				ui.message(_("No heart rate data to save."))
				return
			if not note:
				note = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
			self._saveHeartSession(note)
			return
		reading = self.lastStable
		if reading is None or (self._body and self._recordIndex is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable weight to save."))
			return
		try:
			if self._body:
				store.setNote(self._recordIndex, note)
			else:
				store.addRecord(self.device, reading, note)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving. {weight} is the saved weight.
		ui.message(_("Saved {weight}.").format(weight=formatReading(reading.value, reading.unit)))

	def _onClose(self, evt):
		self._closing = True
		self.stopReading()
		self._onClosed(self)
		self.Destroy()
@@@ NEW
	def startReading(self):
		if self.session is not None and self.session.active:
			return
		session = Session(self.device, self)
		self.session = session
		self._recordIndex = None
		self._samples = []
		self._hrStartTime = None
		self._hrEndTime = None
		self._lastReading = None
		self._sessionSaved = False
		self._lastAlertMinute = 0
		self._workoutFinished = False
		self._lastAlignedBucket = 0
		if not self._body:
			self._apply()
		if not session.start():
			# Translators: spoken when Bluetooth cannot be used.
			ui.message(_("Bluetooth is not available."))
			return
		waitText = (
			# Translators: shown before the first heart rate arrives.
			_("Waiting for the heart rate monitor")
			if self._heart else
			# Translators: shown before the first weight arrives.
			_("Waiting for the scale")
		)
		self.current.SetValue(waitText)
		if self.again.HasFocus():
			self.current.SetFocus()
		self.stopBtn.Enable()
		self.again.Disable()

	def stopReading(self):
		if self.session is not None:
			self.session.stop()

	def _onLeaveField(self, evt):
		# Focus also leaves a field while the window is being destroyed.
		if self and not self.IsBeingDeleted():
			self._apply()
		evt.Skip()

	def _checkedMetricKeys(self, checkList):
		return [_HR_METRIC_KEYS[i] for i in checkList.CheckedItems if 0 <= i < len(_HR_METRIC_KEYS)]

	def _onFieldOptionChanged(self, evt):
		self._apply()
		if self._heart and self._lastReading is not None:
			self._show(self._formatHeartDisplay(self._lastReading))
		evt.Skip()

	def _onIntervalOptionChanged(self, evt):
		self.intervalAlertMinutes.Enable(self.intervalAlertCheck.GetValue())
		self._apply()
		evt.Skip()

	def _apply(self, announce=False):
		session = self.session
		if session is None:
			return
		tracker = session.tracker
		target = _number(self.target.GetValue())
		if (target, 0.0) != (tracker.target, tracker.tolerance):
			weight = tracker.weight
			tracker.reset()
			tracker.weight = weight
			tracker.target, tracker.tolerance = target, 0.0
		session.speech = _SPEECH[max(0, self.speech.GetSelection())]
		options = {
			"target": self.target.GetValue().strip(),
			"speech": session.speech,
		}
		if self._heart:
			options["showMetrics"] = self._checkedMetricKeys(self.showMetricsList)
			options["speakMetrics"] = self._checkedMetricKeys(self.speakMetricsList)
			options["workoutMinutes"] = self.workoutMinutes.GetValue().strip()
			options["intervalAlertEnabled"] = self.intervalAlertCheck.GetValue()
			options["intervalAlertMinutes"] = self.intervalAlertMinutes.GetValue()
		if options != self.device.get("options"):
			self.device["options"] = options
			try:
				store.updateDevice(self.device["address"], "options", options)
			except OSError:
				pass
		self._updateGauge()
		if announce:
			if target:
				unit = "bpm" if self._heart else "g"
				# Translators: spoken after setting the target.
				ui.message(_("Target {weight}.").format(weight=formatReading(target, unit)))
			else:
				# Translators: spoken when the target is empty or not a number.
				ui.message(_("No target."))

	def _show(self, text):
		# Unchanged text is not set again, so a braille display does not jump.
		if self.current.GetValue() != text:
			self.current.SetValue(text)

	def _updateGauge(self):
		"""NVDA beeps for the progress bar of the focused window when its value changes."""
		state = self.session.tracker.gauge()
		if state is None:
			self.gauge.SetValue(0)
			return
		value, full = state
		if self.gauge.GetRange() != full:
			self.gauge.SetRange(full)
		self.gauge.Show(True)
		self.gauge.Enable(True)
		self.gauge.SetValue(value)

	def shouldSpeakInterval(self, everySeconds, now, lastSpoke):
		if not self._heart or self._hrStartTime is None:
			return now - lastSpoke >= everySeconds - 0.5
		elapsedSec = int(round(now - self._hrStartTime))
		if elapsedSec <= 0:
			return False
		bucket = elapsedSec // everySeconds
		if bucket > self._lastAlignedBucket and (elapsedSec % everySeconds) == 0:
			self._lastAlignedBucket = bucket
			return True
		return False

	def onTick(self, now):
		if not self._heart or self._hrStartTime is None:
			return
		elapsed = now - self._hrStartTime
		if self._lastReading is not None:
			self._show(self._formatHeartDisplay(self._lastReading))
		workoutMins = _number(self.workoutMinutes.GetValue())
		if workoutMins > 0 and not self._workoutFinished and elapsed >= workoutMins * 60:
			self._workoutFinished = True
			import tones
			tones.beep(1200, 1200)
			# Translators: spoken when workout timer finishes.
			ui.message(_("Workout timer finished."))
			return
		if self.intervalAlertCheck.GetValue():
			stepMins = max(1, self.intervalAlertMinutes.GetValue())
			currentMin = int(elapsed // 60)
			if currentMin > 0 and (currentMin % stepMins) == 0 and currentMin > self._lastAlertMinute:
				self._lastAlertMinute = currentMin
				import tones
				tones.beep(1100, 320)

	def _heartStats(self, reading=None):
		curVal = int(round(reading.value)) if reading is not None else (self._samples[-1] if self._samples else 0)
		if self._samples:
			avgVal = int(round(sum(self._samples) / len(self._samples)))
			minVal = min(self._samples)
			maxVal = max(self._samples)
		else:
			avgVal = minVal = maxVal = curVal
		endTime = self._hrEndTime if self._hrEndTime is not None else time.monotonic()
		elapsed = (endTime - self._hrStartTime) if self._hrStartTime is not None else 0
		return curVal, avgVal, minVal, maxVal, elapsed

	def _formatHeartParts(self, reading, selectedKeys, spoken=False):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(reading)
		parts = []
		if "current" in selectedKeys:
			parts.append(formatReading(curVal, "bpm"))
		if "avg" in selectedKeys:
			# Translators: average heart rate over elapsed session time.
			parts.append(_("Avg {value} bpm").format(value=avgVal))
		if "min" in selectedKeys:
			# Translators: minimum heart rate in session.
			parts.append(_("Min {value} bpm").format(value=minVal))
		if "max" in selectedKeys:
			# Translators: maximum heart rate in session.
			parts.append(_("Max {value} bpm").format(value=maxVal))
		if "duration" in selectedKeys:
			durText = _formatDurationSpoken(elapsed) if spoken else _formatDuration(elapsed)
			# Translators: elapsed duration of heart rate session.
			parts.append(_("Time {duration}").format(duration=durText))
		if not parts:
			parts.append(formatReading(curVal, "bpm"))
		return ", ".join(parts)

	def _formatHeartDisplay(self, reading):
		selected = self._checkedMetricKeys(self.showMetricsList)
		text = self._formatHeartParts(reading, selected, spoken=False)
		percent = self.session.tracker.percent() if self.session is not None else None
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		return text

	def formatSpokenReading(self, reading):
		if not self._heart:
			text = formatReading(reading.value, reading.unit)
			if not reading.stable:
				text = _("{weight}, settling").format(weight=text)
			return text
		selected = self._checkedMetricKeys(self.speakMetricsList)
		return self._formatHeartParts(reading, selected, spoken=True)

	def onReading(self, reading):
		self._lastReading = reading
		if self._heart:
			val = int(round(reading.value))
			if val > 0:
				if self._hrStartTime is None:
					self._hrStartTime = time.monotonic()
				self._samples.append(val)
			self._updateGauge()
			self._show(self._formatHeartDisplay(reading))
			return
		text = formatReading(reading.value, reading.unit)
		if not reading.stable:
			# Translators: shown for a weight that is still changing.
			text = _("{weight}, settling").format(weight=text)
		else:
			# Translators: shown for a weight that is no longer changing.
			text = _("{weight}, stable").format(weight=text)
		if not self._body:
			self._updateGauge()
		percent = self.session.tracker.percent()
		if percent is not None:
			# Translators: {weight} is a value, {percent} how much of the target it is.
			text = _("{weight}, {percent}% of target").format(weight=text, percent=percent)
		self._show(text)

	def onRecorded(self, index, reading):
		self._recordIndex = index
		self._show(formatReading(reading.value, reading.unit))
		if store.loadConfig()["askNote"]:
			# Let the weight be spoken before the focus moves.
			wx.CallLater(1500, self._focusNote)

	def _focusNote(self):
		if self:
			self.note.SetFocus()

	def onEnded(self, message):
		if self._heart and self._hrStartTime is not None and self._hrEndTime is None:
			self._hrEndTime = time.monotonic()
		self.stopBtn.Disable()
		self.again.Enable()
		if message:
			self._show(message)
		if self._heart and self._samples and not self._sessionSaved and not self._closing and not self.IsBeingDeleted():
			wx.CallAfter(self._promptSaveHeartSession)

	def _promptSaveHeartSession(self):
		if not self or self.IsBeingDeleted() or self._sessionSaved or not self._samples:
			return
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		summary = _(
			"Heart rate session ended.\n"
			"Duration: {duration}, Average: {avg} bpm, Min: {min} bpm, Max: {max} bpm ({samples} readings).\n"
			"Do you want to save this session?"
		).format(
			duration=_formatDuration(elapsed),
			avg=avgVal,
			min=minVal,
			max=maxVal,
			samples=len(self._samples),
		)
		# Translators: confirmation dialog after stopping a heart rate session.
		if gui.messageBox(summary, _("Save heart rate session"), wx.YES_NO | wx.YES_DEFAULT | wx.ICON_QUESTION, self) != wx.YES:
			return
		defaultTitle = self.note.GetValue().strip() or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
		with dialogs.NoteDialog(self, f"Avg {avgVal} bpm, Min {minVal}, Max {maxVal}, Time {_formatDuration(elapsed)}", defaultTitle) as dlg:
			if dlg.ShowModal() != wx.ID_OK:
				return
			titleNote = dlg.note or defaultTitle
		self._saveHeartSession(titleNote)

	def _saveHeartSession(self, note):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		reading = (self._lastReading or self.lastStable)._replace(value=float(avgVal))
		extra = {
			"duration": _formatDuration(elapsed),
			"avg": str(avgVal),
			"min": str(minVal),
			"max": str(maxVal),
			"samples": str(len(self._samples)),
		}
		try:
			store.addRecord(self.device, reading, note, extra=extra)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return False
		self._sessionSaved = True
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving a heart rate session.
		ui.message(_("Saved session: average {avg} bpm, duration {duration}.").format(
			avg=avgVal, duration=_formatDurationSpoken(elapsed)))
		return True

	def _onSay(self, evt):
		if self.session is not None:
			self.session.speakNow()

	def _onTare(self, evt):
		if self.session is not None:
			self.session.tare()

	def _onSave(self, evt):
		note = self.note.GetValue().strip()
		if self._heart:
			if not self._samples:
				# Translators: spoken when there is no heart rate session to save.
				ui.message(_("No heart rate data to save."))
				return
			if not note:
				note = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
			self._saveHeartSession(note)
			return
		reading = self.lastStable
		if reading is None or (self._body and self._recordIndex is None):
			# Translators: spoken when there is nothing to save.
			ui.message(_("No stable weight to save."))
			return
		try:
			if self._body:
				store.setNote(self._recordIndex, note)
			else:
				store.addRecord(self.device, reading, note)
			store.addNote(note)
		except OSError:
			# Translators: spoken when the history file cannot be written.
			ui.message(_("Could not save to the history."))
			return
		self.note.Set(store.loadConfig()["notes"])
		self.note.SetValue(note)
		# Translators: spoken after saving. {weight} is the saved weight.
		ui.message(_("Saved {weight}.").format(weight=formatReading(reading.value, reading.unit)))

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
@@@ END
