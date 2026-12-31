@@@ PATCH 1/9 | globalPlugins/bluetoothScaleReader/xiaomi_cloud.py | Extra request headers
@@@ OLD
	def call(self, region: str, path: str, payload: dict) -> dict:
@@@ NEW
	def call(self, region: str, path: str, payload: dict, headers: dict = None) -> dict:
@@@ END

@@@ PATCH 2/9 | globalPlugins/bluetoothScaleReader/xiaomi_cloud.py | Send the extra headers
@@@ OLD
				"Cookie": f"userId={self.userId}; serviceToken={self._token}; YetAnotherServiceToken={self._token}",
			},
@@@ NEW
				"Cookie": f"userId={self.userId}; serviceToken={self._token}; YetAnotherServiceToken={self._token}",
				**(headers or {}),
			},
@@@ END

@@@ PATCH 3/9 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Import the history module
@@@ OLD
from . import dialogs, store, xiaomi, xiaomi_cloud
@@@ NEW
from . import dialogs, store, xiaomi, xiaomi_cloud, xiaomi_history
@@@ END

@@@ PATCH 4/9 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | TEMP button
@@@ OLD
		helper.addItem(buttons)
		# Translators: label of a field.
		self.name
@@@ NEW
		# TEMP: experiment with the weighing history of the cloud.
		self.history = buttons.addButton(self, label="TEMP: test &history download")
		self.history.Bind(wx.EVT_BUTTON, self._onHistory)
		helper.addItem(buttons)
		# Translators: label of a field.
		self.name
@@@ END

@@@ PATCH 5/9 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Disable it while busy
@@@ OLD
		if busy and (self.get.HasFocus() or self.signOut.HasFocus()):
			self.list.SetFocus()
		self.get.Enable(not busy)
@@@ NEW
		if busy and (self.get.HasFocus() or self.signOut.HasFocus() or self.history.HasFocus()):
			self.list.SetFocus()
		self.get.Enable(not busy)
		self.history.Enable(not busy)
@@@ END

@@@ PATCH 6/9 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | TEMP download and sign-in in its own method
@@@ OLD
	def _fetchScales(self):
		path = _accountPath()
@@@ NEW
	def _onHistory(self, evt):
		if self._busy:
			return
		self._setBusy(True)
		ui.message(_("Connecting to Xiaomi."))
		threading.Thread(target=self._fetchHistory, name="BluetoothScaleReaderXiaomi", daemon=True).start()

	def _fetchHistory(self):
		try:
			session = self._signIn()
			if session is None:
				return
			path = os.path.join(store.DATA_DIR, "cloud-history-test.json")
			count = xiaomi_history.saveTest(session, path)
		except xiaomi_cloud.CloudError as e:
			wx.CallAfter(self._onFailed, str(e))
		except Exception as e:
			log.error("bluetoothScaleReader: Xiaomi history failed: %s" % type(e).__name__)
			wx.CallAfter(self._onFailed, _("Could not connect to Xiaomi."))
		else:
			wx.CallAfter(self._onHistoryDone, path, count)

	def _onHistoryDone(self, path, count):
		if self._closed or not self:
			return
		self._setBusy(False)
		api.copyToClip(path)
		gui.messageBox(f"Records received: {count}. The path of the file is on the clipboard:\n{path}",
			self.GetTitle(), wx.OK, self)

	def _signIn(self):
		"""Return a cloud session, or None when the dialog was closed."""
		path = _accountPath()
@@@ END

@@@ PATCH 7/9 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | List the scales with that session
@@@ OLD
			session = xiaomi_cloud.Session(*account)
		devices = session.devices()
@@@ NEW
			session = xiaomi_cloud.Session(*account)
		return session

	def _fetchScales(self):
		session = self._signIn()
		if session is None:
			return None
		devices = session.devices()
@@@ END

@@@ PATCH 8/9 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Import api
@@@ OLD
import addonHandler
import gui
@@@ NEW
import addonHandler
import api
import gui
@@@ END

@@@ PATCH 9/9 | globalPlugins/bluetoothScaleReader/xiaomi_history.py | New history module
@@@ FILE
# -*- coding: utf-8 -*-
"""Weighing history in the Xiaomi cloud. No NVDA imports.

The requests follow AlexxIT/SmartScaleConnect (MIT).
"""

import json
import time

from . import xiaomi_cloud

_PRIVATE = ("sn", "mac", "icon", "name", "nickname", "birth", "phone", "email")


def redact(value):
	"""Remove what names a person, an account or a device. Text that holds JSON is opened."""
	if isinstance(value, dict):
		return {
			key: "removed" if "id" in key.lower() or key.lower() in _PRIVATE else redact(item)
			for key, item in value.items()
		}
	if isinstance(value, list):
		return [redact(item) for item in value]
	if isinstance(value, str) and value[:1] in ("{", "["):
		try:
			return redact(json.loads(value))
		except ValueError:
			return "unreadable text"
	return value


def request(session, region, model):
	now = int(time.time() * 1000)
	if region == "cn":
		path = "/eco/scale/getData"
		payload = {"param": {"endTime": 1, "beginTime": now}, "model": model, "uid": int(session.userId), "did": 0}
	else:
		path = "/eco/common/scale/getUserDataByPage"
		payload = {
			"endTime": 1, "beginTime": now, "model": model,
			"uid": session.userId, "did": 0, "accountId": 0,
		}
	return session.call(region, path, payload, {"MIOT-REQUEST-MODEL": model})


def saveTest(session, path):
	"""Ask every region for the history of each scale; write what came back. Return the number of records."""
	report, total = [], 0
	scales = [d for d in session.devices() if xiaomi_cloud.is_scale(d) or str(d.get("did", "")).startswith("blt.")]
	for model, home in sorted({(str(d.get("model", "")), d["region"]) for d in scales}):
		# The region of the device first; the others only until one answers with records.
		for region in [home] + [r for r in xiaomi_cloud.REGIONS if r != home]:
			entry = {"model": model, "region": region, "deviceRegion": home}
			report.append(entry)
			try:
				reply = request(session, region, model)
			except Exception as e:
				# The text of the error can hold sign-in data.
				entry["error"] = f"{type(e).__name__} {getattr(e, 'code', '')}".strip()
				continue
			rows = reply.get("result")
			entry["code"] = reply.get("code")
			entry["message"] = str(reply.get("message", ""))
			if isinstance(rows, list) and rows:
				entry["count"] = len(rows)
				entry["records"] = redact(rows[:10])
				total += len(rows)
				break
			entry["result"] = redact(rows)
	with open(path, "w", encoding="utf-8") as f:
		json.dump(report, f, ensure_ascii=False, indent=1)
	return total
@@@ END
