@@@ PATCH 1/17 | globalPlugins/bluetoothScaleReader/xiaomi_history.py | Real sync instead of the test
@@@ OLD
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
@@@ NEW
# -*- coding: utf-8 -*-
"""Weighing history in the Xiaomi cloud. No NVDA imports.

The requests follow AlexxIT/SmartScaleConnect (MIT).
"""

import json
import time

from . import xiaomi_cloud

_PAGE = 20
_MAX_PAGES = 50
# The same weighing read over Bluetooth is at most this far from the time of the cloud.
_SAME_SECONDS = 180
_SAME_KILOGRAMS = 0.15
# cloud field: history field. Zero means not measured.
_FIELDS = {
	"bmi": "bmi", "bfp": "bodyFat", "bfm": "fatMass", "ffm": "leanMass", "slm": "muscleMass",
	"slp": "muscle", "smm": "skeletalMuscle", "bwm": "waterMass", "bwp": "water", "pm": "proteinMass",
	"pp": "protein", "bmc": "bone", "bmcp": "bonePercent", "vfl": "visceralFat", "bmr": "bmr",
	"ma": "bodyAge", "sbc": "bodyScore", "whr": "waistHip", "swt": "standardWeight",
	"heartRate": "heartRate",
}


def _request(session, region, model, before):
	if region == "cn":
		path = "/eco/scale/getData"
		payload = {"param": {"endTime": 1, "beginTime": before}, "model": model, "uid": int(session.userId), "did": 0}
	else:
		path = "/eco/common/scale/getUserDataByPage"
		payload = {
			"endTime": 1, "beginTime": before, "model": model,
			"uid": session.userId, "did": 0, "accountId": 0,
		}
	reply = session.call(region, path, payload, {"MIOT-REQUEST-MODEL": model})
	if reply.get("code") != 0 or not isinstance(reply.get("result"), list):
		raise xiaomi_cloud.CloudError(f"Xiaomi: {reply.get('code')} {reply.get('message', '')}")
	return reply["result"]


def _allRows(session, home, model):
	"""Every record of this scale model; the region of the device is tried first."""
	for region in [home] + [r for r in xiaomi_cloud.REGIONS if r != home]:
		before = int(time.time() * 1000)
		found = []
		try:
			for _page in range(_MAX_PAGES):
				rows = _request(session, region, model, before)
				found += rows
				if len(rows) < _PAGE:
					break
				oldest = min(int(row["createTime"]) for row in rows)
				if oldest >= before:
					break
				before = oldest - 1
		except xiaomi_cloud.CloudError:
			if region == home:
				raise
			continue
		if found:
			return found
	return []


def _number(value):
	try:
		return float(value)
	except (TypeError, ValueError):
		return 0.0


def _text(value):
	return f"{round(value, 1):g}"


def parse(row, deviceName, users):
	"""Return a history record, or None when it is not of one of the users."""
	try:
		data = json.loads(row["data"])
		stamp = int(row["createTime"])
		number = str(data.get("userType", ""))
		weight = _number(data.get("weight"))
	except (KeyError, TypeError, ValueError, AttributeError):
		return None
	if number not in users or weight <= 0:
		return None
	when = time.localtime(stamp / 1000)
	record = {
		"date": time.strftime("%Y-%m-%d", when),
		"time": time.strftime("%H:%M:%S", when),
		"device": deviceName,
		"kind": "body",
		"value": f"{weight:.2f}",
		"unit": "kg",
		"note": "",
		"user": number,
		"userName": users[number].get("name", ""),
		"cloudId": str(stamp),
	}
	for source, field in _FIELDS.items():
		value = _number(data.get(source))
		if value > 0:
			record[field] = _text(value)
	if "bodyFat" in record:
		# Zero is a real answer for these two.
		record["weightControl"] = _text(_number(data.get("wc")))
		record["fatControl"] = _text(_number(data.get("fc")))
	impedances = [z for z in (_number(data.get("bodyRes")), _number(data.get("bodyRes2"))) if z > 0]
	if impedances:
		record["impedance50"] = _text(max(impedances))
	if len(impedances) > 1:
		record["impedance250"] = _text(min(impedances))
	return record


