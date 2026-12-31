@@@ PATCH 1/29 | globalPlugins/bluetoothScaleReader/profiles.py | Extra values of a reading
@@@ OLD
	probes: tuple = ()  # thermometer: temperature of each probe, None when unplugged
@@@ NEW
	probes: tuple = ()  # thermometer: temperature of each probe, None when unplugged
	details: dict = None  # other values the device sent with this one
@@@ END

@@@ PATCH 2/29 | globalPlugins/bluetoothScaleReader/xiaomi.py | Read every value of the scale
@@@ OLD
	def _reading(self, payload):
		index = 0
		while index + 3 <= len(payload):
			code = int.from_bytes(payload[index:index + 2], "little")
			end = index + 3 + payload[index + 2]
			body = payload[index + 3:end]
			index = end
			if len(body) != 9:
				continue
			number = int.from_bytes(body[1:5], "little")
			if code == _OBJ_S200:
				weight = number / 100
			elif code == _OBJ_S400:
				mass = number & 0x7FF
				# All bits set means "no weight" on the S400 Pro.
				weight = 0 if mass == 0x7FF else mass / 10
			else:
				continue
			if weight >= 2:
				return Reading(weight, "kg", True, measurementId=body.hex())
		return None
@@@ NEW
	def _reading(self, payload):
		index = 0
		while index + 3 <= len(payload):
			code = int.from_bytes(payload[index:index + 2], "little")
			end = index + 3 + payload[index + 2]
			body = payload[index + 3:end]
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
@@@ END

@@@ PATCH 3/29 | globalPlugins/bluetoothScaleReader/session.py | Import body composition
@@@ OLD
from . import custom, gatt, store, xiaomi
@@@ NEW
from . import body, custom, gatt, store, xiaomi
@@@ END

@@@ PATCH 4/29 | globalPlugins/bluetoothScaleReader/session.py | Wait time for the second packet
@@@ OLD
_FIRST_SIGNAL_TIMEOUT = 60
@@@ NEW
_FIRST_SIGNAL_TIMEOUT = 60
_SECOND_PACKET_MS = 8000
@@@ END

@@@ PATCH 5/29 | globalPlugins/bluetoothScaleReader/session.py | State of a waiting weighing
@@@ OLD
		self._warnedProbe = False

	@property
@@@ NEW
		self._warnedProbe = False
		# (reading, timer) of a weight that waits for its second impedance.
		self._pending = None

	@property
@@@ END

@@@ PATCH 6/29 | globalPlugins/bluetoothScaleReader/session.py | Cancel the wait when stopping
@@@ OLD
		self._timer.Stop()
		self._timer = None
		self._listener.stop()
@@@ NEW
		self._timer.Stop()
		self._timer = None
		if self._pending is not None:
			self._pending[1].Stop()
			self._pending = None
		self._listener.stop()
@@@ END

@@@ PATCH 7/29 | globalPlugins/bluetoothScaleReader/session.py | Body readings in their own method
@@@ OLD
			if reading.stable and not reading.removed:
				self._finishWeighing(reading)
			return
@@@ NEW
			self._onBodyReading(reading)
			return
@@@ END

@@@ PATCH 8/29 | globalPlugins/bluetoothScaleReader/session.py | Collect both packets of a weighing
@@@ OLD
	def _finishWeighing(self, reading):
		# The scale keeps advertising the previous result, so skip one that was already saved.
		config = store.loadConfig()
		stored = next((d for d in config["devices"] if d["address"] == self.device["address"]), None)
		if stored is not None and reading.measurementId == stored.get("lastMeasurement"):
			return
