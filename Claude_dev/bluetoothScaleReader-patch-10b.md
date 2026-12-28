# Bluetooth Scale Reader patch 10b (window.py): auto-stop checkbox, timeline memory buffer, and detailed workout CSV saving

Files to open before applying: window.py

@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/window.py | Add auto-stop checkbox after workout timer
@@@ OLD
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
@@@ NEW
			self.workoutMinutes = helper.addLabeledControl(
				# Translators: target workout duration in minutes (0 or empty for no limit).
				_("Workout &timer in minutes (empty for none):"),
				wx.TextCtrl,
				value=options.get("workoutMinutes", ""),
				style=wx.TE_PROCESS_ENTER,
			)
			self.workoutMinutes.Bind(wx.EVT_TEXT_ENTER, lambda evt: self._apply(announce=True))
			self.workoutMinutes.Bind(wx.EVT_KILL_FOCUS, self._onLeaveField)

			self.autoStopCheck = helper.addItem(wx.CheckBox(
				# Translators: checkbox to automatically stop scanning when workout timer finishes.
				self, label=_("Automatically &stop reading when workout timer finishes")))
			self.autoStopCheck.SetValue(bool(options.get("autoStopOnFinish", False)))
			self.autoStopCheck.Bind(wx.EVT_CHECKBOX, lambda evt: self._apply())

			self.intervalAlertCheck = helper.addItem(wx.CheckBox(
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/window.py | Persist autoStopOnFinish option in _apply
@@@ OLD
		if self._heart:
			options["showMetrics"] = self._checkedMetricKeys(self.showMetricsList)
			options["speakMetrics"] = self._checkedMetricKeys(self.speakMetricsList)
			options["workoutMinutes"] = self.workoutMinutes.GetValue().strip()
			options["intervalAlertEnabled"] = self.intervalAlertCheck.GetValue()
			options["intervalAlertMinutes"] = self.intervalAlertMinutes.GetValue()
@@@ NEW
		if self._heart:
			options["showMetrics"] = self._checkedMetricKeys(self.showMetricsList)
			options["speakMetrics"] = self._checkedMetricKeys(self.speakMetricsList)
			options["workoutMinutes"] = self.workoutMinutes.GetValue().strip()
			options["autoStopOnFinish"] = self.autoStopCheck.GetValue()
			options["intervalAlertEnabled"] = self.intervalAlertCheck.GetValue()
			options["intervalAlertMinutes"] = self.intervalAlertMinutes.GetValue()
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/window.py | Store (elapsed_sec, bpm) timeline in memory, auto-stop on timer finish if checked, and write detailed workout CSV on save
@@@ OLD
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
@@@ NEW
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
			if self.autoStopCheck.GetValue():
				# Translators: spoken when workout timer finishes and stops automatically.
				if self.session is not None:
					self.session.stop(_("Workout timer finished."))
			else:
				# Translators: spoken when workout timer finishes without stopping.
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
		bpms = [bpm for _t, bpm in self._samples]
		curVal = int(round(reading.value)) if reading is not None else (bpms[-1] if bpms else 0)
		if bpms:
			avgVal = int(round(sum(bpms) / len(bpms)))
			minVal = min(bpms)
			maxVal = max(bpms)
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
				now = time.monotonic()
				if self._hrStartTime is None:
					self._hrStartTime = now
				self._samples.append((now - self._hrStartTime, val))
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
			self._samples = []
			return
		defaultTitle = self.note.GetValue().strip() or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
		with dialogs.NoteDialog(self, f"Avg {avgVal} bpm, Min {minVal}, Max {maxVal}, Time {_formatDuration(elapsed)}", defaultTitle) as dlg:
			if dlg.ShowModal() != wx.ID_OK:
				self._samples = []
				return
			titleNote = dlg.note or defaultTitle
		self._saveHeartSession(titleNote)

	def _saveHeartSession(self, note):
		curVal, avgVal, minVal, maxVal, elapsed = self._heartStats(self._lastReading)
		reading = (self._lastReading or self.lastStable)._replace(value=float(avgVal))
		try:
			workoutFile = store.saveWorkoutLog(self._samples)
			extra = {
				"duration": _formatDuration(elapsed),
				"avg": str(avgVal),
			"min": str(minVal),
				"max": str(maxVal),
				"samples": str(len(self._samples)),
				"workoutFile": workoutFile,
			}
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
@@@ END
