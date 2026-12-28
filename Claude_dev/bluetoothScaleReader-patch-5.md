# Bluetooth Scale Reader patch 5: read Heart Rate directly from BLE Advertisement (Manufacturer/Service Data) when available and fix address matching

Files to open before applying: profiles.py, session.py

@@@ PATCH 1/2 | globalPlugins/bluetoothScaleReader/profiles.py | Extract real-time BPM directly from Heart Rate BLE Advertisement (serviceData 180D/2A37 or manufacturerData)
@@@ OLD
class HeartRateProfile:
	"""Standard Bluetooth Heart Rate Monitor (0x180D), including Wear OS apps."""

	profileId = "heartRate"
	kind = KIND_HEART
	SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
	CHAR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		uuids = [u.lower() for u in serviceUuids]
		if self.SERVICE_UUID in uuids or "180d" in uuids or self.SERVICE_UUID in serviceData:
			return Reading(0.0, "bpm", False)
		return None

	def decodeCharacteristic(self, data):
		if not data or len(data) < 2:
			return None
		flags = data[0]
		if flags & 0x01:
			if len(data) < 3:
				return None
			bpm = int.from_bytes(data[1:3], "little")
		else:
			bpm = data[1]
		return Reading(float(bpm), "bpm", bpm > 0)
@@@ NEW
class HeartRateProfile:
	"""Standard Bluetooth Heart Rate Monitor (0x180D), including Wear OS apps."""

	profileId = "heartRate"
	kind = KIND_HEART
	SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
	CHAR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		for uuidKey in (self.SERVICE_UUID, self.CHAR_UUID):
			raw = serviceData.get(uuidKey)
			if raw:
				if len(raw) == 1 and raw[0] > 0:
					return Reading(float(raw[0]), "bpm", True)
				reading = self.decodeCharacteristic(raw)
				if reading is not None:
					return reading
		uuids = [u.lower() for u in serviceUuids]
		if self.SERVICE_UUID in uuids or "180d" in uuids or self.SERVICE_UUID in serviceData:
			return Reading(0.0, "bpm", False)
		return None

	def decodeCharacteristic(self, data):
		if not data or len(data) < 2:
			return None
		flags = data[0]
		if flags & 0x01:
			if len(data) < 3:
				return None
			bpm = int.from_bytes(data[1:3], "little")
		else:
			bpm = data[1]
		return Reading(float(bpm), "bpm", bpm > 0)
@@@ END

@@@ PATCH 2/2 | globalPlugins/bluetoothScaleReader/session.py | Match device by 180D UUID if Wear OS rotates BLE MAC address, read advertised BPM immediately, and connect GATT
@@@ OLD
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None or address != self.device["address"]:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		if self._profile.kind == KIND_HEART:
			self._connectHeartRate(address)
			return
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
@@@ NEW
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None:
			return
		now = time.monotonic()
		if self._profile.kind == KIND_HEART:
			reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
			if address != self.device["address"] and reading is None:
				return
			self._lastSeen = now
			self._everSeen = True
			if reading is not None and reading.stable and reading.value > 0:
				self._processContinuousReading(reading, now)
			self._connectHeartRate(address)
			return
		if address != self.device["address"]:
			return
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
@@@ END
