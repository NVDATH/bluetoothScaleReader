# Xiaomi S200/S400 support

@@@ PATCH 1/8 | globalPlugins/bluetoothScaleReader/store.py | Imports
@@@ OLD
import csv
import json
@@@ NEW
import base64
import csv
import json
@@@ END

@@@ PATCH 2/8 | globalPlugins/bluetoothScaleReader/store.py | Encrypt secrets
@@@ OLD
def updateDevice(address, key, value):
@@@ NEW
def protect(text):
	"""Encrypt for the current Windows user."""
	from .xiaomi_cloud import _dpapi
	return base64.b64encode(_dpapi(text.encode("utf-8"), True)).decode("ascii")


def unprotect(text):
	"""Return the text, or "" when this Windows user cannot read it."""
	from .xiaomi_cloud import _dpapi
	try:
		return _dpapi(base64.b64decode(text), False).decode("utf-8")
	except (OSError, ValueError):
		return ""


def updateDevice(address, key, value):
@@@ END

@@@ PATCH 3/8 | globalPlugins/bluetoothScaleReader/session.py | Import
@@@ OLD
from . import store
@@@ NEW
from . import store, xiaomi
@@@ END

@@@ PATCH 4/8 | globalPlugins/bluetoothScaleReader/session.py | Create the Xiaomi decoder
@@@ OLD
		self._profile = PROFILES[device["profile"]]
@@@ NEW
		if device["profile"] == xiaomi.PROFILE_ID:
			self._profile = xiaomi.XiaomiScaleProfile(device["address"], store.unprotect(device.get("bindkey", "")))
		else:
			self._profile = PROFILES[device["profile"]]
		self._warnedKey = False
@@@ END

@@@ PATCH 5/8 | globalPlugins/bluetoothScaleReader/session.py | Report a wrong bindkey
@@@ OLD
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
		if reading is None:
			return
		if not reading.unit:
@@@ NEW
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
		if reading is None:
			if getattr(self._profile, "badKey", False) and not self._warnedKey:
				self._warnedKey = True
				# Translators: spoken when the data of a Xiaomi scale cannot be decrypted.
				ui.message(_("The bindkey does not work. Add the scale again to get a new one."))
			return
		if not reading.unit:
@@@ END

@@@ PATCH 6/8 | globalPlugins/bluetoothScaleReader/settings.py | Import
@@@ OLD
from . import dialogs, store
@@@ NEW
from . import dialogs, store, xiaomiDialog
@@@ END

@@@ PATCH 7/8 | globalPlugins/bluetoothScaleReader/settings.py | Xiaomi button
@@@ OLD
		# Translators: a button that renames a scale.
@@@ NEW
		# Translators: a button that adds a Xiaomi S200 or S400 scale.
		self.addXiaomi = buttons.addButton(self, label=_("Add &Xiaomi scale..."))
		self.addXiaomi.Bind(wx.EVT_BUTTON, self._onAddXiaomi)
		# Translators: a button that renames a scale.
@@@ END

@@@ PATCH 8/8 | globalPlugins/bluetoothScaleReader/settings.py | Add or update a Xiaomi scale
@@@ OLD
	def _onRename(self, evt):
@@@ NEW
	def _onAddXiaomi(self, evt):
		with xiaomiDialog.XiaomiScaleDialog(self) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			device = dialog.device
		# Adding a saved scale again replaces it, for a changed bindkey.
		addresses = [d["address"] for d in self._devices]
		if device["address"] in addresses:
			index = addresses.index(device["address"])
			self._devices[index] = device
		else:
			index = len(self._devices)
			self._devices.append(device)
		if not self._default:
			self._default = device["address"]
		self._fill(index)
		self.list.SetFocus()

	def _onRename(self, evt):
@@@ END
