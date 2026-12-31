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
	"bmi": "bmi",
	"bfp": "bodyFat",
	"bfm": "fatMass",
	"ffm": "leanMass",
	"slm": "muscleMass",
	"slp": "muscle",
	"smm": "skeletalMuscle",
	"bwm": "waterMass",
	"bwp": "water",
	"pm": "proteinMass",
	"pp": "protein",
	"bmc": "bone",
	"bmcp": "bonePercent",
	"vfl": "visceralFat",
	"bmr": "bmr",
	"ma": "bodyAge",
	"sbc": "bodyScore",
	"whr": "waistHip",
	"swt": "standardWeight",
	"heartRate": "heartRate",
}


def _request(session, region, model, before):
	if region == "cn":
		path = "/eco/scale/getData"
		payload = {
			"param": {"endTime": 1, "beginTime": before},
			"model": model,
			"uid": int(session.userId),
			"did": 0,
		}
	else:
		path = "/eco/common/scale/getUserDataByPage"
		payload = {
			"endTime": 1,
			"beginTime": before,
			"model": model,
			"uid": session.userId,
			"did": 0,
			"accountId": 0,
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
	scales = [
		d for d in session.devices() if xiaomi_cloud.is_scale(d) or str(d.get("did", "")).startswith("blt.")
	]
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