@@@ NEW
	def _isSaved(self, reading):
		"""The scale keeps advertising the previous result."""
		stored = next(
			(d for d in store.loadConfig()["devices"] if d["address"] == self.device["address"]), None)
		return stored is not None and reading.measurementId == stored.get("lastMeasurement")

	def _onBodyReading(self, reading):
		details = reading.details or {}
		if self._pending is not None:
			first = self._pending[0]
			if not reading.stable and "impedance" in details and details["user"] == first.details["user"]:
				self._finishWeighing(first, details["impedance"])
			return
		if not reading.stable or reading.removed or self._isSaved(reading):
			return
		if "impedance" in details:
			self._pending = (reading, wx.CallLater(_SECOND_PACKET_MS, self._finishWeighing, reading))
			return
		self._finishWeighing(reading)

	def _values(self, reading, second):
		"""The history fields beside the weight."""
		details = reading.details or {}
		values = {key: details[key] for key in ("user", "heartRate") if key in details}
		impedances = [z for z in (details.get("impedance"), second) if z]
		if impedances:
			values["impedance50"] = max(impedances)
		if len(impedances) > 1:
			values["impedance250"] = min(impedances)
		profile = self.device.get("bodyProfile")
		if profile and reading.unit == "kg":
			try:
				values.update(body.compute(profile, reading.value, impedances, datetime.date.today()))
			except (KeyError, ValueError, ZeroDivisionError):
				log.error("bluetoothScaleReader: cannot compute body composition", exc_info=True)
		return values

	def _finishWeighing(self, reading, second=None):
		if self._timer is None:
			return
		# The scale keeps advertising the previous result, so skip one that was already saved.
		config = store.loadConfig()
		stored = next((d for d in config["devices"] if d["address"] == self.device["address"]), None)
		if stored is not None and reading.measurementId == stored.get("lastMeasurement"):
			return
		extra = self._values(reading, second)
		spoken = [formatReading(reading.value, reading.unit)]
		if "heartRate" in extra:
			# Translators: heart rate measured while weighing.
			spoken.append(_("heart rate {value}").format(value=extra["heartRate"]))
		if "bodyFat" in extra:
			# Translators: body fat percentage after weighing.
			spoken.append(_("body fat {value} percent").format(value=extra["bodyFat"]))
@@@ END

@@@ PATCH 9/29 | globalPlugins/bluetoothScaleReader/session.py | Speak and store the values
@@@ OLD
		self.stop(formatReading(reading.value, reading.unit))
		try:
@@@ NEW
		self.stop(", ".join(spoken))
		try:
@@@ END

@@@ PATCH 10/29 | globalPlugins/bluetoothScaleReader/session.py | Store the extra values
@@@ OLD
			index = store.addRecord(self.device, reading)
@@@ NEW
			index = store.addRecord(self.device, reading, extra=extra)
@@@ END

@@@ PATCH 11/29 | globalPlugins/bluetoothScaleReader/session.py | No timeout while waiting
@@@ OLD
			if now - self._startTime >= _BODY_TIMEOUT:
@@@ NEW
			if now - self._startTime >= _BODY_TIMEOUT and self._pending is None:
@@@ END

@@@ PATCH 12/29 | globalPlugins/bluetoothScaleReader/session.py | Import datetime and log
@@@ OLD
import time

import addonHandler
@@@ NEW
import datetime
import time

import addonHandler
@@@ END

@@@ PATCH 13/29 | globalPlugins/bluetoothScaleReader/store.py | New history columns
@@@ OLD
"samples", "workoutFile", "note")
@@@ NEW
"samples", "workoutFile", "note",
	"user", "heartRate", "impedance50", "impedance250", "bmi", "bodyFat", "fatMass", "leanMass",
	"muscleMass", "muscle", "skeletalMuscle", "waterMass", "water", "proteinMass", "protein",
	"bone", "bonePercent", "visceralFat", "bmr", "bodyAge")
@@@ END

@@@ PATCH 14/29 | globalPlugins/bluetoothScaleReader/profiles.py | S400 was tested
@@@ OLD
_TESTED = {"miScale", "reflex", "heartRate"}
@@@ NEW
_TESTED = {"miScale", "reflex", "heartRate", "xiaomiScale"}
@@@ END

@@@ PATCH 15/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Import datetime
@@@ OLD
import os
from collections import Counter
@@@ NEW
import datetime
import os
from collections import Counter
@@@ END

@@@ PATCH 16/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Import body
@@@ OLD
from . import store
@@@ NEW
from . import body, store
@@@ END

