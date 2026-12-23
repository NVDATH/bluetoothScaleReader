# -*- coding: utf-8 -*-
"""Devices, notes and history. Files are replaced atomically so a failed write loses nothing."""

import csv
import json
import os
import time

import globalVars
from logHandler import log

DATA_DIR = os.path.join(globalVars.appArgs.configPath, "bluetoothScaleReader")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
FIELDS = ("date", "time", "device", "kind", "value", "unit", "note")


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


def saveConfig(config):
	_replace(CONFIG_PATH, lambda f: json.dump(config, f, ensure_ascii=False, indent=1), encoding="utf-8")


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


def addRecord(device, reading, note=""):
	now = time.localtime()
	rows = loadHistory()
	rows.append({
		"date": time.strftime("%Y-%m-%d", now),
		"time": time.strftime("%H:%M:%S", now),
		"device": device["name"],
		"kind": device["kind"],
		"value": f"{reading.value:.2f}",
		"unit": reading.unit,
		"note": note,
	})
	saveHistory(rows)
	return len(rows) - 1


def setNote(index, note):
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index]["note"] = note
		saveHistory(rows)
