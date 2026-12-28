# Bluetooth Scale Reader patch 3: accept bleDevice argument in AddDeviceDialog._onData and fix GATT connection

Files to open before applying: dialogs.py, session.py

@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/dialogs.py | Accept optional bleDevice argument from scanner callback in AddDeviceDialog._onData
@@@ OLD
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi):
		if not self.IsModal() or address in self._known:
@@@ NEW
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if not self.IsModal() or address in self._known:
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/session.py | Add threading import for dedicated BLE asyncio worker thread
@@@ OLD
import asyncio

from bleak import BleakClient
@@@ NEW
import asyncio
import threading

from bleak import BleakClient
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/session.py | Run BleakClient on a dedicated asyncio thread and fall back to MAC address if needed
@@@ OLD
	def _closeGatt(self):
		stopEv, self._gattStopEvent = self._gattStopEvent, None
		fut, self._gattFuture = self._gattFuture, None
		self._connecting = False
		if stopEv is not None:
			try:
				loop = stopEv._loop
				loop.call_soon_threadsafe(stopEv.set)
			except Exception:
				pass
		if fut is not None and not fut.done():
			try:
				fut.cancel()
			except Exception:
				pass

	def _getAsyncLoop(self):
		try:
			import _asyncioEventLoop
			if getattr(_asyncioEventLoop, "loop", None) is not None:
				return _asyncioEventLoop.loop
		except Exception:
			pass
		from hwIo import ble
		scanner = ble.scanner
		for attr in ("_loop", "loop"):
			loop = getattr(scanner, attr, None)
			if loop is not None:
				return loop
		return None

	def _connectHeartRate(self, bleDevice):
		if self._connecting or self._gattFuture is not None or self._timer is None:
			return
		loop = self._getAsyncLoop()
		if loop is None:
			log.error("bluetoothScaleReader: cannot find NVDA asyncio event loop for GATT")
			return
		self._connecting = True
		stopEv = asyncio.Event()
		stopEv._loop = loop
		self._gattStopEvent = stopEv
		self._gattFuture = asyncio.run_coroutine_threadsafe(
			self._runHeartRateClient(bleDevice, stopEv), loop
		)

	async def _runHeartRateClient(self, bleDevice, stopEv):
		try:
			async with BleakClient(bleDevice) as client:
				self._connecting = False
				await client.start_notify(self._profile.CHAR_UUID, self._onGattNotify)
				await stopEv.wait()
				try:
					await client.stop_notify(self._profile.CHAR_UUID)
				except Exception:
					pass
		except asyncio.CancelledError:
			pass
		except Exception:
			log.error("bluetoothScaleReader: GATT connection failed", exc_info=True)
		finally:
			wx.CallAfter(self._onGattClosed)

	def _onGattClosed(self):
		self._connecting = False
		self._gattFuture = None
		self._gattStopEvent = None

	def _onGattNotify(self, sender, data):
		wx.CallAfter(self._handleHeartRateData, bytes(data))

	def _handleHeartRateData(self, data):
		if self._timer is None:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decodeCharacteristic(data)
		if reading is None:
			return
		self._processContinuousReading(reading, now)

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None or address != self.device["address"]:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		if self._profile.kind == KIND_HEART:
			if bleDevice is not None:
				self._connectHeartRate(bleDevice)
			return
@@@ NEW
	def _closeGatt(self):
		stopEv, self._gattStopEvent = self._gattStopEvent, None
		loop, self._gattFuture = self._gattFuture, None
		self._connecting = False
		if stopEv is not None and loop is not None:
			try:
				loop.call_soon_threadsafe(stopEv.set)
			except Exception:
				pass

	def _connectHeartRate(self, target):
		if self._connecting or self._gattFuture is not None or self._timer is None:
			return
		self._connecting = True
		threading.Thread(
			target=self._gattWorker,
			args=(target,),
			name="BluetoothScaleReaderGATT",
			daemon=True,
		).start()

	def _gattWorker(self, target):
		loop = asyncio.new_event_loop()
		asyncio.set_event_loop(loop)
		stopEv = asyncio.Event()
		self._gattStopEvent = stopEv
		self._gattFuture = loop
		try:
			loop.run_until_complete(self._runHeartRateClient(target, stopEv))
		finally:
			try:
				loop.close()
			except Exception:
				pass
			wx.CallAfter(self._onGattClosed)

	async def _runHeartRateClient(self, target, stopEv):
		try:
			async with BleakClient(target, timeout=15.0) as client:
				self._connecting = False
				await client.start_notify(self._profile.CHAR_UUID, self._onGattNotify)
				await stopEv.wait()
				try:
					await client.stop_notify(self._profile.CHAR_UUID)
				except Exception:
					pass
		except asyncio.CancelledError:
			pass
		except Exception:
			log.error("bluetoothScaleReader: GATT connection failed", exc_info=True)

	def _onGattClosed(self):
		self._connecting = False
		self._gattFuture = None
		self._gattStopEvent = None

	def _onGattNotify(self, sender, data):
		wx.CallAfter(self._handleHeartRateData, bytes(data))

	def _handleHeartRateData(self, data):
		if self._timer is None:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decodeCharacteristic(data)
		if reading is None:
			return
		self._processContinuousReading(reading, now)

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None or address != self.device["address"]:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		if self._profile.kind == KIND_HEART:
			self._connectHeartRate(bleDevice if bleDevice is not None else address)
			return
@@@ END