@@@ PATCH 17/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Lines of one record and the body profile dialog
@@@ OLD
def showModal(dialog):
@@@ NEW
def _detailFields():
	"""(history field, text with {value})."""
	return (
		# Translators: a value of a weighing.
		("user", _("User number on the scale: {value}")),
		# Translators: a value of a weighing.
		("heartRate", _("Heart rate: {value} bpm")),
		# Translators: a value of a weighing.
		("bmi", _("BMI: {value}")),
		# Translators: a value of a weighing.
		("bodyFat", _("Body fat: {value} %")),
		# Translators: a value of a weighing.
		("fatMass", _("Fat mass: {value} kg")),
		# Translators: a value of a weighing.
		("leanMass", _("Fat-free weight: {value} kg")),
		# Translators: a value of a weighing.
		("muscleMass", _("Muscle mass: {value} kg")),
		# Translators: a value of a weighing.
		("muscle", _("Muscle percentage: {value} %")),
		# Translators: a value of a weighing.
		("skeletalMuscle", _("Skeletal muscle mass: {value} kg")),
		# Translators: a value of a weighing.
		("waterMass", _("Body water mass: {value} kg")),
		# Translators: a value of a weighing.
		("water", _("Body water: {value} %")),
		# Translators: a value of a weighing.
		("proteinMass", _("Protein mass: {value} kg")),
		# Translators: a value of a weighing.
		("protein", _("Protein: {value} %")),
		# Translators: a value of a weighing.
		("bone", _("Bone mineral content: {value} kg")),
		# Translators: a value of a weighing.
		("bonePercent", _("Bone mineral percentage: {value} %")),
		# Translators: a value of a weighing.
		("visceralFat", _("Visceral fat rating: {value}")),
		# Translators: a value of a weighing.
		("bmr", _("Basal metabolic rate: {value} kcal")),
		# Translators: a value of a weighing.
		("bodyAge", _("Body age: {value}")),
		# Translators: a value of a weighing.
		("impedance50", _("Impedance at 50 kHz: {value} ohms")),
		# Translators: a value of a weighing.
		("impedance250", _("Impedance at 250 kHz: {value} ohms")),
	)


def detailLines(record):
	"""Every value of a history record as text, the weight first."""
	lines = [formatReading(record["value"], record["unit"])]
	lines += [text.format(value=record[key]) for key, text in _detailFields() if record.get(key)]
	return lines


class DetailsDialog(wx.Dialog):
	def __init__(self, parent, record):
		# Translators: title of the dialog with all values of one record.
		super().__init__(parent, title=_("Details"))
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		text = helper.addLabeledControl(
			# Translators: label of the read-only field with all values of one record.
			_("&Values:"), wx.TextCtrl, style=wx.TE_MULTILINE | wx.TE_READONLY, size=(380, 260),
			value="\n".join([f"{record['date']} {record['time']}"] + detailLines(record)))
		close = helper.addItem(wx.Button(self, wx.ID_CLOSE, label=_close()))
		close.Bind(wx.EVT_BUTTON, lambda evt: self.EndModal(wx.ID_CLOSE))
		self.SetEscapeId(wx.ID_CLOSE)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(helper.sizer, border=guiHelper.BORDER_FOR_DIALOGS, flag=wx.ALL)
		self.SetSizerAndFit(sizer)
		self.CentreOnScreen()
		text.SetFocus()


def showModal(dialog):
@@@ END

