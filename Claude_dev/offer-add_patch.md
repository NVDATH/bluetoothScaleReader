# Offer to add a supported device instead of reporting it

@@@ PATCH 1/2 | globalPlugins/bluetoothScaleReader/settings.py | Report button handler
@@@ OLD
			wx.EVT_BUTTON, lambda evt: self._showChild(diagnosticsDialog.DiagnosticsDialog(self)))
@@@ NEW
			wx.EVT_BUTTON, self._onReport)
@@@ END

@@@ PATCH 2/2 | globalPlugins/bluetoothScaleReader/settings.py | Add a supported device from the report
@@@ OLD
	def _showChild(self, dialog):
@@@ NEW
	def _onReport(self, evt):
		known = [d["address"] for d in self._devices]
		with diagnosticsDialog.DiagnosticsDialog(self, known) as dialog:
			dialog.ShowModal()
			device, xiaomiWanted = dialog.addDevice, dialog.addXiaomi
		if xiaomiWanted:
			self._onAddXiaomi(None)
		elif device is not None:
			self._devices.append(device)
			if not self._default:
				self._default = device["address"]
			self._fill(len(self._devices) - 1)
			self.list.SetFocus()

	def _showChild(self, dialog):
@@@ END
