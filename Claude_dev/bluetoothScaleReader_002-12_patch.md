@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/settings.py | Remove the TEMP button
@@@ OLD
		# TEMP: connection test of one device.
		helper.addItem(wx.Button(self, label="TEMP: test &M130 connection")).Bind(
			wx.EVT_BUTTON, lambda evt: m130test.start())
		# Translators: a button that writes a report about a device, to send to the developer.
@@@ NEW
		# Translators: a button that writes a report about a device, to send to the developer.
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/settings.py | Remove the TEMP import
@@@ OLD
from .profiles import isTested
from . import m130test
@@@ NEW
from .profiles import isTested
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/m130test.py | Delete the TEMP test module
@@@ DELETE
@@@ END
