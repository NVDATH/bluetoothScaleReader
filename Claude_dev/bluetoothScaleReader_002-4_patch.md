@@@ PATCH 1/8 | globalPlugins/bluetoothScaleReader/session.py | Remove TEMP: first advertisement
@@@ OLD
		if not self._everSeen:
			log.info(f"bluetoothScaleReader: TEMP first advertisement {now - self._startTime:.1f} s after start")
		self._lastSeen = now
@@@ NEW
		self._lastSeen = now
@@@ END

@@@ PATCH 2/8 | globalPlugins/bluetoothScaleReader/session.py | Remove TEMP: second packet
@@@ OLD
			first, _timer, since = self._pending
@@@ NEW
			first = self._pending[0]
@@@ END

@@@ PATCH 3/8 | globalPlugins/bluetoothScaleReader/session.py | Remove TEMP: second packet time
@@@ OLD
				log.info(f"bluetoothScaleReader: TEMP second packet {now - since:.1f} s after the first")
				self._finishWeighing
@@@ NEW
				self._finishWeighing
@@@ END

@@@ PATCH 4/8 | globalPlugins/bluetoothScaleReader/session.py | Remove TEMP: weight
@@@ OLD
		log.info(f"bluetoothScaleReader: TEMP weight {now - self._startTime:.1f} s after start")
		if "impedance" in details:
@@@ NEW
		if "impedance" in details:
@@@ END

@@@ PATCH 5/8 | globalPlugins/bluetoothScaleReader/session.py | No time in the waiting state
@@@ OLD
			self._pending = (reading, timer, now)
@@@ NEW
			self._pending = (reading, timer)
@@@ END

@@@ PATCH 6/8 | globalPlugins/bluetoothScaleReader/session.py | Comment of the waiting state
@@@ OLD
(reading, timer, time) of a weight
@@@ NEW
(reading, timer) of a weight
@@@ END

@@@ PATCH 7/8 | globalPlugins/bluetoothScaleReader/session.py | Remove TEMP: second packet missing
@@@ OLD
		if waited and second is None:
			log.info("bluetoothScaleReader: TEMP second packet not received")
		extra =
@@@ NEW
		extra =
@@@ END

@@@ PATCH 8/8 | globalPlugins/bluetoothScaleReader/session.py | Unused time
@@@ OLD
		details = reading.details or {}
		now = time.monotonic()
		if self._pending is not None:
@@@ NEW
		details = reading.details or {}
		if self._pending is not None:
@@@ END

