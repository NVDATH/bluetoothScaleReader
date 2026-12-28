# Imported device settings

@@@ PATCH 1/12 | globalPlugins/bluetoothScaleReader/session.py | Imports
@@@ OLD
from . import store, xiaomi
@@@ NEW
from . import custom, gatt, store, xiaomi
@@@ END

@@@ PATCH 2/12 | globalPlugins/bluetoothScaleReader/session.py | Millimeters
@@@ OLD
	if unit == "bpm":
@@@ NEW
	if unit == "mm":
		# Translators: a distance.
		return _("{value} millimeters").format(value=f"{float(value):g}")
	if unit == "bpm":
@@@ END

@@@ PATCH 3/12 | globalPlugins/bluetoothScaleReader/session.py | Custom decoder
@@@ OLD
		else:
			self._profile = PROFILES[device["profile"]]
@@@ NEW
		elif device["profile"] == custom.PROFILE_ID:
			self._profile = custom.CustomProfile(device["spec"])
		else:
			self._profile = PROFILES[device["profile"]]
		self._connection = None
@@@ END

@@@ PATCH 4/12 | globalPlugins/bluetoothScaleReader/session.py | Close the connection
@@@ OLD
		self._listener.stop()
		self._closeGatt()
@@@ NEW
		self._listener.stop()
		self._closeGatt()
		if self._connection is not None:
			self._connection.close()
			self._connection = None
@@@ END

@@@ PATCH 5/12 | globalPlugins/bluetoothScaleReader/session.py | Connect for notifications
@@@ OLD
		if address != self.device["address"]:
			return
		self._lastSeen = now
		self._everSeen = True
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
@@@ NEW
		if address != self.device["address"]:
			return
		self._lastSeen = now
		self._everSeen = True
		if getattr(self._profile, "notifies", False) and custom.NOTIFY_KEY not in serviceData:
			if self._connection is None or self._connection.finished:
				self._connection = gatt.NotifyConnection(
					bleDevice or address, self._profile.characteristic, self._onNotify)
			return
		reading = self._profile.decode(manufacturerData, serviceData, serviceUuids)
@@@ END

@@@ PATCH 6/12 | globalPlugins/bluetoothScaleReader/session.py | Notification data
@@@ OLD
	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
@@@ NEW
	def _onNotify(self, data):
		self._onData(self.device["address"], "", {}, {custom.NOTIFY_KEY: data}, [], 0)

	def _onData(self, address, name, manufacturerData, serviceData, serviceUuids, rssi, bleDevice=None):
@@@ END

@@@ PATCH 7/12 | globalPlugins/bluetoothScaleReader/session.py | Longer wait for a connected device
@@@ OLD
			limit = _SIGNAL_TIMEOUT if self._everSeen else _FIRST_SIGNAL_TIMEOUT
@@@ NEW
			limit = _SIGNAL_TIMEOUT if self._everSeen else _FIRST_SIGNAL_TIMEOUT
			if getattr(self._profile, "notifies", False):
				# A connected device may stop advertising and send only when it measures.
				limit = 120
@@@ END

@@@ PATCH 8/12 | globalPlugins/bluetoothScaleReader/window.py | Target label for other units
@@@ OLD
				_("&Target in grams (empty for none):")
@@@ NEW
				_("&Target in grams (empty for none):")
				if device.get("spec", {}).get("unit", "g") == "g" else
				# Translators: label of the target field of an imported device.
				_("&Target (empty for none):")
@@@ END

@@@ PATCH 9/12 | globalPlugins/bluetoothScaleReader/window.py | Target unit of an imported device
@@@ OLD
				unit = "bpm" if self._heart else "C" if self._thermometer else "g"
@@@ NEW
				unit = "bpm" if self._heart else "C" if self._thermometer else self.device.get("spec", {}).get("unit", "g")
@@@ END

@@@ PATCH 10/12 | globalPlugins/bluetoothScaleReader/dialogs.py | Import button
@@@ OLD
		self.again.Bind(wx.EVT_BUTTON, lambda evt: self._startSearch())
@@@ NEW
		self.again.Bind(wx.EVT_BUTTON, lambda evt: self._startSearch())
		# Translators: a button that sets up a device from the answer of an AI about a report.
		helper.addItem(wx.Button(self, label=_("&Import device settings..."))).Bind(wx.EVT_BUTTON, self._onImport)
@@@ END

@@@ PATCH 11/12 | globalPlugins/bluetoothScaleReader/dialogs.py | Import handler
@@@ OLD
	def _onCancel(self, evt):
		self._stopScan()
@@@ NEW
	def _onImport(self, evt):
		from .importDialog import ImportDialog
		with ImportDialog(self) as dialog:
			if dialog.ShowModal() != wx.ID_OK:
				return
			self.device = dialog.device
		self._stopScan()
		self.EndModal(wx.ID_OK)

	def _onCancel(self, evt):
		self._stopScan()
@@@ END

@@@ PATCH 12/12 | globalPlugins/bluetoothScaleReader/settings.py | Replace a device set up again
@@@ OLD
			self._devices.append(dialog.device)
@@@ NEW
			self._devices = [d for d in self._devices if d["address"] != dialog.device["address"]]
			self._devices.append(dialog.device)
@@@ END
