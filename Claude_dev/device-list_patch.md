# Read submenu, device list keys and context menu

@@@ PATCH 1/10 | globalPlugins/bluetoothScaleReader/store.py | Tell listeners about saves
@@@ OLD
def saveConfig(config):
	_replace(CONFIG_PATH, lambda f: json.dump(config, f, ensure_ascii=False, indent=1), encoding="utf-8")
@@@ NEW
listeners = []  # called after the configuration was saved


def saveConfig(config):
	_replace(CONFIG_PATH, lambda f: json.dump(config, f, ensure_ascii=False, indent=1), encoding="utf-8")
	for listener in listeners:
		listener()
@@@ END

@@@ PATCH 2/10 | globalPlugins/bluetoothScaleReader/settings.py | Buttons next to the list
@@@ OLD
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that searches for a new scale.
		self.add = buttons.addButton(self, label=_("A&dd scale..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that adds a Xiaomi S200 or S400 scale.
		self.addXiaomi = buttons.addButton(self, label=_("Add &Xiaomi scale..."))
		self.addXiaomi.Bind(wx.EVT_BUTTON, self._onAddXiaomi)
		# Translators: a button that renames a scale.
		self.rename = buttons.addButton(self, label=_("Rena&me..."))
		self.rename.Bind(wx.EVT_BUTTON, self._onRename)
		# Translators: a button that makes a scale the default one.
		self.makeDefault = buttons.addButton(self, label=_("Set as defaul&t"))
		self.makeDefault.Bind(wx.EVT_BUTTON, self._onDefault)
		# Translators: a button that removes a saved scale.
		self.remove = buttons.addButton(self, label=_("Remo&ve"))
		self.remove.Bind(wx.EVT_BUTTON, self._onRemove)
@@@ NEW
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that makes a scale the default one.
		self.makeDefault = buttons.addButton(self, label=_("Set as defaul&t"))
		self.makeDefault.Bind(wx.EVT_BUTTON, self._onDefault)
		# Translators: a button that searches for a new scale.
		self.add = buttons.addButton(self, label=_("A&dd scale..."))
		self.add.Bind(wx.EVT_BUTTON, self._onAdd)
		# Translators: a button that adds a Xiaomi S200 or S400 scale.
		self.addXiaomi = buttons.addButton(self, label=_("Add &Xiaomi scale..."))
		self.addXiaomi.Bind(wx.EVT_BUTTON, self._onAddXiaomi)
@@@ END

@@@ PATCH 3/10 | globalPlugins/bluetoothScaleReader/settings.py | List keys and context menu
@@@ OLD
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self._fill(0)
@@@ NEW
			self.list.Bind(event, lambda evt: (self._update(), evt.Skip()))
		self.list.Bind(wx.EVT_KEY_DOWN, self._onListKey)
		self.list.Bind(wx.EVT_CONTEXT_MENU, self._onContextMenu)
		self._fill(0)
@@@ END

@@@ PATCH 4/10 | globalPlugins/bluetoothScaleReader/settings.py | Row texts
@@@ OLD
	def _fill(self, select):
		rows = [
			(
				device["name"],
				dialogs.kindLabel(device["kind"]),
				# Translators: shown in the Default column for the default scale.
				_("Yes") if device["address"] == self._default else "",
			)
			for device in self._devices
		]
@@@ NEW
	def _row(self, device):
		return (
			device["name"],
			dialogs.kindLabel(device["kind"]),
			# Translators: shown in the Default column for the default scale.
			_("Yes") if device["address"] == self._default else "",
		)

	def _fill(self, select):
		rows = [self._row(device) for device in self._devices]
@@@ END

@@@ PATCH 5/10 | globalPlugins/bluetoothScaleReader/settings.py | Enable the remaining button
@@@ OLD
		selected = self._index() is not None
		for button in (self.rename, self.makeDefault, self.remove):
			button.Enable(selected)
@@@ NEW
		self.makeDefault.Enable(self._index() is not None)
@@@ END

@@@ PATCH 6/10 | globalPlugins/bluetoothScaleReader/settings.py | Keys, menu and reorder
@@@ OLD
	def _onRename(self, evt):
@@@ NEW
	def _onListKey(self, evt):
		key = evt.GetKeyCode()
		modifiers = evt.GetModifiers()
		if modifiers == wx.MOD_CONTROL and key in (wx.WXK_UP, wx.WXK_DOWN):
			self._move(-1 if key == wx.WXK_UP else 1)
		elif modifiers == wx.MOD_NONE and key == wx.WXK_F2:
			self._onRename(None)
		elif modifiers == wx.MOD_NONE and key in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE):
			self._onRemove(None)
		else:
			evt.Skip()

	def _move(self, step):
		index = self._index()
		if index is None or not 0 <= index + step < len(self._devices):
			return
		other = index + step
		devices = self._devices
		devices[index], devices[other] = devices[other], devices[index]
		# Texts are changed in place so that only the focus move is spoken.
		for row in (index, other):
			for column, text in enumerate(self._row(devices[row])):
				self.list.SetItem(row, column, text)
		self.list.Select(index, False)
		self.list.Select(other)
		self.list.Focus(other)

	def _onContextMenu(self, evt):
		index = self._index()
		if index is None:
			return
		menu = wx.Menu()
		actions = {}

		def add(label, action, enabled=True, check=None):
			if check is None:
				item = menu.Append(wx.ID_ANY, label)
			else:
				item = menu.AppendCheckItem(wx.ID_ANY, label)
				item.Check(check)
			item.Enable(enabled)
			actions[item.GetId()] = action

		isDefault = self._devices[index]["address"] == self._default
		# Translators: a menu item of the list of saved scales.
		add(_("Set as defaul&t"), self._toggleDefault, check=isDefault)
		# Translators: a menu item of the list of saved scales.
		add(_("Rena&me...") + "\tF2", lambda: self._onRename(None))
		# Translators: a menu item of the list of saved scales.
		add(_("Remo&ve") + "\tDel", lambda: self._onRemove(None))
		# Translators: a menu item of the list of saved scales.
		add(_("Move &up") + "\tCtrl+Up", lambda: self._move(-1), index > 0)
		# Translators: a menu item of the list of saved scales.
		add(_("Move do&wn") + "\tCtrl+Down", lambda: self._move(1), index < len(self._devices) - 1)
		position = self.list.GetItemRect(index).GetBottomLeft()
		try:
			chosen = self.list.GetPopupMenuSelectionFromUser(menu, position)
		finally:
			menu.Destroy()
		if chosen in actions:
			wx.CallAfter(actions[chosen])

	def _toggleDefault(self):
		index = self._index()
		if index is None:
			return
		address = self._devices[index]["address"]
		self._default = "" if address == self._default else address
		self._fill(index)
		self.list.SetFocus()

	def _onRename(self, evt):
@@@ END

@@@ PATCH 7/10 | globalPlugins/bluetoothScaleReader/__init__.py | Read submenu
@@@ OLD
		# Translators: a menu item that opens the reading window of the default scale.
		self._append(_("&Read"), self._read)
@@@ NEW
		self._readMenu = wx.Menu()
		self._readIds = {}
		self._readShown = None
		self._readMenu.Bind(wx.EVT_MENU, self._onReadItem)
		# Translators: a submenu that lists the scales to read.
		self._menu.AppendSubMenu(self._readMenu, _("&Read"))
		self._fillReadMenu()
		store.listeners.append(self._onConfigSaved)
@@@ END

@@@ PATCH 8/10 | globalPlugins/bluetoothScaleReader/__init__.py | Remove the listener on exit
@@@ OLD
		self._cancelPress()
		self._closeWindow()
@@@ NEW
		if self._onConfigSaved in store.listeners:
			store.listeners.remove(self._onConfigSaved)
		self._cancelPress()
		self._closeWindow()
@@@ END

@@@ PATCH 9/10 | globalPlugins/bluetoothScaleReader/__init__.py | Submenu and ordered labels
@@@ OLD
	def _read(self):
		"""From the menu: show the open reading window, or open the default scale."""
		if self._window is None:
			self._toggle()
			return
		gui.mainFrame.prePopup()
		self._window.Raise()
		gui.mainFrame.postPopup()

@@@ NEW
	def _deviceLabels(self, config):
		"""Return (menu label, device) in the order of the list in the settings."""
		labels = []
		for number, device in enumerate(config["devices"], 1):
			label = device["name"].replace("&", "&&")
			if device["address"] == config["defaultDevice"]:
				# Translators: marks the default device in the menu of devices.
				label = _("{name} (default)").format(name=label)
			if number < 10:
				label = f"&{number} {label}"
			labels.append((label, device))
		return labels

	def _onConfigSaved(self):
		wx.CallAfter(self._fillReadMenu)

	def _fillReadMenu(self):
		labels = self._deviceLabels(store.loadConfig())
		shown = [(label, device["address"]) for label, device in labels]
		if shown == self._readShown:
			return
		self._readShown = shown
		for item in list(self._readMenu.GetMenuItems()):
			self._readMenu.DestroyItem(item)
		self._readIds = {}
		for label, device in labels:
			self._readIds[self._readMenu.Append(wx.ID_ANY, label).GetId()] = device["address"]
		if not labels:
			# Translators: shown in the Read submenu when no scale was added.
			self._readMenu.Append(wx.ID_ANY, _("No devices")).Enable(False)

	def _onReadItem(self, evt):
		address = self._readIds.get(evt.GetId())
		if address is not None:
			wx.CallAfter(self._read, address)

	def _read(self, address):
		"""From the menu: show the window of this device, opening it when needed."""
		if self._window is not None and self._window.device["address"] == address:
			gui.mainFrame.prePopup()
			self._window.Raise()
			gui.mainFrame.postPopup()
			return
		device = next((d for d in store.loadConfig()["devices"] if d["address"] == address), None)
		if device is not None:
			self._toggle(device)

@@@ END

@@@ PATCH 10/10 | globalPlugins/bluetoothScaleReader/__init__.py | Popup uses the same labels
@@@ OLD
		menu = wx.Menu()
		ids = []
		for number, device in enumerate(devices, 1):
			label = device["name"].replace("&", "&&")
			if device["address"] == config["defaultDevice"]:
				# Translators: marks the default device in the menu of devices.
				label = _("{name} (default)").format(name=label)
			if number < 10:
				label = f"&{number} {label}"
			ids.append(menu.Append(wx.ID_ANY, label).GetId())
@@@ NEW
		menu = wx.Menu()
		ids = [menu.Append(wx.ID_ANY, label).GetId() for label, _device in self._deviceLabels(config)]
@@@ END
