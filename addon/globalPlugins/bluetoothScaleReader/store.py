# -*- coding: utf-8 -*-
"""Devices, notes and history. Files are replaced atomically so a failed write loses nothing."""

import base64
import csv
import json
import os
import time

import globalVars
from logHandler import log

DATA_DIR = os.path.join(globalVars.appArgs.configPath, "bluetoothScaleReader")
WORKOUTS_DIR = os.path.join(DATA_DIR, "workouts")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
ACCOUNT_PATH = os.path.join(DATA_DIR, "xiaomiAccount.bin")
FIELDS = (
	"date",
	"time",
	"device",
	"kind",
	"value",
	"unit",
	"duration",
	"avg",
	"min",
	"max",
	"samples",
	"workoutFile",
	"note",
	"user",
	"heartRate",
	"impedance50",
	"impedance250",
	"bmi",
	"bodyFat",
	"fatMass",
	"leanMass",
	"muscleMass",
	"muscle",
	"skeletalMuscle",
	"waterMass",
	"water",
	"proteinMass",
	"protein",
	"bone",
	"bonePercent",
	"visceralFat",
	"bmr",
	"bodyAge",
	"userName",
	"bodyScore",
	"waistHip",
	"standardWeight",
	"weightControl",
	"fatControl",
	"cloudId",
)


def _replace(path, writer, **openArgs):
	os.makedirs(DATA_DIR, exist_ok=True)
	temp = path + ".tmp"
	with open(temp, "w", **openArgs) as f:
		writer(f)
	os.replace(temp, path)


def loadConfig():
	config = {"devices": [], "defaultDevice": "", "notes": [], "askNote": True}
	try:
		with open(CONFIG_PATH, "r", encoding="utf-8") as f:
			config.update(json.load(f))
	except FileNotFoundError:
		pass
	except (OSError, ValueError):
		log.error("bluetoothScaleReader: cannot read config.json", exc_info=True)
		# Keep the damaged file so the next save does not destroy it.
		try:
			os.replace(CONFIG_PATH, f"{CONFIG_PATH}.{int(time.time())}.bad")
		except OSError:
			pass
	return config


listeners = []  # called after the configuration was saved


def saveConfig(config):
	_replace(CONFIG_PATH, lambda f: json.dump(config, f, ensure_ascii=False, indent=1), encoding="utf-8")
	for listener in listeners:
		listener()


def protect(text):
	"""Encrypt for the current Windows user."""
	from .xiaomi_cloud import _dpapi

	return base64.b64encode(_dpapi(text.encode("utf-8"), True)).decode("ascii")


def unprotect(text):
	"""Return the text, or "" when this Windows user cannot read it."""
	from .xiaomi_cloud import _dpapi

	try:
		return _dpapi(base64.b64decode(text), False).decode("utf-8")
	except (OSError, ValueError):
		return ""


def updateDevice(address, key, value):
	config = loadConfig()
	for device in config["devices"]:
		if device["address"] == address:
			device[key] = value
			saveConfig(config)
			return


def addNote(note):
	note = note.strip()
	if not note:
		return
	config = loadConfig()
	if note not in config["notes"]:
		config["notes"].append(note)
		saveConfig(config)


def loadHistory():
	try:
		with open(HISTORY_PATH, "r", encoding="utf-8-sig", newline="") as f:
			return list(csv.DictReader(f))
	except FileNotFoundError:
		return []


def saveHistory(rows):
	def write(f):
		writer = csv.DictWriter(f, FIELDS, extrasaction="ignore")
		writer.writeheader()
		writer.writerows(rows)

	# The BOM lets Excel show Thai notes correctly.
	_replace(HISTORY_PATH, write, encoding="utf-8-sig", newline="")


def addRecord(device, reading, note="", extra=None):
	now = time.localtime()
	rows = loadHistory()
	record = {
		"date": time.strftime("%Y-%m-%d", now),
		"time": time.strftime("%H:%M:%S", now),
		"device": device["name"],
		"kind": device["kind"],
		"value": f"{reading.value:.{3 if device['kind'] == 'distance' else 2}f}",
		"unit": reading.unit,
		"duration": "",
		"avg": "",
		"min": "",
		"max": "",
		"samples": "",
		"note": note,
	}
	if extra:
		record.update(extra)
	rows.append(record)
	saveHistory(rows)
	return len(rows) - 1


def setNote(index, note):
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index]["note"] = note
		saveHistory(rows)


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
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index].update(fields)
		saveHistory(rows)


def _formatElapsed(seconds):
	seconds = max(0, int(round(seconds)))
	hours, rem = divmod(seconds, 3600)
	minutes, secs = divmod(rem, 60)
	if hours:
		return f"{hours}:{minutes:02d}:{secs:02d}"
	return f"{minutes:02d}:{secs:02d}"


def _localOffsetLabel(epochSec=None):
	localTm = time.localtime(epochSec)
	offsetSec = (
		localTm.tm_gmtoff
		if hasattr(localTm, "tm_gmtoff")
		else (-time.altzone if time.daylight and localTm.tm_isdst else -time.timezone)
	)
	sign = "+" if offsetSec >= 0 else "-"
	hours, rem = divmod(abs(int(offsetSec)), 3600)
	minutes = rem // 60
	return f"{sign}{hours:02d}:{minutes:02d}"


def saveWorkoutLog(samples, startEpoch=None):
	"""Save [(elapsed_sec, bpm), ...] with ISO 8601 UTC timestamps and local offset in header."""
	os.makedirs(WORKOUTS_DIR, exist_ok=True)
	if startEpoch is None:
		endOffset = samples[-1][0] if samples else 0
		startEpoch = time.time() - endOffset
	startLocal = time.localtime(startEpoch)
	stamp = time.strftime("%Y%m%d_%H%M%S", startLocal)
	filename = f"workout_{stamp}.csv"
	fullPath = os.path.join(WORKOUTS_DIR, filename)
	counter = 1
	while os.path.exists(fullPath):
		filename = f"workout_{stamp}_{counter}.csv"
		fullPath = os.path.join(WORKOUTS_DIR, filename)
		counter += 1

	offsetStr = _localOffsetLabel(startEpoch)
	timeCol = f"timestamp_utc ({offsetStr})"
	fieldnames = (timeCol, "elapsed", "bpm")

	def write(f):
		writer = csv.DictWriter(f, fieldnames)
		writer.writeheader()
		for elapsedSec, bpm in samples:
			secInt = max(0, int(round(elapsedSec)))
			pointEpoch = startEpoch + elapsedSec
			isoUtc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(pointEpoch))
			writer.writerow(
				{
					timeCol: isoUtc,
					"elapsed": _formatElapsed(secInt),
					"bpm": int(round(bpm)),
				},
			)

	_replace(fullPath, write, encoding="utf-8-sig", newline="")
	return filename


def deleteWorkoutLog(filename):
	if not filename:
		return
	fullPath = os.path.join(WORKOUTS_DIR, os.path.basename(filename))
	try:
		os.remove(fullPath)
	except OSError:
		pass
