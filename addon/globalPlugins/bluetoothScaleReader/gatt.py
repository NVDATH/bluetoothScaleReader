# -*- coding: utf-8 -*-
"""Notifications of one characteristic, on a worker thread. Callbacks run on the main thread."""

import asyncio
import threading

import wx
from logHandler import log


class NotifyConnection:
	def __init__(self, target, characteristic, callback, onConnected=None):
		self._onConnected = onConnected
		self._target = target
		self._characteristic = characteristic
		self._callback = callback
		# Set from the main thread and polled by the worker, so an early close is not lost.
		self._closing = threading.Event()
		self.finished = False
		threading.Thread(target=self._run, name="BluetoothScaleReaderNotify", daemon=True).start()

	def close(self):
		self._closing.set()

	def _run(self):
		loop = asyncio.new_event_loop()
		try:
			loop.run_until_complete(self._listen())
		except Exception:
			log.error("bluetoothScaleReader: connection failed", exc_info=True)
		finally:
			loop.close()
			self.finished = True

	async def _listen(self):
		from bleak import BleakClient

		def onData(sender, data):
			wx.CallAfter(self._deliver, bytes(data))

		async with BleakClient(self._target, timeout=15) as client:
			if self._closing.is_set():
				return
			await client.start_notify(self._characteristic, onData)
			if self._onConnected is not None:
				wx.CallAfter(self._deliverConnected)
			while not self._closing.is_set() and client.is_connected:
				await asyncio.sleep(0.2)

	def _deliverConnected(self):
		if not self._closing.is_set():
			self._onConnected()

	def _deliver(self, data):
		if not self._closing.is_set():
			self._callback(data)