@@@ PATCH 18/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Body profile dialog
@@@ OLD
class NoteDialog(_Dialog):
@@@ NEW
class BodyProfileDialog(_Dialog):
	"""Height, birth date and sex, needed to compute body composition."""

	def __init__(self, parent, profile):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Body profile"))
		self.profile = None
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.height = helper.addLabeledControl(
			# Translators: label of a field.
			_("&Height in centimeters (empty to remove the profile):"), wx.TextCtrl,
			value=str(profile.get("height", "")))
		self.birth = helper.addLabeledControl(
			# Translators: label of a field. The year is in the Christian era, for example 1990-12-31.
			_("&Birth date (year-month-day):"), wx.TextCtrl, value=profile.get("birth", ""))
		# Translators: a choice of sex, used by the body composition formulas.
		self.sex = helper.addLabeledControl(_("&Sex:"), wx.Choice, choices=[
			# Translators: a sex.
			_("Male"),
			# Translators: a sex.
			_("Female"),
		])
		self.sex.SetSelection(1 if profile.get("sex") == body.Gender.FEMALE else 0)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.height.SetFocus()

	def _onOk(self, evt):
		height = self.height.GetValue().strip()
		if not height:
			self.profile = {}
			self.EndModal(wx.ID_OK)
			return
		birth = self.birth.GetValue().strip()
		try:
			centimeters = float(height.replace(",", "."))
			years = body.age(birth, datetime.date.today())
		except ValueError:
			centimeters = years = 0
		if not 90 <= centimeters <= 250 or not 6 <= years <= 100:
			# Translators: an error in the Body profile dialog.
			gui.messageBox(_("Enter a height from 90 to 250 and a birth date such as 1990-12-31."),
				self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
			return
		self.profile = {
			"height": centimeters,
			"birth": birth,
			"sex": body.Gender.FEMALE if self.sex.GetSelection() == 1 else body.Gender.MALE,
		}
		self.EndModal(wx.ID_OK)


class NoteDialog(_Dialog):
@@@ END

@@@ PATCH 19/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Details button in History
@@@ OLD
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
@@@ NEW
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that shows all values of a history record.
		self.details = buttons.addButton(self, label=_("Deta&ils..."))
		self.details.Bind(wx.EVT_BUTTON, self._onDetails)
@@@ END

@@@ PATCH 20/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Enable Details with the other buttons
@@@ OLD
		self.edit.Enable(hasItems)
@@@ NEW
		self.edit.Enable(hasItems)
		self.details.Enable(hasItems)
@@@ END

@@@ PATCH 21/29 | globalPlugins/bluetoothScaleReader/dialogs.py | Open the details
@@@ OLD
	def _onEdit(self, evt):
@@@ NEW
	def _onDetails(self, evt):
		selected = self._selected()
		if selected is None:
			return
		with DetailsDialog(self, self._rows[selected[1]]) as dialog:
			dialog.ShowModal()

	def _onEdit(self, evt):
@@@ END

@@@ PATCH 22/29 | globalPlugins/bluetoothScaleReader/settings.py | Body profile button
@@@ OLD
		helper.addItem(buttons)
		self.askNote
@@@ NEW
		# Translators: a button that sets height, birth date and sex for body composition.
		self.body = buttons.addButton(self, label=_("&Body profile..."))
		self.body.Bind(wx.EVT_BUTTON, self._onBodyProfile)
		helper.addItem(buttons)
		self.askNote
@@@ END

@@@ PATCH 23/29 | globalPlugins/bluetoothScaleReader/settings.py | Enable it for Xiaomi scales
@@@ OLD
		self.makeDefault.Enable(self._index() is not None)
@@@ NEW
		index = self._index()
		self.makeDefault.Enable(index is not None)
		self.body.Enable(index is not None and self._devices[index]["profile"] == xiaomi.PROFILE_ID)

	def _onBodyProfile(self, evt):
		index = self._index()
		if index is None or self._devices[index]["profile"] != xiaomi.PROFILE_ID:
			return
		with dialogs.BodyProfileDialog(self, self._devices[index].get("bodyProfile", {})) as dialog:
			if dialog.ShowModal() == wx.ID_OK:
				self._devices[index]["bodyProfile"] = dialog.profile
		self.list.SetFocus()
@@@ END

@@@ PATCH 24/29 | globalPlugins/bluetoothScaleReader/settings.py | Keep the profile when the scale is added again
@@@ OLD
			index = addresses.index(device["address"])
			self._devices[index] = device
@@@ NEW
			index = addresses.index(device["address"])
			if "bodyProfile" in self._devices[index]:
				device["bodyProfile"] = self._devices[index]["bodyProfile"]
			self._devices[index] = device
@@@ END

@@@ PATCH 25/29 | globalPlugins/bluetoothScaleReader/settings.py | Body profile in the context menu
@@@ OLD
		add(_("Set as defaul&t"), self._toggleDefault, check=isDefault)
@@@ NEW
		add(_("Set as defaul&t"), self._toggleDefault, check=isDefault)
		if self._devices[index]["profile"] == xiaomi.PROFILE_ID:
			# Translators: a menu item of the list of saved scales.
			add(_("&Body profile..."), lambda: self._onBodyProfile(None))
@@@ END

@@@ PATCH 26/29 | globalPlugins/bluetoothScaleReader/settings.py | Import the Xiaomi id
@@@ OLD
from . import diagnosticsDialog, dialogs, store, xiaomiDialog
@@@ NEW
from . import diagnosticsDialog, dialogs, store, xiaomi, xiaomiDialog
@@@ END

@@@ PATCH 27/29 | globalPlugins/bluetoothScaleReader/window.py | Show every value after weighing
@@@ OLD
		self._record = store.loadHistory()[index]
		self._show(formatReading(reading.value, reading.unit))
@@@ NEW
		self._record = store.loadHistory()[index]
		self._show("\n".join(dialogs.detailLines(self._record)))
@@@ END

@@@ PATCH 28/29 | globalPlugins/bluetoothScaleReader/session.py | Import the logger
@@@ OLD
import ui
import wx
@@@ NEW
import ui
import wx
from logHandler import log
@@@ END

@@@ PATCH 29/29 | globalPlugins/bluetoothScaleReader/body.py | New body composition module
@@@ FILE
# -*- coding: utf-8 -*-
"""Body composition of the Xiaomi S400. No NVDA imports.

The formulas are copied from metrics/xiaomi_home.py of dckiller51/bodymiscale
(Apache License 2.0), reverse engineered by RX14 from the scale firmware.
z50 is the larger impedance, z250 the smaller one.
"""

import datetime
from collections.abc import Mapping
from math import ceil, floor, sqrt


class Gender:
	FEMALE = "female"
	MALE = "male"


# Body fat coefficients: height, weight, age, z50, constant.
_BODY_FAT_COEFFS: Mapping[Gender, tuple[float, float, float, float, float]] = {
	Gender.FEMALE: (-0.3332, 0.7509, 0.0196, 0.0072, 22.7193),
	Gender.MALE: (-0.3315, 0.6216, 0.0183, 0.0085, 22.554),
}

# Regression coefficients (times 1e6): h, w, z50, z250, √h, √w, √z50, √z250, constant.
_WATER = (
	2935892,
	149065,
	-468183,
	589094,
	-63286091,
	-778045,
	23941529,
	-29784715,
	424044966,
)
_BONE = (
	118543,
	26106,
	-45544,
	48749,
	-2271994,
	-155662,
	2151182,
	-2248649,
	12272558,
)
_SOLIDS = (
	160696,
	28769,
	-60093,
	65412,
	-3163648,
	-169504,
	2860478,
	-3043837,
	18045896,
)
_SKELETAL_MUSCLE = (
	2475795,
	118673,
	-457174,
	556218,
	-53616294,
	-574893,
	23989719,
	-28648257,
	352065003,
)
_VISCERAL_FAT = (
	-1849883,
	424124,
	366784,
	-455322,
	39648934,
	-359012,
	-20035428,
	24213934,
	-265509571,
)


def _round_01(x: float) -> float:
	return (floor(x * 10.0 + 0.5) if x >= 0 else ceil(x * 10.0 - 0.5)) / 10.0


def _regression(
	k: tuple[float, ...], h: float, w: float, z50: float, z250: float
) -> float:
	return (
		k[0] * h
		+ k[1] * w
		+ k[2] * z50
		+ k[3] * z250
		+ k[4] * sqrt(h)
		+ k[5] * sqrt(w)
		+ k[6] * sqrt(z50)
		+ k[7] * sqrt(z250)
		+ k[8]
	) / 1e6


def _clamp(value: float, low: float, high: float) -> float:
	return max(low, min(high, value))


# Reference bands for body age: BMI (mid, low, high) by sex for ages 6..17,
# then adults; only the mid value is used.
_BMI_MID: Mapping[Gender, tuple[float, ...]] = {
	Gender.FEMALE: (
		14.95,
		15.15,
		15.4,
		15.85,
		16.35,
		17.0,
		17.75,
		18.5,
		19.25,
		19.9,
		20.3,
		20.65,
		21.0,
	),
	Gender.MALE: (
		15.0,
		15.2,
		15.45,
		15.8,
		16.25,
		16.75,
		17.35,
		18.0,
		18.75,
		19.5,
		20.2,
		20.75,
		22.0,
	),
}
# Reference body fat (mid value): fixed for men, by age 6..13 then adult for women.
_BFP_MID_MALE = 15.0
_BFP_MID_FEMALE = (16.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0)
_BFP_MID_FEMALE_ADULT = 23.0
# Body age weights for (weight - standard weight), (BMR - reference BMR),
# (fat% - reference fat%) and (muscle% - reference muscle%).
_BODY_AGE_COEFFS = (-1.48615435, 0.129089458, 0.591458258, -0.000405611446)
_BODY_AGE_COEFFS_YOUTH = (-1.0136192, 0.107155831, 0.277336024, -0.0349702346)


def body_fat(gender: Gender, h: float, w: float, age: float, z50: float) -> float:
	c = _BODY_FAT_COEFFS[gender]
	return _clamp(
		100.0 * (c[0] * h + c[1] * w + c[2] * age + c[3] * z50 + c[4]) / w, 3.0, 55.0
	)


def lean_body_mass(gender: Gender, h: float, w: float, age: float, z50: float) -> float:
	fat = _round_01(body_fat(gender, h, w, age, z50))
	return w - _round_01(fat / 100.0 * w)


def _water_protein(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> tuple[float, float]:
	lbm = _round_01(lean_body_mass(gender, h, w, age, z50))
	solids = _round_01(_regression(_SOLIDS, h, w, z50, z250))
	water = _round_01(
		_round_01(_regression(_WATER, h, w, z50, z250)) + (3.0 * w) / 100.0
	)
	water = _round_01(_clamp(_round_01(water / w * 100.0), 20.0, 85.0) * w / 100.0)
	protein_pct = (lbm - solids - water) / w * 100.0
	protein = _round_01(_clamp(_round_01(protein_pct), 5.0, 32.0) * w / 100.0)
	return lbm - solids - protein, _clamp(protein_pct, 5.0, 32.0)


def water_mass(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> float:
	water, _ = _water_protein(gender, h, w, age, z50, z250)
	return water


def water_percentage(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> float:
	water, _ = _water_protein(gender, h, w, age, z50, z250)
	return _round_01(water) / w * 100.0


def bone_mass(h: float, w: float, z50: float, z250: float) -> float:
	value = _regression(_BONE, h, w, z50, z250)
	return 0.0 if _round_01(value) < 0.3 else _clamp(value, 0.0, 5.0)


def _bone_stored(h: float, w: float, z50: float, z250: float) -> float:
	return _round_01(bone_mass(h, w, z50, z250))


def protein_percentage(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> float:
	_, protein_pct = _water_protein(gender, h, w, age, z50, z250)
	return protein_pct


def muscle_mass(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> float:
	muscle = lean_body_mass(gender, h, w, age, z50) - _bone_stored(h, w, z50, z250)
	return _clamp(muscle, 7.0, 141.5)


def skeletal_muscle_mass(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> float:
	smm = _regression(_SKELETAL_MUSCLE, h, w, z50, z250)
	muscle = _round_01(muscle_mass(gender, h, w, age, z50, z250))
	return _clamp(smm, 0.45 * muscle, 0.70 * muscle)


def visceral_fat(h: float, w: float, z50: float, z250: float) -> float:
	return float(_clamp(int(_regression(_VISCERAL_FAT, h, w, z50, z250) + 0.5), 1, 59))


def basal_metabolism(
	gender: Gender, h: float, w: float, age: float, z50: float
) -> float:
	lbm = _round_01(lean_body_mass(gender, h, w, age, z50))
	return float(_clamp(21.6 * lbm + 370.0, 400.0, 3500.0))


def metabolic_age(
	gender: Gender, h: float, w: float, age: float, z50: float, z250: float
) -> float:
	age_int = int(age)
	band = min(max(age_int, 6), 18) - 6
	bmi_mid = _BMI_MID[gender][band]
	if gender == Gender.MALE:
		bfp_mid = _BFP_MID_MALE
	elif age_int >= 14:
		bfp_mid = _BFP_MID_FEMALE_ADULT
	else:
		bfp_mid = _BFP_MID_FEMALE[min(max(age_int, 6), 13) - 6]

	standard_weight = _round_01(bmi_mid * h * h / 10000.0)
	reference_lbm = _round_01((100 - bfp_mid) * standard_weight / 100.0)
	reference_bmr = int(21.6 * reference_lbm + 370.5)
	reference_muscle_pct = _round_01((100 - bfp_mid) * 0.944)

	if age_int < 18:
		c_w, c_bmr, c_fat, c_muscle = _BODY_AGE_COEFFS_YOUTH
	else:
		c_w, c_bmr, c_fat, c_muscle = _BODY_AGE_COEFFS
	fat = _round_01(body_fat(gender, h, w, age, z50))
	bmr = int(basal_metabolism(gender, h, w, age, z50) + 0.5)
	muscle_pct = _round_01(muscle_mass(gender, h, w, age, z50, z250) / w * 100.0)
	score = (
		(w - standard_weight) * c_w
		+ (bmr - reference_bmr) * c_bmr
		+ (fat - bfp_mid) * c_fat
		+ (muscle_pct - reference_muscle_pct) * c_muscle
	) / 2.5

	if age_int < 18:
		shift = -1 if score < -2 else (1 if score >= 2 else 0)
		return float(_clamp(age_int + shift, 6, 17))
	if score < -10:
		shift = -10
	elif score >= 2:
		shift = 2
	elif score >= 0:
		shift = int(score) + 1
	else:
		shift = int(score)
	return float(_clamp(int(age_int - shift - 4), 18, 100))


def age(birth, today):
	"""Full years from a "YYYY-MM-DD" birth date."""
	born = datetime.date.fromisoformat(birth)
	return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def compute(profile, weight, impedances, today):
	"""Return {history field: value}. profile is {"height", "birth", "sex"}."""
	h, sex, w = float(profile["height"]), profile["sex"], weight
	years = age(profile["birth"], today)
	values = {"bmi": w / (h / 100) ** 2}
	if not impedances:
		return {key: _round_01(value) for key, value in values.items()}
	z50 = max(impedances)
	fat = _round_01(body_fat(sex, h, w, years, z50))
	values.update(
		bodyFat=fat,
		fatMass=fat / 100 * w,
		leanMass=lean_body_mass(sex, h, w, years, z50),
		bmr=int(basal_metabolism(sex, h, w, years, z50) + 0.5),
	)
	if len(impedances) > 1:
		both = (sex, h, w, years, z50, min(impedances))
		z = (h, w, z50, min(impedances))
		muscle = _round_01(muscle_mass(*both))
		protein = _round_01(protein_percentage(*both))
		bone = _round_01(bone_mass(*z))
		values.update(
			muscleMass=muscle,
			muscle=muscle / w * 100,
			skeletalMuscle=skeletal_muscle_mass(*both),
			waterMass=water_mass(*both),
			water=water_percentage(*both),
			proteinMass=protein * w / 100,
			protein=protein,
			bone=bone,
			bonePercent=bone / w * 100,
			visceralFat=int(visceral_fat(*z)),
			bodyAge=int(metabolic_age(*both)),
		)
	return {key: value if isinstance(value, int) else _round_01(value) for key, value in values.items()}
@@@ END