def fetch(session, devices):
	"""devices is [(name, address, users)]. Return the records of those users."""
	scales = [d for d in session.devices() if xiaomi_cloud.is_scale(d) or str(d.get("did", "")).startswith("blt.")]
	found, cache = {}, {}
	for name, address, users in devices:
		matches = [d for d in scales if str(d.get("mac", "")).upper() == address]
		for item in matches or scales:
			key = (str(item.get("model", "")), item["region"])
			if key not in cache:
				cache[key] = _allRows(session, key[1], key[0])
			for row in cache[key]:
				record = parse(row, name, users)
				if record is not None:
					found.setdefault(record["cloudId"], record)
	return list(found.values())


def _seconds(record):
	return time.mktime(time.strptime(f"{record['date']} {record['time']}", "%Y-%m-%d %H:%M:%S"))


def _sameWeighing(row, record):
	"""Return the time between a local row and a cloud record of one weighing, or None."""
	if row.get("cloudId") or row.get("kind") != "body" or row.get("unit") != "kg":
		return None
	if row.get("user") not in ("", None, record["user"]) or row.get("device") != record["device"]:
		return None
	try:
		if abs(float(row["value"]) - float(record["value"])) > _SAME_KILOGRAMS:
			return None
		apart = abs(_seconds(row) - _seconds(record))
	except (ValueError, KeyError, OverflowError):
		return None
	return apart if apart <= _SAME_SECONDS else None


def merge(rows, records):
	"""Put the records into the history rows. Return (rows, added, updated)."""
	known = {row["cloudId"] for row in rows if row.get("cloudId")}
	new = [record for record in records if record["cloudId"] not in known]
	pairs = []
	for number, record in enumerate(new):
		for index, row in enumerate(rows):
			apart = _sameWeighing(row, record)
			if apart is not None:
				pairs.append((apart, number, index))
	matched, used = {}, set()
	# The closest pairs first, so that weighings a minute apart are not mixed up.
	for _apart, number, index in sorted(pairs):
		if number not in matched and index not in used:
			matched[number] = index
			used.add(index)
	rows = [dict(row) for row in rows]
	for number, index in matched.items():
		row = rows[index]
		# The time and the note of the local row stay.
		row.update({k: v for k, v in new[number].items() if k not in ("date", "time", "note")})
	added = [record for number, record in enumerate(new) if number not in matched]
	rows += added
	rows.sort(key=lambda row: (row.get("date", ""), row.get("time", "")))
	return rows, len(added), len(matched)
@@@ END

@@@ PATCH 2/17 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Remove the TEMP import
@@@ OLD
from . import dialogs, store, xiaomi, xiaomi_cloud, xiaomi_history
@@@ NEW
from . import dialogs, store, xiaomi, xiaomi_cloud
@@@ END

@@@ PATCH 3/17 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Shared path of the sign-in
@@@ OLD
	return os.path.join(store.DATA_DIR, "xiaomiAccount.bin")
@@@ NEW
	return store.ACCOUNT_PATH
@@@ END

@@@ PATCH 4/17 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Remove the TEMP button
@@@ OLD
		# TEMP: experiment with the weighing history of the cloud.
		self.history = buttons.addButton(self, label="TEMP: test &history download")
		self.history.Bind(wx.EVT_BUTTON, self._onHistory)
@@@ NEW
@@@ END

@@@ PATCH 5/17 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Remove TEMP busy state
@@@ OLD
		if busy and (self.get.HasFocus() or self.signOut.HasFocus() or self.history.HasFocus()):
			self.list.SetFocus()
		self.get.Enable(not busy)
		self.history.Enable(not busy)
