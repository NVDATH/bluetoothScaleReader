@@@ PATCH 1/6 | globalPlugins/bluetoothScaleReader/target.py | State of a falling value
@@@ OLD
	def reset(self):
		self.weight = None
@@@ NEW
	def reset(self):
		# The highest value of a cooling probe; None while the value has to rise.
		self.start = None
		self.weight = None
@@@ END

@@@ PATCH 2/6 | globalPlugins/bluetoothScaleReader/target.py | The bar runs down while cooling
@@@ OLD
		full = max(1, int(round(self.target * _SCALE)))
		return max(0, min(int(round(self.weight * _SCALE)), full)), full
@@@ NEW
		if self.start is None:
			full, value = self.target, self.weight
		else:
			# Full at the starting temperature, empty at the target.
			full, value = self.start - self.target, self.weight - self.target
		full = max(1, int(round(full * _SCALE)))
		return max(0, min(int(round(value * _SCALE)), full)), full
@@@ END

@@@ PATCH 3/6 | globalPlugins/bluetoothScaleReader/session.py | Which probe drives the bar
@@@ OLD
		self._sides = {}
@@@ NEW
		self._sides = {}
		self._barProbe = None  # (number, falling) of the probe the progress bar follows
@@@ END

@@@ PATCH 4/6 | globalPlugins/bluetoothScaleReader/session.py | Forget it with a new target
@@@ OLD
			self._sides.clear()
		messages = []
@@@ NEW
			self._sides.clear()
			self._barProbe = None
		messages = []
@@@ END

@@@ PATCH 5/6 | globalPlugins/bluetoothScaleReader/session.py | Aim the bar before it is drawn
@@@ OLD
		self._view.onReading(reading)
		if messages:
@@@ NEW
		if probes and target > 0:
			self._aimBar(reading.probes, target)
		self._view.onReading(reading)
		if messages:
@@@ END

@@@ PATCH 6/6 | globalPlugins/bluetoothScaleReader/session.py | Follow the probe closest to its target
@@@ OLD
	def _crossed(self, number, temperature, target):
@@@ NEW
	def _aimBar(self, temperatures, target):
		"""Point the progress bar at the waiting probe closest to the target."""
		waiting = [
			(abs(t - target), number, t)
			for number, t in enumerate(temperatures, 1) if t is not None and self._sides.get(number)
		]
		if waiting:
			_apart, number, temperature = min(waiting)
			self._barProbe = (number, self._sides[number] == 1)
		elif self._barProbe is not None and temperatures[self._barProbe[0] - 1] is not None:
			temperature = temperatures[self._barProbe[0] - 1]
		else:
			return
		self.tracker.weight = temperature
		falling = self._barProbe[1]
		start = self.tracker.start
		self.tracker.start = (temperature if start is None else max(start, temperature)) if falling else None

	def _crossed(self, number, temperature, target):
@@@ END

