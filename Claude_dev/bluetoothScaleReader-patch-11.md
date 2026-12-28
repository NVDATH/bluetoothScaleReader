# Bluetooth Scale Reader patch 11: record ISO 8601 UTC timestamp with local timezone offset in header for workout logs

Files to open before applying: store.py, window.py

@@@ PATCH 1/2 | globalPlugins/bluetoothScaleReader/store.py | Save workout log with ISO 8601 UTC timestamps and local timezone offset in column header
@@@ OLD
FIELDS = ("date", "time", "device", "kind", "value", "unit", "duration", "avg", "min", "max", "samples", "workoutFile", "note")
WORKOUT_FIELDS = ("elapsed_seconds", "elapsed", "bpm")
@@@ NEW
FIELDS = ("date", "time", "device", "kind", "value", "unit", "duration", "avg", "min", "max", "samples", "workoutFile", "note")
@@@ END

@@@ PATCH 2/2 | globalPlugins/bluetoothScaleReader/store.py | Write ISO 8601 UTC timestamps (timestamp_utc (+HH:MM)) in saveWorkoutLog
@@@ OLD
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
@@@ NEW
def _localOffsetLabel(epochSec=None):
	localTm = time.localtime(epochSec)
	offsetSec = localTm.tm_gmtoff if hasattr(localTm, "tm_gmtoff") else (-time.altzone if time.daylight and localTm.tm_isdst else -time.timezone)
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
			writer.writerow({
				timeCol: isoUtc,
				"elapsed": _formatElapsed(secInt),
				"bpm": int(round(bpm)),
			})

	_replace(fullPath, write, encoding="utf-8-sig", newline="")
	return filename
@@@ END
