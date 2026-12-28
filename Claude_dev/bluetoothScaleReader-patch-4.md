# Bluetooth Scale Reader patch 4: fix MAC address fallback and add detailed GATT diagnostics for Heart Rate

Files to open before applying: session.py

@@@ PATCH 1/2 | globalPlugins/bluetoothScaleReader/session.py | Pass MAC address string instead of BLEDevice across threads and log connection progress
@@@ OLD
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
@@@ NEW
	def _connectHeartRate(self, address):
		if self._connecting or self._gattFuture is not None or self._timer is None:
			return
		self._connecting = True
		log.info(f"bluetoothScaleReader: starting GATT connection to {address}")
		threading.Thread(
			target=self._gattWorker,
			args=(address,),
			name="BluetoothScaleReaderGATT",
			daemon=True,
		).start()

	def _gattWorker(self, address):
		loop = asyncio.new_event_loop()
		asyncio.set_event_loop(loop)
		stopEv = asyncio.Event()
		self._gattStopEvent = stopEv
		self._gattFuture = loop
		try:
			loop.run_until_complete(self._runHeartRateClient(address, stopEv))
		finally:
			try:
				loop.close()
			except Exception:
				pass
			wx.CallAfter(self._onGattClosed)

	async def _runHeartRateClient(self, address, stopEv):
		from bleak import BleakScanner
		try:
			device = await BleakScanner.find_device_by_address(address, timeout=10.0)
			if device is None:
				log.warning(f"bluetoothScaleReader: device {address} not found by BleakScanner")
				return
			log.info(f"bluetoothScaleReader: found {address}, connecting BleakClient...")
			async with BleakClient(device, timeout=15.0) as client:
				self._connecting = False
				log.info(f"bluetoothScaleReader: connected to {address}, subscribing to {self._profile.CHAR_UUID}")
				wx.CallAfter(ui.message, _("Connected."))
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
@@@ END

@@@ PATCH 2/2 | globalPlugins/bluetoothScaleReader/session.py | Pass MAC address string to _connectHeartRate and prevent premature timeout while GATT is connected
@@@ OLD
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None or address != self.device["address"]:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		if self._profile.kind == KIND_HEART:
			self._connectHeartRate(bleDevice if bleDevice is not None else address)
			return
@@@ NEW
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
		if self._timer is None or address != self.device["address"]:
			return
		now = time.monotonic()
		self._lastSeen = now
		self._everSeen = True
		if self._profile.kind == KIND_HEART:
			self._connectHeartRate(address)
			return
@@@ END
