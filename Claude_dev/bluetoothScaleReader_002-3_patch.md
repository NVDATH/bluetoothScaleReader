@@@ PATCH 1/18 | globalPlugins/bluetoothScaleReader/body.py | Profiles of the scale users
@@@ OLD
def compute(profile, weight
@@@ NEW
def users(device):
	"""Return {scale user number as text: profile} of a device."""
	found = device.get("users")
	if found is None:
		# Saved by the version with one profile.
		old = device.get("bodyProfile")
		found = {"1": dict(old, name="")} if old else {}
	return found


def compute(profile, weight
@@@ END

@@@ PATCH 2/18 | globalPlugins/bluetoothScaleReader/session.py | Shorter wait for the second packet
@@@ OLD
_SECOND_PACKET_MS = 8000
@@@ NEW
_SECOND_PACKET_MS = 5000
@@@ END

@@@ PATCH 3/18 | globalPlugins/bluetoothScaleReader/session.py | Comment of the waiting state
@@@ OLD
		# (reading, timer) of a weight that waits for its second impedance.
@@@ NEW
		# (reading, timer, time) of a weight that waits for its second impedance.
@@@ END

@@@ PATCH 4/18 | globalPlugins/bluetoothScaleReader/session.py | TEMP time of the first advertisement
@@@ OLD
		if address != self.device["address"]:
			return
		self._lastSeen = now
@@@ NEW
		if address != self.device["address"]:
			return
		if not self._everSeen:
			log.info(f"bluetoothScaleReader: TEMP first advertisement {now - self._startTime:.1f} s after start")
		self._lastSeen = now
@@@ END

@@@ PATCH 5/18 | globalPlugins/bluetoothScaleReader/session.py | Say the weight before the second packet
@@@ OLD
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
@@@ NEW
	def _onBodyReading(self, reading):
		details = reading.details or {}
		now = time.monotonic()
		if self._pending is not None:
			first, _timer, since = self._pending
			if not reading.stable and "impedance" in details and details["user"] == first.details["user"]:
				log.info(f"bluetoothScaleReader: TEMP second packet {now - since:.1f} s after the first")
				self._finishWeighing(first, details["impedance"])
			return
		if not reading.stable or reading.removed or self._isSaved(reading):
			return
		log.info(f"bluetoothScaleReader: TEMP weight {now - self._startTime:.1f} s after start")
		if "impedance" in details:
			timer = wx.CallLater(_SECOND_PACKET_MS, self._finishWeighing, reading)
			self._pending = (reading, timer, now)
			self.latest = reading
			self._view.onReading(reading)
			# Translators: spoken while the scale still measures the body. {weight} is the weight.
			ui.message(_("{weight}. Stay on the scale.").format(weight=formatReading(reading.value, reading.unit)))
			return
		self._finishWeighing(reading)
@@@ END

@@@ PATCH 6/18 | globalPlugins/bluetoothScaleReader/session.py | Profile of the user who was weighed
@@@ OLD
		profile = self.device.get("bodyProfile")
		if profile and reading.unit == "kg":
@@@ NEW
		profile = body.users(self.device).get(str(details.get("user")))
		if profile and profile.get("name"):
			values["userName"] = profile["name"]
		if profile and reading.unit == "kg":
@@@ END

@@@ PATCH 7/18 | globalPlugins/bluetoothScaleReader/session.py | Do not repeat the weight
@@@ OLD
		extra = self._values(reading, second)
		spoken = [formatReading(reading.value, reading.unit)]
		if "heartRate" in extra:
			# Translators: heart rate measured while weighing.
			spoken.append(_("heart rate {value}").format(value=extra["heartRate"]))
		if "bodyFat" in extra:
			# Translators: body fat percentage after weighing.
			spoken.append(_("body fat {value} percent").format(value=extra["bodyFat"]))
@@@ NEW
		waited = self._pending is not None
		if waited and second is None:
			log.info("bluetoothScaleReader: TEMP second packet not received")
		extra = self._values(reading, second)
		spoken = [] if waited else [formatReading(reading.value, reading.unit)]
		users = body.users(self.device)
		if "userName" in extra:
			spoken.append(extra["userName"])
		elif users and str(extra.get("user")) not in users:
			# Translators: spoken when the weighed user has no profile. {number} is given by the scale.
			spoken.append(_("No profile for user number {number}").format(number=extra.get("user")))
		if "heartRate" in extra:
			# Translators: heart rate measured while weighing.
			spoken.append(_("heart rate {value}").format(value=extra["heartRate"]))
		if "bodyFat" in extra:
			# Translators: body fat percentage after weighing.
			spoken.append(_("body fat {value} percent").format(value=extra["bodyFat"]))
@@@ END

@@@ PATCH 8/18 | globalPlugins/bluetoothScaleReader/store.py | User name column
@@@ OLD
"bone", "bonePercent", "visceralFat", "bmr", "bodyAge")
@@@ NEW
"bone", "bonePercent", "visceralFat", "bmr", "bodyAge", "userName")
@@@ END

