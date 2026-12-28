@@@ PATCH 1/3 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Set the initial button state
@@@ OLD
		self.Bind(wx.EVT_BUTTON, self._onCancel, id=wx.ID_CANCEL)
		self.get.SetFocus()
@@@ NEW
		self.Bind(wx.EVT_BUTTON, self._onCancel, id=wx.ID_CANCEL)
		self._setBusy(False)
		self.get.SetFocus()
@@@ END

@@@ PATCH 2/3 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Sign out only with a saved sign-in
@@@ OLD
		self.signOut.Enable(not busy)
@@@ NEW
		self.signOut.Enable(not busy and os.path.isfile(_accountPath()))
@@@ END

@@@ PATCH 3/3 | globalPlugins/bluetoothScaleReader/xiaomiDialog.py | Disable the button after signing out
@@@ OLD
		self._items = []
		self.list.DeleteAllItems()
		# Translators: spoken after the saved sign-in was removed.
@@@ NEW
		self._items = []
		self.list.DeleteAllItems()
		self.get.SetFocus()
		self._setBusy(False)
		# Translators: spoken after the saved sign-in was removed.
@@@ END

