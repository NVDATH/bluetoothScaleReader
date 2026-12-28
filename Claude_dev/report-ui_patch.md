# Clearer name of the report button

@@@ PATCH 1/1 | globalPlugins/bluetoothScaleReader/settings.py | Report button
@@@ OLD
		# Translators: a button that checks a device and writes a report to send to the developer.
		helper.addItem(wx.Button(self, label=_("Diagn&ostics..."))).Bind(
@@@ NEW
		# Translators: a button that writes a report about a device, to send to the developer.
		helper.addItem(wx.Button(self, label=_("Rep&ort an unsupported or failing device..."))).Bind(
@@@ END
