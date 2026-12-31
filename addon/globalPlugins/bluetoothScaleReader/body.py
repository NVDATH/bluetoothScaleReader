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
	k: tuple[float, ...],
	h: float,
	w: float,
	z50: float,
	z250: float,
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
		100.0 * (c[0] * h + c[1] * w + c[2] * age + c[3] * z50 + c[4]) / w,
		3.0,
		55.0,
	)


def lean_body_mass(gender: Gender, h: float, w: float, age: float, z50: float) -> float:
	fat = _round_01(body_fat(gender, h, w, age, z50))
	return w - _round_01(fat / 100.0 * w)


def _water_protein(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
) -> tuple[float, float]:
	lbm = _round_01(lean_body_mass(gender, h, w, age, z50))
	solids = _round_01(_regression(_SOLIDS, h, w, z50, z250))
	water = _round_01(
		_round_01(_regression(_WATER, h, w, z50, z250)) + (3.0 * w) / 100.0,
	)
	water = _round_01(_clamp(_round_01(water / w * 100.0), 20.0, 85.0) * w / 100.0)
	protein_pct = (lbm - solids - water) / w * 100.0
	protein = _round_01(_clamp(_round_01(protein_pct), 5.0, 32.0) * w / 100.0)
	return lbm - solids - protein, _clamp(protein_pct, 5.0, 32.0)


def water_mass(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
) -> float:
	water, _ = _water_protein(gender, h, w, age, z50, z250)
	return water


def water_percentage(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
) -> float:
	water, _ = _water_protein(gender, h, w, age, z50, z250)
	return _round_01(water) / w * 100.0


def bone_mass(h: float, w: float, z50: float, z250: float) -> float:
	value = _regression(_BONE, h, w, z50, z250)
	return 0.0 if _round_01(value) < 0.3 else _clamp(value, 0.0, 5.0)


def _bone_stored(h: float, w: float, z50: float, z250: float) -> float:
	return _round_01(bone_mass(h, w, z50, z250))


def protein_percentage(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
) -> float:
	_, protein_pct = _water_protein(gender, h, w, age, z50, z250)
	return protein_pct


def muscle_mass(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
) -> float:
	muscle = lean_body_mass(gender, h, w, age, z50) - _bone_stored(h, w, z50, z250)
	return _clamp(muscle, 7.0, 141.5)


def skeletal_muscle_mass(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
) -> float:
	smm = _regression(_SKELETAL_MUSCLE, h, w, z50, z250)
	muscle = _round_01(muscle_mass(gender, h, w, age, z50, z250))
	return _clamp(smm, 0.45 * muscle, 0.70 * muscle)


def visceral_fat(h: float, w: float, z50: float, z250: float) -> float:
	return float(_clamp(int(_regression(_VISCERAL_FAT, h, w, z50, z250) + 0.5), 1, 59))


def basal_metabolism(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
) -> float:
	lbm = _round_01(lean_body_mass(gender, h, w, age, z50))
	return float(_clamp(21.6 * lbm + 370.0, 400.0, 3500.0))


def metabolic_age(
	gender: Gender,
	h: float,
	w: float,
	age: float,
	z50: float,
	z250: float,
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


def users(device):
	"""Return {scale user number as text: profile} of a device."""
	found = device.get("users")
	if found is None:
		# Saved by the version with one profile.
		old = device.get("bodyProfile")
		found = {"1": dict(old, name="")} if old else {}
	return found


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
