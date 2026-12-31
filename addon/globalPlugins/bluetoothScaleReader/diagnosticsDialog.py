# -*- coding: utf-8 -*-
"""A guided check of one device that ends in a report file the user can send."""

import json
import os
import platform
import threading
import time
import urllib.parse

import addonHandler
import api
import buildVersion
import gui
import ui
import wx
from gui import guiHelper
from logHandler import log

from . import diagnostics, dialogs, store
from .profiles import PROFILES, identify
from .scanner import Listener

addonHandler.initTranslation()

_BASELINE_SECONDS = 40
_DEVICE_SECONDS = 60
_SAMPLE_SECONDS = 15
_NOTIFY_SECONDS = 30
# Weaker new devices are unlikely to be the one in the person's hand.
_NEAR_SIGNAL = -85
_ISSUES_URL = "https://github.com/NVDATH/bluetoothScaleReader/issues/new"
_EMAIL = "nvdainth@gmail.com"
_XIAOMI = "xiaomiScale"
# Product ids of the S200 and S400 scales; their data is encrypted, so identify() does not know them.
_XIAOMI_PRODUCTS = {0x45C9, 0x4C04, 0x4D36, 0x4DCB, 0x30D9, 0x3BD5, 0x48CF, 0x4FC2, 0x4B05, 0x78BD}


def _reportDir():
	return os.path.join(store.DATA_DIR, "reports")


def _header(model, measured):
	try:
		version = addonHandler.getCodeAddon().manifest["version"]
	except Exception:
		version = "unknown"
	return [
		"Bluetooth device report",
		f"time: {time.strftime('%Y-%m-%d %H:%M:%S')}",
		f"add-on: {version}",
		f"NVDA: {buildVersion.version}",
		f"Windows: {platform.version()}",
		f"model: {model}",
		f"what was measured: {measured}",
	]


