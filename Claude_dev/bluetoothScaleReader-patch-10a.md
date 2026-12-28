# Bluetooth Scale Reader patch 10a (store.py & dialogs.py): detailed workout CSV logs in workouts folder

Files to open before applying: store.py, dialogs.py

@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/store.py | Add WORKOUTS_DIR and detailed workout CSV schema (elapsed_seconds, elapsed, bpm)
@@@ OLD
DATA_DIR = os.path.join(globalVars.appArgs.configPath, "bluetoothScaleReader")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
FIELDS = ("date", "time", "device", "kind", "value", "unit", "duration", "avg", "min", "max", "samples", "note")
@@@ NEW
DATA_DIR = os.path.join(globalVars.appArgs.configPath, "bluetoothScaleReader")
WORKOUTS_DIR = os.path.join(DATA_DIR, "workouts")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.csv")
FIELDS = ("date", "time", "device", "kind", "value", "unit", "duration", "avg", "min", "max", "samples", "workoutFile", "note")
WORKOUT_FIELDS = ("elapsed_seconds", "elapsed", "bpm")
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/store.py | Add saveWorkoutLog and deleteWorkoutLog helpers
@@@ OLD
def updateRecord(index, **fields):
	rows = loadHistory()
	if 0 <= index < len(rows):
		rows[index].update(fields)
		saveHistory(rows)
@@@ NEW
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


def saveWorkoutLog(samples, timestamp=None):
	"""Save [(elapsed_sec, bpm), ...] to a dedicated CSV file in workouts/ and return its filename."""
	os.makedirs(WORKOUTS_DIR, exist_ok=True)
	stamp = time.strftime("%Y%m%d_%H%M%S", timestamp or time.localtime())
	filename = f"workout_{stamp}.csv"
	fullPath = os.path.join(WORKOUTS_DIR, filename)
	counter = 1
	while os.path.exists(fullPath):
		filename = f"workout_{stamp}_{counter}.csv"
		fullPath = os.path.join(WORKOUTS_DIR, filename)
		counter += 1

	def write(f):
		writer = csv.DictWriter(f, WORKOUT_FIELDS)
		writer.writeheader()
		for elapsedSec, bpm in samples:
			secInt = max(0, int(round(elapsedSec)))
			writer.writerow({
				"elapsed_seconds": secInt,
				"elapsed": _formatElapsed(secInt),
				"bpm": int(round(bpm)),
			})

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
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/dialogs.py | Delete associated detailed workout CSV file when deleting a record from HistoryDialog
@@@ OLD
		rows = store.loadHistory()
		if index < len(rows):
			del rows[index]
			try:
				store.saveHistory(rows)
			except OSError:
				self._saveError()
@@@ NEW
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
@@@ END
