# -*- coding: utf-8 -*-
"""Xiaomi S200/S400 advertisements (encrypted MiBeacon). No NVDA imports.

Frame and object layout follow Bluetooth-Devices/xiaomi-ble.
"""

from .profiles import KIND_BODY, Reading

PROFILE_ID = "xiaomiScale"
_SERVICE = "0000fe95-0000-1000-8000-00805f9b34fb"
_OBJ_S200 = 0x4E16
_OBJ_S400 = 0x6E16


def _xtime(a):
	return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _makeSbox():
	def rotate(x, n):
		return ((x << n) | (x >> (8 - n))) & 0xFF

	box = [0x63] * 256
	p = q = 1
	while True:
		p ^= _xtime(p)
		for shift in (1, 2, 4):
			q = (q ^ (q << shift)) & 0xFF
		if q & 0x80:
			q ^= 0x09
		box[p] = q ^ rotate(q, 1) ^ rotate(q, 2) ^ rotate(q, 3) ^ rotate(q, 4) ^ 0x63
		if p == 1:
			return box


_SBOX = _makeSbox()


def _roundKeys(key):
	words = [list(key[i : i + 4]) for i in range(0, 16, 4)]
	rcon = 1
	for i in range(4, 44):
		word = list(words[i - 1])
		if i % 4 == 0:
			word = [_SBOX[b] for b in word[1:] + word[:1]]
			word[0] ^= rcon
			rcon = _xtime(rcon)
		words.append([a ^ b for a, b in zip(words[i - 4], word)])
	return [sum(words[i : i + 4], []) for i in range(0, 44, 4)]


def _encryptBlock(keys, block):
	state = [b ^ k for b, k in zip(block, keys[0])]
	for number in range(1, 11):
		# SubBytes and ShiftRows; the state is stored column by column.
		state = [_SBOX[state[(i + 4 * (i % 4)) % 16]] for i in range(16)]
		if number < 10:
			mixed = []
			for c in range(0, 16, 4):
				a = state[c : c + 4]
				total = a[0] ^ a[1] ^ a[2] ^ a[3]
				mixed += [a[i] ^ total ^ _xtime(a[i] ^ a[(i + 1) % 4]) for i in range(4)]
			state = mixed
		state = [b ^ k for b, k in zip(state, keys[number])]
	return bytes(state)


def ccmDecrypt(key, nonce, data, tag, aad):
	"""AES-128-CCM. Return the plain text, or None when the tag does not match."""
	keys = _roundKeys(key)
	q = 15 - len(nonce)

	def counter(i):
		return _encryptBlock(keys, bytes([q - 1]) + nonce + i.to_bytes(q, "big"))

	plain = bytearray()
	for start in range(0, len(data), 16):
		stream = counter(start // 16 + 1)
		plain += bytes(a ^ b for a, b in zip(data[start : start + 16], stream))
	flags = (0x40 if aad else 0) | ((len(tag) - 2) // 2) << 3 | (q - 1)
	blocks = bytes([flags]) + nonce + len(plain).to_bytes(q, "big")
	if aad:
		header = len(aad).to_bytes(2, "big") + aad
		blocks += header + bytes(-len(header) % 16)
	blocks += bytes(plain) + bytes(-len(plain) % 16)
	mac = bytes(16)
	for start in range(0, len(blocks), 16):
		mac = _encryptBlock(keys, [a ^ b for a, b in zip(mac, blocks[start : start + 16])])
	expected = bytes(a ^ b for a, b in zip(mac, counter(0)))[: len(tag)]
	return bytes(plain) if expected == tag else None


class XiaomiScaleProfile:
	"""One S200 or S400 scale; decoding needs its bindkey."""

	profileId = PROFILE_ID
	kind = KIND_BODY

	def __init__(self, address, bindkey):
		"""bindkey is 32 hex characters, or "" when it cannot be read."""
		self._mac = bytes.fromhex(address.replace(":", ""))
		try:
			key = bytes.fromhex(bindkey)
		except ValueError:
			key = b""
		self._key = key if len(key) == 16 else None
		self.badKey = self._key is None

	def decode(self, manufacturerData, serviceData, serviceUuids=()):
		data = serviceData.get(_SERVICE)
		if not data or len(data) < 5 or self._key is None:
			return None
		data = bytes(data)
		control = int.from_bytes(data[0:2], "little")
		# Bit 6: has an object; bit 3: encrypted. Versions 4 and 5 only.
		if control & 0x48 != 0x48 or control >> 12 < 4:
			return None
		start = 5
		mac = self._mac
		if control & 0x10:
			mac = data[5:11][::-1]
			start = 11
			if mac != self._mac:
				return None
		if control & 0x20 and len(data) > start:
			start += 2 if data[start] & 0x20 else 1
		if len(data) < start + 10:
			return None
		nonce = mac[::-1] + data[2:5] + data[-7:-4]
		payload = ccmDecrypt(self._key, nonce, data[start:-7], data[-4:], b"\x11")
		self.badKey = payload is None
		return None if payload is None else self._reading(payload)

	def _reading(self, payload):
		index = 0
		while index + 3 <= len(payload):
			code = int.from_bytes(payload[index : index + 2], "little")
			end = index + 3 + payload[index + 2]
			body = payload[index + 3 : end]
			index = end
			if len(body) != 9 or code not in (_OBJ_S200, _OBJ_S400):
				continue
			user = body[0]
			number = int.from_bytes(body[1:5], "little")
			if code == _OBJ_S200:
				if number >= 200:
					return Reading(number / 100, "kg", True, measurementId=body.hex(), details={"user": user})
				continue
			# S400: 11 bits of weight, 7 of heart rate, 14 of impedance.
			mass = number & 0x7FF
			heart = (number >> 11) & 0x7F
			impedance = (number >> 18) / 10
			# All bits set means "no weight" on the S400 Pro.
			weight = 0 if mass == 0x7FF else mass / 10
			details = {"user": user}
			if weight >= 2:
				if 0 < heart < 127:
					details["heartRate"] = heart + 50
				if impedance:
					details["impedance"] = impedance
				return Reading(weight, "kg", True, measurementId=body.hex(), details=details)
			# The second packet of a weighing holds only the other impedance.
			if not weight and not heart and impedance:
				details["impedance"] = impedance
				return Reading(0.0, "kg", False, details=details)
		return None