@@@ NEW
		if busy and (self.get.HasFocus() or self.signOut.HasFocus()):
			self.list.SetFocus()
		self.get.Enable(not busy)
@@@ END

@@@ PATCH 6/17 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Remove the TEMP download
@@@ OLD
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
@@@ NEW
@@@ END

@@@ PATCH 7/17 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Remove the api import
@@@ OLD
import addonHandler
import api
import gui
@@@ NEW
import addonHandler
import gui
@@@ END

@@@ PATCH 8/17 | globalPlugins/bluetoothScaleReader/store.py | Path of the saved sign-in
@@@ OLD
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
@@@ NEW
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
ACCOUNT_PATH = os.path.join(DATA_DIR, "xiaomiAccount.bin")
@@@ END

@@@ PATCH 9/17 | globalPlugins/bluetoothScaleReader/store.py | Columns of synced records
@@@ OLD
"bmr", "bodyAge", "userName")
@@@ NEW
"bmr", "bodyAge", "userName",
	"bodyScore", "waistHip", "standardWeight", "weightControl", "fatControl", "cloudId")
@@@ END

@@@ PATCH 10/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Import threading
@@@ OLD
import datetime
import os
@@@ NEW
import datetime
import os
import threading
@@@ END

@@@ PATCH 11/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Import the logger
@@@ OLD
from gui import guiHelper
@@@ NEW
from gui import guiHelper
from logHandler import log
@@@ END

@@@ PATCH 12/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Import cloud modules
@@@ OLD
from . import body, store
@@@ NEW
from . import body, store, xiaomi, xiaomi_cloud, xiaomi_history
@@@ END

@@@ PATCH 13/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Labels of synced values
@@@ OLD
		# Translators: a value of a weighing.
		("impedance50",
@@@ NEW
		# Translators: a value of a weighing.
		("bodyScore", _("Body score: {value}")),
		# Translators: a value of a weighing.
		("waistHip", _("Estimated waist-to-hip ratio: {value}")),
		# Translators: a value of a weighing.
		("standardWeight", _("Standard weight: {value} kg")),
		# Translators: a value of a weighing: kilograms to lose or gain.
		("weightControl", _("Weight control: {value} kg")),
		# Translators: a value of a weighing: kilograms of fat to lose or gain.
		("fatControl", _("Fat control: {value} kg")),
		# Translators: a value of a weighing.
		("impedance50",
@@@ END

@@@ PATCH 14/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Say where the values come from
@@@ OLD
	lines += [text.format(value=record[key]) for key, text in _detailFields() if record.get(key)]
@@@ NEW
	lines += [text.format(value=record[key]) for key, text in _detailFields() if record.get(key)]
	if record.get("cloudId"):
		# Translators: where the values of a weighing come from.
		lines.append(_("Values from Xiaomi."))
	elif record.get("bodyFat"):
		# Translators: where the values of a weighing come from.
		lines.append(_("Body values estimated by the add-on."))
@@@ END

@@@ PATCH 15/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Scales that can be synced
@@@ OLD
class HistoryDialog(_Dialog):
@@@ NEW
def _syncDevices():
	"""(name, address, users) of the Xiaomi scales that have users."""
	return [
		(d["name"], d["address"], body.users(d))
		for d in store.loadConfig()["devices"]
		if d["profile"] == xiaomi.PROFILE_ID and body.users(d)
	]


class HistoryDialog(_Dialog):
@@@ END

@@@ PATCH 16/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Sync button
@@@ OLD
		helper.addItem(buttons)
		self._finish(helper)
		self._fill(0)
@@@ NEW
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
@@@ END

@@@ PATCH 17/17 | globalPlugins/bluetoothScaleReader/dialogs.py | Sync with Xiaomi
@@@ OLD
	def _onDetails(self, evt):
@@@ NEW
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
@@@ END

