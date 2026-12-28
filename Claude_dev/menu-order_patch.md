# Menu order, single speech when moving a device

@@@ PATCH 1/2 | globalPlugins/bluetoothScaleReader/__init__.py | Menu order: Read, History, Settings
@@@ OLD
		# Translators: a menu item.
		self._append(_("&Settings..."), lambda: gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, BluetoothScalePanel))
		self._readMenu = wx.Menu()
		self._readIds = {}
		self._readShown = None
		self._readMenu.Bind(wx.EVT_MENU, self._onReadItem)
		# Translators: a submenu that lists the scales to read.
		self._menu.AppendSubMenu(self._readMenu, _("&Read"))
		self._fillReadMenu()
		store.listeners.append(self._onConfigSaved)
		# Translators: a menu item.
		self._append(_("&History..."), lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))
@@@ NEW
		self._readMenu = wx.Menu()
		self._readIds = {}
		self._readShown = None
		self._readMenu.Bind(wx.EVT_MENU, self._onReadItem)
		# Translators: a submenu that lists the scales to read.
		self._menu.AppendSubMenu(self._readMenu, _("&Read"))
		self._fillReadMenu()
		store.listeners.append(self._onConfigSaved)
		# Translators: a menu item.
		self._append(_("&History..."), lambda: dialogs.showModal(dialogs.HistoryDialog(gui.mainFrame)))
		# Translators: a menu item.
		self._append(_("&Settings..."), lambda: gui.mainFrame.popupSettingsDialog(NVDASettingsDialog, BluetoothScalePanel))
@@@ END

@@@ PATCH 2/2 | globalPlugins/bluetoothScaleReader/settings.py | Speak a moved device once
@@@ OLD
		# Texts are changed in place so that only the focus move is spoken.
		for row in (index, other):
			for column, text in enumerate(self._row(devices[row])):
				self.list.SetItem(row, column, text)
		self.list.Select(index, False)
		self.list.Select(other)
		self.list.Focus(other)
@@@ NEW
		# Changing the text of the focused row is spoken, so each row changes while unfocused.
		self._setRow(other)
		self.list.Select(index, False)
		self.list.Select(other)
		self.list.Focus(other)
		self._setRow(index)

	def _setRow(self, row):
		for column, text in enumerate(self._row(self._devices[row])):
			self.list.SetItem(row, column, text)
@@@ END
