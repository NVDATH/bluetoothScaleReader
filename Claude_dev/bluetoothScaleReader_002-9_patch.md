@@@ PATCH 1/4 | globalPlugins/bluetoothScaleReader/diagnostics.py | Number of attempts
@@@ OLD
_CONNECT_TIMEOUT = 20
@@@ NEW
_CONNECT_TIMEOUT = 20
_FIND_TIMEOUT = 15
_ATTEMPTS = 3
@@@ END

@@@ PATCH 2/4 | globalPlugins/bluetoothScaleReader/diagnostics.py | Wait for the device, then connect, and try again
@@@ OLD
def inspectGatt(target, seconds, cancel):
	"""Connect, list the services and record notifications. Blocks; run on a worker thread."""
	lines = []

	async def run():
		from bleak import BleakClient
		try:
			async with BleakClient(target, timeout=_CONNECT_TIMEOUT) as client:
				lines.append("connected")
				await _inspect(client, lines, seconds, cancel)
		except Exception as e:
			lines.append(f"connection failed: {type(e).__name__}: {e}")

	loop = asyncio.new_event_loop()
	try:
		loop.run_until_complete(run())
	finally:
		loop.close()
	return lines
@@@ NEW
def inspectGatt(address, seconds, cancel):
	"""Connect, list the services and record notifications. Blocks; run on a worker thread.

	Each attempt waits until the device is heard again, so that it is awake when we connect.
	"""
	lines = []

	async def attempt(number):
		from bleak import BleakClient, BleakScanner
		device = await BleakScanner.find_device_by_address(address, timeout=_FIND_TIMEOUT)
		if device is None:
			lines.append(f"attempt {number}: not heard for {_FIND_TIMEOUT} seconds")
			return False
		# Windows can hang on remembered services, so the later attempts ask the device again.
		options = {} if number == 1 else {"winrt": {"use_cached_services": False}}
		start = time.monotonic()
		connected = False
		try:
			async with BleakClient(device, timeout=_CONNECT_TIMEOUT, **options) as client:
				connected = True
				lines.append(f"connected (attempt {number})")
				await _inspect(client, lines, seconds, cancel)
		except Exception as e:
			what = "connection lost" if connected else "connection failed"
			lines.append(f"attempt {number}: {what} after {time.monotonic() - start:.1f} s: {type(e).__name__}: {e}")
		return connected

	async def run():
		for number in range(1, _ATTEMPTS + 1):
			if cancel.is_set():
				return
			try:
				if await attempt(number):
					return
			except Exception as e:
				lines.append(f"attempt {number}: {type(e).__name__}: {e}")
			await _pause(2, cancel)

	loop = asyncio.new_event_loop()
	try:
		loop.run_until_complete(run())
	finally:
		loop.close()
	return lines
@@@ END

@@@ PATCH 3/4 | globalPlugins/bluetoothScaleReader/diagnosticsDialog.py | Connect by address
@@@ OLD
diagnostics.inspectGatt(device["bleDevice"] or device["address"], _NOTIFY_SECONDS, self._cancel)
@@@ NEW
diagnostics.inspectGatt(device["address"], _NOTIFY_SECONDS, self._cancel)
@@@ END

@@@ PATCH 4/4 | globalPlugins/bluetoothScaleReader/diagnosticsDialog.py | Say how long it can take
@@@ OLD
_("Connecting to the device. This takes up to a minute. Use the device now.")
@@@ NEW
_("Connecting to the device. This can take two minutes. Keep using the device until the report is created.")
@@@ END