@@@ PATCH 9/18 | globalPlugins/bluetoothScaleReader/dialogs.py | User name in the details
@@@ OLD
		# Translators: a value of a weighing.
		("user", _("User number on the scale: {value}")),
@@@ NEW
		# Translators: a value of a weighing.
		("userName", _("User: {value}")),
		# Translators: a value of a weighing.
		("user", _("User number on the scale: {value}")),
@@@ END

@@@ PATCH 10/18 | globalPlugins/bluetoothScaleReader/dialogs.py | List of users and user dialog
@@@ OLD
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
@@@ NEW
class UserDialog(_Dialog):
	"""One person who uses the scale."""

	def __init__(self, parent, user, numbers):
		"""numbers are the free user numbers, the one of this user included."""
		# Translators: title of a dialog.
		super().__init__(parent, title=_("User"))
		self.result = None
		self._numbers = numbers
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: label of a field.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl, value=user.get("name", ""))
		self.number = helper.addLabeledControl(
			# Translators: label of the choice of the number the scale gives to this person.
			_("Scale &user number (as in Xiaomi Home):"), wx.Choice, choices=list(numbers))
		number = user.get("number")
		self.number.SetSelection(numbers.index(number) if number in numbers else 0)
		self.height = helper.addLabeledControl(
			# Translators: label of a field.
			_("&Height in centimeters:"), wx.TextCtrl, value=str(user.get("height", "")))
		self.birth = helper.addLabeledControl(
			# Translators: label of a field. The year is in the Christian era, for example 1990-12-31.
			_("&Birth date (year-month-day):"), wx.TextCtrl, value=user.get("birth", ""))
		# Translators: a choice of sex, used by the body composition formulas.
		self.sex = helper.addLabeledControl(_("&Sex:"), wx.Choice, choices=[
			# Translators: a sex.
			_("Male"),
			# Translators: a sex.
			_("Female"),
		])
		self.sex.SetSelection(1 if user.get("sex") == body.Gender.FEMALE else 0)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.name.SetFocus()

	def _onOk(self, evt):
		name = self.name.GetValue().strip()
		birth = self.birth.GetValue().strip()
		try:
			centimeters = float(self.height.GetValue().strip().replace(",", "."))
			years = body.age(birth, datetime.date.today())
		except ValueError:
			centimeters = years = 0
		if not name or not 90 <= centimeters <= 250 or not 6 <= years <= 100:
			# Translators: an error in the User dialog.
			gui.messageBox(_("Enter a name, a height from 90 to 250 and a birth date such as 1990-12-31."),
				self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
			return
		self.result = self._numbers[self.number.GetSelection()], {
			"name": name,
			"height": centimeters,
			"birth": birth,
			"sex": body.Gender.FEMALE if self.sex.GetSelection() == 1 else body.Gender.MALE,
		}
		self.EndModal(wx.ID_OK)


class UsersDialog(_Dialog):
	_NUMBERS = ("1", "2", "3", "4", "5")

	def __init__(self, parent, users):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Users of the scale"))
		self.users = dict(users)
		self._shown = []
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = makeList(
			self, helper,
			# Translators: label of the list of users of a scale.
			_("&Users:"),
			(
				# Translators: a column of the list of users.
				(_("Name"), 180),
				# Translators: a column: the number the scale gives to this person.
				(_("Number"), 70),
			),
			(300, 140),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that adds a user.
		self.add = buttons.addButton(self, label=_("&Add..."))
		self.add.Bind(wx.EVT_BUTTON, lambda evt: self._edit(None))
		# Translators: a button that changes a user.
		self.edit = buttons.addButton(self, label=_("&Edit..."))
		self.edit.Bind(wx.EVT_BUTTON, self._onEdit)
		# Translators: a button that removes a user.
		self.remove = buttons.addButton(self, label=_("&Remove"))
		self.remove.Bind(wx.EVT_BUTTON, self._onRemove)
		helper.addItem(buttons)
		for event in (wx.EVT_LIST_ITEM_SELECTED, wx.EVT_LIST_ITEM_DESELECTED):
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self._finish(helper, wx.OK | wx.CANCEL)
		self._fill(None)
		(self.list if self._shown else self.add).SetFocus()

	def _fill(self, number):
		self._shown = sorted(self.users)
		if not self._shown and self.list.HasFocus():
			self.add.SetFocus()
		fillList(self.list, [(self.users[n].get("name", ""), n) for n in self._shown],
			self._shown.index(number) if number in self._shown else 0)
		self._update()

	def _number(self):
		index = self.list.GetFirstSelected()
		return self._shown[index] if 0 <= index < len(self._shown) else None

	def _update(self):
		selected = self._number() is not None
		self.edit.Enable(selected)
		self.remove.Enable(selected)
		self.add.Enable(len(self.users) < len(self._NUMBERS))

	def _onEdit(self, evt):
		number = self._number()
		if number is not None:
			self._edit(number)

	def _edit(self, number):
		free = [n for n in self._NUMBERS if n == number or n not in self.users]
		if not free:
			return
		user = dict(self.users[number], number=number) if number else {}
		with UserDialog(self, user, free) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			newNumber, profile = dialog.result
		self.users.pop(number, None)
		self.users[newNumber] = profile
		self._fill(newNumber)
		self.list.SetFocus()

	def _onRemove(self, evt):
		number = self._number()
		if number is None:
			return
		# Translators: asked before removing a user.
		question = _("Remove {name}?").format(name=self.users[number].get("name", ""))
		if gui.messageBox(question, self.GetTitle(), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		del self.users[number]
		self._fill(None)
		(self.list if self._shown else self.add).SetFocus()
@@@ END

@@@ PATCH 11/18 | globalPlugins/bluetoothScaleReader/dialogs.py | User column in History
@@@ OLD
				(_("Value"), 140),
				# Translators: a column of the history list.
				(_("Note"), 220),
@@@ NEW
				(_("Value"), 140),
				# Translators: a column of the history list: who was weighed.
				(_("User"), 120),
				# Translators: a column of the history list.
				(_("Note"), 220),
@@@ END

@@@ PATCH 12/18 | globalPlugins/bluetoothScaleReader/dialogs.py | Fill the user column
@@@ OLD
				self._formatHistoryValue(allRows[i]),
				allRows[i]["note"],
@@@ NEW
				self._formatHistoryValue(allRows[i]),
				allRows[i].get("userName") or allRows[i].get("user") or "",
				allRows[i]["note"],
@@@ END

@@@ PATCH 13/18 | globalPlugins/bluetoothScaleReader/dialogs.py | Wider History list
@@@ OLD
(680, 300),
@@@ NEW
(800, 300),
@@@ END

@@@ PATCH 14/18 | globalPlugins/bluetoothScaleReader/settings.py | Users button
@@@ OLD
		# Translators: a button that sets height, birth date and sex for body composition.
		self.body = buttons.addButton(self, label=_("&Body profile..."))
		self.body.Bind(wx.EVT_BUTTON, self._onBodyProfile)
@@@ NEW
		# Translators: a button that sets who uses the scale, for body composition.
		self.users = buttons.addButton(self, label=_("User&s..."))
		self.users.Bind(wx.EVT_BUTTON, self._onUsers)
@@@ END

@@@ PATCH 15/18 | globalPlugins/bluetoothScaleReader/settings.py | Open the list of users
@@@ OLD
		self.body.Enable(index is not None and self._devices[index]["profile"] == xiaomi.PROFILE_ID)

	def _onBodyProfile(self, evt):
		index = self._index()
		if index is None or self._devices[index]["profile"] != xiaomi.PROFILE_ID:
			return
		with dialogs.BodyProfileDialog(self, self._devices[index].get("bodyProfile", {})) as dialog:
			if dialog.ShowModal() == wx.ID_OK:
				self._devices[index]["bodyProfile"] = dialog.profile
		self.list.SetFocus()
@@@ NEW
		self.users.Enable(index is not None and self._devices[index]["profile"] == xiaomi.PROFILE_ID)

	def _onUsers(self, evt):
		index = self._index()
		if index is None or self._devices[index]["profile"] != xiaomi.PROFILE_ID:
			return
		device = self._devices[index]
		with dialogs.UsersDialog(self, body.users(device)) as dialog:
			if dialog.ShowModal() == wx.ID_OK:
				device["users"] = dialog.users
				device.pop("bodyProfile", None)
		self.list.SetFocus()
@@@ END

@@@ PATCH 16/18 | globalPlugins/bluetoothScaleReader/settings.py | Keep the users when the scale is added again
@@@ OLD
			if "bodyProfile" in self._devices[index]:
				device["bodyProfile"] = self._devices[index]["bodyProfile"]
@@@ NEW
			for key in ("users", "bodyProfile"):
				if key in self._devices[index]:
					device[key] = self._devices[index][key]
@@@ END

@@@ PATCH 17/18 | globalPlugins/bluetoothScaleReader/settings.py | Users in the context menu
@@@ OLD
			add(_("&Body profile..."), lambda: self._onBodyProfile(None))
@@@ NEW
			add(_("User&s..."), lambda: self._onUsers(None))
@@@ END

@@@ PATCH 18/18 | globalPlugins/bluetoothScaleReader/settings.py | Import body
@@@ OLD
from . import diagnosticsDialog, dialogs, store, xiaomi, xiaomiDialog
@@@ NEW
from . import body, diagnosticsDialog, dialogs, store, xiaomi, xiaomiDialog
@@@ END

