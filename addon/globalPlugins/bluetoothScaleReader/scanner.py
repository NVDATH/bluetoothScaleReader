# -*- coding: utf-8 -*-
"""One listener on NVDA's shared Bluetooth LE scanner. Callbacks run on the main thread."""

import wx
from hwIo import ble
from logHandler import log


class Listener:
	def __init__(self, callback):
		self._callback = callback
		self._scanner = None
		self._startedScan = False

	def start(self):
		if ble.scanner is None:
			return False
		self._scanner = ble.scanner
		try:
			self._scanner.deviceDiscovered.register(self._onDiscovered)
			self.ensureScanning()
		except Exception:
			log.error("bluetoothScaleReader: cannot start the scan", exc_info=True)
			self.stop()
			return False
		return True

	def ensureScanning(self):
		"""NVDA shares the scanner and may stop it; start it again while we listen."""
		if self._scanner is not None and not self._scanner.isScanning:
			self._scanner.start()
			self._startedScan = True

	def stop(self):
		scanner, self._scanner = self._scanner, None
		if scanner is None:
			return
		try:
			scanner.deviceDiscovered.unregister(self._onDiscovered)
			if self._startedScan and scanner.isScanning:
				scanner.stop()
		except Exception:
			log.error("bluetoothScaleReader: cannot stop the scan", exc_info=True)
		self._startedScan = False

	def _onDiscovered(self, device, advertisementData, isNew):
		wx.CallAfter(
			self._deliver,
			(device.address or "").upper(),
			advertisementData.local_name or "",
			dict(advertisementData.manufacturer_data or {}),
			dict(advertisementData.service_data or {}),
			list(advertisementData.service_uuids or []),
			advertisementData.rssi,
			device,
		)

	def _deliver(self, *args):
		if self._scanner is not None:
			self._callback(*args)
