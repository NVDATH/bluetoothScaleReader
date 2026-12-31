# -*- coding: utf-8 -*-
"""When the target is reached or passed. Pure logic, no NVDA imports."""

_SCALE = 10  # the progress bar takes integers; keep one decimal of a gram


class TargetTracker:
	def __init__(self):
		self.target = 0.0  # 0 means no target
		self.tolerance = 2.0
		self.reset()

	def reset(self):
		# The highest value of a cooling probe; None while the value has to rise.
		self.start = None
		self.weight = None
		self._reached = False
		self._over = None

	def update(self, weight, stable):
		"""Take a reading. Return "reached", "over" or None."""
		self.weight = weight
		if self.target <= 0:
			return None
		difference = weight - self.target
		# Re-arm only after clearly leaving the range, so a wobble at the edge is not repeated.
		if abs(difference) > self.tolerance * 2:
			self._reached = False
		if not stable:
			return None
		if abs(difference) <= self.tolerance:
			self._over = None
			if self._reached:
				return None
			self._reached = True
			return "reached"
		if difference > 0:
			if weight == self._over:
				return None
			self._over = weight
			return "over"
		self._over = None
		return None

	def gauge(self):
		"""Return (value, range) for the progress bar, or None without a target or weight."""
		if self.target <= 0 or self.weight is None:
			return None
		if self.start is None:
			full, value = self.target, self.weight
		else:
			# Full at the starting temperature, empty at the target.
			full, value = self.start - self.target, self.weight - self.target
		full = max(1, int(round(full * _SCALE)))
		return max(0, min(int(round(value * _SCALE)), full)), full

	def percent(self):
		if self.target <= 0 or self.weight is None:
			return None
		return int(round(self.weight * 100 / self.target))