class DiagnosticsDialog(dialogs._Dialog):
	def __init__(self, parent, knownAddresses=()):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Report a device"))
		self._collector = diagnostics.Collector()
		self._known = set(knownAddresses)
		self.addDevice = None  # a supported device the person chose to add instead
		self.addXiaomi = False
		self._details = []
		self._device = None  # the device of the report
		self._samples = []
		self._firstPart = ""
		self._path = None
		self._adding = False
		self._extra = None
		self._candidates = []
		self._phase = None  # None, "baseline", "device" or "report"
		self._baselineDone = False
		self._seconds = 0
		self._prefill = ""
		self._cancel = threading.Event()
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)

		def labeled(label, cls, **kwargs):
			"""Add a labeled control; return it with the windows to hide together."""
			pair = guiHelper.LabeledControlHelper(self, label, cls, **kwargs)
			helper.addItem(pair.sizer)
			return pair.control, [item.GetWindow() for item in pair.sizer.GetChildren() if item.IsWindow()]

		self.status, _windows = labeled(
			# Translators: label of the read-only field with the instructions of the report.
			_("&Instructions:"),
			wx.TextCtrl,
			style=wx.TE_MULTILINE | wx.TE_READONLY,
			size=(480, 80),
		)
		# Translators: a button that starts the first scan of the report.
		self.next = helper.addItem(wx.Button(self, label=_("&Start: scan with the device off")))
		self.next.Bind(wx.EVT_BUTTON, self._onNext)
		self.progress = helper.addItem(wx.Gauge(self, range=100, size=(480, 20)))
		self.list, self._listWindows = labeled(
			# Translators: label of the list of devices found for the report.
			_("Choose your &device:"),
			wx.ListCtrl,
			style=wx.LC_REPORT | wx.LC_SINGLE_SEL,
			size=(480, 130),
		)
		columns = (
			# Translators: a column of the list of found devices.
			(_("Name"), 160),
			# Translators: a column of the list of found devices.
			(_("Address"), 160),
			# Translators: a column: whether the device appeared after it was turned on.
			(_("New"), 60),
			# Translators: a column of the list of found devices.
			(_("Signal"), 70),
		)
		for index, (title, width) in enumerate(columns):
			self.list.InsertColumn(index, title, width=self.FromDIP(width))
		self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, self._onSelect)
		# Translators: a checkbox that also lists weak and already present devices.
		self.showAll = helper.addItem(wx.CheckBox(self, label=_("My device is missing: s&how all")))
		self.showAll.Bind(wx.EVT_CHECKBOX, lambda evt: self._fillCandidates())
		self.model, self._modelWindows = labeled(
			# Translators: label of a field.
			_("Device name or &model (change it if you know better):"),
			wx.TextCtrl,
		)
		self.measured, self._measuredWindows = labeled(
			# Translators: label of a field. The user may be blind, so it does not ask for what a screen shows.
			_("&What did you measure? Add its weight or value if you know it (optional):"),
			wx.TextCtrl,
		)
		# Translators: a button that connects to the chosen device and writes the report.
		self.create = helper.addItem(wx.Button(self, label=_("Create &report")))
		self.create.Bind(wx.EVT_BUTTON, self._onCreate)
		# Translators: a button that opens the folder of the reports.
		self.folder = helper.addItem(wx.Button(self, label=_("Open report &folder")))
		self.folder.Bind(wx.EVT_BUTTON, lambda evt: os.startfile(_reportDir()))
		# Translators: a button that copies the full path of the report file, to attach it somewhere.
		self.copy = helper.addItem(wx.Button(self, label=_("Cop&y file path")))
		self.copy.Bind(wx.EVT_BUTTON, self._onCopy)
		# Translators: a button that adds a measurement of another value to the report.
		self.more = helper.addItem(wx.Button(self, label=_("Add another meas&urement")))
		self.more.Bind(wx.EVT_BUTTON, self._onMore)
		# Translators: a button that opens a new issue on GitHub for the report.
		self.github = helper.addItem(wx.Button(self, label=_("Report on &GitHub")))
		self.github.Bind(wx.EVT_BUTTON, self._onGitHub)
		# Translators: a button that starts an email with the report.
		self.email = helper.addItem(wx.Button(self, label=_("Send by &email")))
		self.email.Bind(wx.EVT_BUTTON, self._onEmail)
		self._finish(helper)
		# Bound on the button itself, which is where the base dialog bound its own handler.
		self.FindWindow(wx.ID_CLOSE).Bind(wx.EVT_BUTTON, self._onClose)
		self.Bind(wx.EVT_CLOSE, self._onClose)
		self._listener = Listener(self._onData)
		self._timer = wx.Timer(self)
		self.Bind(wx.EVT_TIMER, self._onSecond, self._timer)
		self._display(next=True)
		# Translators: instructions of the first step of the report.
		self.status.SetValue(_("Step 1 of 3. Turn off the device you want to report, then press Start."))
		self.status.SetFocus()

	def _display(self, next=False, progress=False, choose=False, folder=False, sample=False):
		"""Show and enable only the controls of the current step."""
		groups = (
			([self.next], next),
			([self.progress], progress),
			(
				self._listWindows
				+ [self.showAll]
				+ self._modelWindows
				+ self._measuredWindows
				+ [self.create],
				choose,
			),
			([self.folder, self.copy, self.more, self.github, self.email], folder),
		)
		if sample:
			groups = (
				(
					[
						self.next,
						self.progress,
						self.list,
						self.showAll,
						self.folder,
						self.copy,
						self.more,
						self.github,
						self.email,
					]
					+ self._modelWindows,
					False,
				),
				([w for w in self._listWindows if w is not self.list], False),
				(self._measuredWindows + [self.create], True),
			)
		focused = wx.Window.FindFocus()
		for windows, visible in groups:
			if not visible and focused in windows:
				self.status.SetFocus()
			for window in windows:
				window.Show(visible)
				window.Enable(visible)
		self.Layout()

	def _onClose(self, evt):
		self._cancel.set()
		self._timer.Stop()
		self._listener.stop()
		if self.IsModal():
			self.EndModal(wx.ID_CLOSE)

	def _onCopy(self, evt):
		if api.copyToClip(self._path):
			# Translators: spoken after the path of the report was copied.
			ui.message(_("Copied."))

	def _message(self):
		"""Return (subject, body) of the message that goes with the report."""
		subject = f"Device report: {self.model.GetValue().strip() or 'unknown device'}"
		body = "\n".join(self._details + ["", "What went wrong:", ""])
		return subject, body

	def _openMessage(self, url):
		# Neither way can attach a file, so its path is put on the clipboard.
		copied = api.copyToClip(self._path)
		try:
			os.startfile(url)
		except OSError:
			# Translators: spoken when no program can send the report. {address} is an email address.
			self._say(_("Could not open it. You can send the file to {address}.").format(address=_EMAIL))
			return
		if copied:
			# Translators: spoken after the browser or the mail program was opened.
			self._say(
				_("Attach the report file. Its path is on the clipboard: paste it in the file chooser."),
			)

	def _onGitHub(self, evt):
		# Translators: asked before reporting on GitHub.
		question = _(
			"GitHub issues are public. The report file has the Bluetooth address of your device "
			"and measured values. Continue?",
		)
		if gui.messageBox(question, self.GetTitle(), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		subject, body = self._message()
		query = urllib.parse.urlencode({"title": subject, "body": body}, quote_via=urllib.parse.quote)
		self._openMessage(f"{_ISSUES_URL}?{query}")

	def _onEmail(self, evt):
		subject, body = self._message()
		query = urllib.parse.urlencode({"subject": subject, "body": body}, quote_via=urllib.parse.quote)
		self._openMessage(f"mailto:{_EMAIL}?{query}")

	def _say(self, text):
		self.status.SetValue(text)
		# The focus often moves right after this, which would cut the speech off.
		wx.CallLater(400, ui.message, text)

	def _onNext(self, evt):
		if self._phase is not None:
			return
		if not self._listener.start():
			# Translators: spoken when Bluetooth cannot be used.
			self._say(_("Bluetooth is not available."))
			return
		self.progress.SetValue(0)
		self._seconds = 0
		self._display(progress=True)
		if self._baselineDone:
			self._phase = "device"
			self._collector.startDevicePhase()
			# Translators: instructions of the second step of the report.
			self._say(
				_(
					"Step 2 of 3. Turn the device on now and use it as you normally do, several times if you can. "
					"You have one minute.",
				),
			)
		else:
			self._phase = "baseline"
			# Translators: spoken while the surroundings are scanned.
			self._say(_("Scanning with the device off. Please wait."))
		self._timer.Start(1000)

	def _onData(self, address, *args):
		if self._phase == "baseline":
			self._collector.addBaseline(address)
		elif self._phase == "sample":
			if address == self._device["address"]:
				self._extra.add(address, *args)
		elif self._phase == "device":
			self._collector.add(address, *args)
			_name, manufacturerData, serviceData, serviceUuids = args[:4]
			profile, reading = identify(manufacturerData, serviceData, serviceUuids)
			fe95 = serviceData.get("0000fe95-0000-1000-8000-00805f9b34fb")
			if fe95 and int.from_bytes(bytes(fe95)[2:4], "little") in _XIAOMI_PRODUCTS:
				self._collector.devices[address].setdefault("recognized", set()).add(_XIAOMI)
			if (
				profile is not None
				and hasattr(profile, "matches")
				and not profile.matches(address, manufacturerData)
			):
				profile = None
			if profile is not None:
				device = self._collector.devices[address]
				device.setdefault("recognized", set()).add(profile.profileId)
				stable = "stable" if reading.stable else "not stable"
				decoded = device.setdefault("decoded", {})
				if len(decoded) < 50:
					decoded[f"{reading.value} {reading.unit} {stable}"] = None

	def _onSecond(self, evt):
		limit = {"baseline": _BASELINE_SECONDS, "sample": _SAMPLE_SECONDS}.get(self._phase, _DEVICE_SECONDS)
		self._seconds += 1
		self.progress.SetValue(min(100, self._seconds * 100 // limit))
		if self._seconds < limit:
			self._listener.ensureScanning()
			return
		self._timer.Stop()
		self._listener.stop()
		phase, self._phase = self._phase, None
		if phase == "sample":
			heard = self._extra.devices.get(self._device["address"])
			self._startReport(heard or dict(self._device, packets={}), None)
			return
		if phase == "baseline":
			self._baselineDone = True
			# Translators: a button that starts the second scan of the report.
			self.next.SetLabel(_("&Next: scan with the device on"))
			self._display(next=True)
			# Translators: instructions after the first step.
			self._say(
				_(
					"Surroundings recorded. Get ready before you press Next. Have something ready to measure: "
					"an item of known weight for a scale, warm water for a food probe, yourself for a body "
					"thermometer or heart rate monitor, a wall for a distance meter.",
				),
			)
			self.next.SetFocus()
			return
		# Translators: a button that scans again with the device on.
		self.next.SetLabel(_("Scan &again with the device on"))
		if not self._collector.devices:
			self._display(next=True)
			# Translators: spoken when the report found nothing.
			self._say(_("Nothing found. Make sure the device is on, then scan again."))
			self.next.SetFocus()
			return
		self._display(next=True, choose=True)
		self.showAll.SetValue(False)
		self._fillCandidates()
		# Translators: instructions of the third step of the report.
		self._say(
			_(
				"Step 3 of 3. Choose your device, check its name, then press Create report. "
				"Keep the device on and close its phone app.",
			),
		)
		self.list.SetFocus()

	def _fillCandidates(self):
		everything = self._collector.candidates()
		likely = [
			d
			for d in everything
			if d.get("recognized") or (self._collector.isNew(d["address"]) and d["rssi"] >= _NEAR_SIGNAL)
		]
		chosen = everything if self.showAll.GetValue() or not likely else likely
		# Recognized devices first; the sort keeps the order of the rest.
		self._candidates = sorted(chosen, key=lambda d: not d.get("recognized"))
		# Translators: shown in the New column.
		yes = _("Yes")
		dialogs.fillList(
			self.list,
			[
				(d["name"], d["address"], yes if self._collector.isNew(d["address"]) else "", str(d["rssi"]))
				for d in self._candidates
			],
		)
		self._onSelect(None)

	def _onSelect(self, evt):
		index = self.list.GetFirstSelected()
		if not 0 <= index < len(self._candidates):
			return
		device = self._candidates[index]
		# A name the person typed is kept.
		if self.model.GetValue() == self._prefill:
			self._prefill = device["name"] or ", ".join(sorted(device.get("recognized", ())))
			self.model.ChangeValue(self._prefill)

	def _onCreate(self, evt):
		if self._phase is not None:
			return
		if self._adding:
			self._scanSample()
			return
		index = self.list.GetFirstSelected()
		if not 0 <= index < len(self._candidates):
			return
		device = self._candidates[index]
		if self._offerAdd(device):
			return
		self._details = [
			f"Device: {self.model.GetValue().strip()}",
			f"Measured: {self.measured.GetValue().strip()}",
		] + self._recognized(device)
		header = _header(self.model.GetValue().strip(), self.measured.GetValue().strip())
		header += self._recognized(device)
		header += [f"decoded: {text}" for text in device.get("decoded", ())]
		self._device = device
		self._startReport(device, header)

	def _scanSample(self):
		if not self._listener.start():
			# Translators: spoken when Bluetooth cannot be used.
			self._say(_("Bluetooth is not available."))
			return
		self._extra = diagnostics.Collector()
		self._phase = "sample"
		self._seconds = 0
		self.progress.SetValue(0)
		self._display(progress=True)
		# Translators: spoken while another measurement is recorded.
		self._say(_("Measure now."))
		self._timer.Start(1000)

	def _startReport(self, device, header):
		"""header is None when a measurement is added to the report."""
		measured = self.measured.GetValue().strip()
		self._phase = "report"
		self._display(progress=True)
		# Translators: spoken while the report connects to the device.
		self._say(
			_(
				"Connecting to the device. This can take two minutes. Keep using the device until the report is created.",
			),
		)
		self.progress.Pulse()
		threading.Thread(
			target=self._report,
			args=(device, header, measured),
			name="BluetoothScaleReaderDiagnostics",
			daemon=True,
		).start()

	def _onMore(self, evt):
		self._adding = True
		self.measured.SetValue("")
		self._display(sample=True)
		# Translators: instructions for adding a measurement to the report.
		self._say(
			_(
				"Measure something with a different value. Type what it is, keep the device on, "
				"then press Create report.",
			),
		)
		self.measured.SetFocus()

	def _offerAdd(self, device):
		"""For a supported device, offer to add it. Return True when no report should be made now."""
		recognized = sorted(device.get("recognized", ()))
		if not recognized:
			return False
		address = device["address"]
		if address in self._known:
			# Translators: asked before reporting a device that is already saved.
			question = _(
				"This device is already in your list and the add-on knows it. Create a report anyway?",
			)
			return gui.messageBox(question, self.GetTitle(), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES
		# Translators: asked when the device to report is already supported.
		question = _(
			"The add-on already supports this device. Add it to your devices now? "
			"Choose No to create a report anyway.",
		)
		answer = gui.messageBox(question, self.GetTitle(), wx.YES_NO | wx.CANCEL, self)
		if answer == wx.NO:
			return False
		if answer != wx.YES:
			return True
		profileId = recognized[0]
		if profileId == _XIAOMI:
			self.addXiaomi = True
		else:
			kind = PROFILES[profileId].kind
			name = self.model.GetValue().strip() or dialogs.kindLabel(kind)
			self.addDevice = {"address": address, "name": name, "profile": profileId, "kind": kind}
		self._onClose(None)
		return True

	def _recognized(self, device):
		lines = [f"recognized as: {profile}" for profile in sorted(device.get("recognized", ()))]
		return lines or ["recognized as: nothing"]

	def _report(self, device, header, measured):
		path = None
		try:
			gatt = diagnostics.inspectGatt(device["address"], _NOTIFY_SECONDS, self._cancel)
			if self._cancel.is_set():
				return
			os.makedirs(_reportDir(), exist_ok=True)
			if header is None:
				path = self._path
			else:
				path = os.path.join(_reportDir(), f"report-{time.strftime('%Y%m%d-%H%M%S')}.txt")
				self._firstPart = diagnostics.formatReport(header, self._collector, device, gatt)
				self._samples = []
			self._samples.append(diagnostics.sample(device, gatt, measured))
			with open(path, "w", encoding="utf-8") as f:
				f.write(
					diagnostics.NOTICE + self._firstPart + "\n" + diagnostics.formatSamples(self._samples),
				)
			# The same measurements for Import device settings.
			with open(os.path.splitext(path)[0] + ".json", "w", encoding="utf-8") as f:
				json.dump(
					{
						"address": self._device["address"],
						"name": self._device["name"] or os.path.basename(path),
						"samples": self._samples,
					},
					f,
					ensure_ascii=False,
				)
		except Exception:
			log.error("bluetoothScaleReader: diagnostics failed", exc_info=True)
			path = None
		wx.CallAfter(self._onReport, path)

	def _onReport(self, path):
		if self._cancel.is_set() or not self:
			return
		self._phase = None
		self.progress.SetValue(0)
		adding, self._adding = self._adding, False
		if path:
			self._path = path
			self._display(folder=True)
		elif adding:
			self._display(folder=True)
		else:
			self._display(next=True, choose=True)
		if path is None:
			# Translators: spoken when the report could not be written.
			self._say(_("Could not create the report."))
			self.create.SetFocus()
			return
		# Translators: spoken after the report was written. {name} is the file name.
		self._say(
			_(
				"Report created: {name}. Measurements: {count}. You can send it, or add another measurement "
				"and give the file to an AI, then import its answer in Add device.",
			).format(
				name=os.path.basename(path),
				count=len(self._samples),
			),
		)
		self.folder.SetFocus()
