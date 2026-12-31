# -*- coding: utf-8 -*-
"""Add a Xiaomi S200/S400 scale, with the bindkey from the Xiaomi account."""

import os
import re
import threading

import addonHandler
import gui
import ui
import wx
from gui import guiHelper
from logHandler import log

from . import dialogs, store, xiaomi, xiaomi_cloud
from .profiles import KIND_BODY

addonHandler.initTranslation()


def _accountPath():
	return store.ACCOUNT_PATH


class XiaomiScaleDialog(dialogs._Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Add Xiaomi scale"))
		self.device = None
		self._items = []
		self._closed = False
		self._busy = False
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		self.list = dialogs.makeList(
			self,
			helper,
			# Translators: label of the list of scales of the Xiaomi account.
			_("Sc&ales in the account:"),
			(
				# Translators: a column of the list of scales of the Xiaomi account.
				(_("Name"), 200),
				# Translators: a column of the list of scales of the Xiaomi account.
				(_("Model"), 180),
				# Translators: a column of the list of scales of the Xiaomi account.
				(_("Address"), 160),
			),
			(560, 130),
		)
		buttons = guiHelper.ButtonHelper(wx.HORIZONTAL)
		# Translators: a button that signs in to Xiaomi if needed and lists the scales.
		self.get = buttons.addButton(self, label=_("&Get scales from the account"))
		self.get.Bind(wx.EVT_BUTTON, self._onGet)
		# Translators: a button that removes the saved Xiaomi sign-in.
		self.signOut = buttons.addButton(self, label=_("Sign &out"))
		self.signOut.Bind(wx.EVT_BUTTON, self._onSignOut)

		helper.addItem(buttons)
		# Translators: label of a field.
		self.name = helper.addLabeledControl(_("&Name:"), wx.TextCtrl)
		# Translators: label of a field.
		self.address = helper.addLabeledControl(_("&Bluetooth address:"), wx.TextCtrl)
		# Translators: label of the field for the 32 character key that decrypts the scale data.
		self.key = helper.addLabeledControl(_("Bind&key:"), wx.TextCtrl, size=(300, -1))
		self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, self._onSelect)
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.Bind(wx.EVT_BUTTON, self._onCancel, id=wx.ID_CANCEL)
		self._setBusy(False)
		self.get.SetFocus()

	def _onCancel(self, evt):
		# A running sign-in cannot be interrupted; its result is ignored.
		self._closed = True
		evt.Skip()

	def _setBusy(self, busy):
		self._busy = busy
		if busy and (self.get.HasFocus() or self.signOut.HasFocus()):
			self.list.SetFocus()
		self.get.Enable(not busy)
		self.signOut.Enable(not busy and os.path.isfile(_accountPath()))

	def _onGet(self, evt):
		if self._busy:
			return
		self._setBusy(True)
		# Translators: spoken while the list of scales is being fetched.
		ui.message(_("Connecting to Xiaomi."))
		threading.Thread(target=self._fetch, name="BluetoothScaleReaderXiaomi", daemon=True).start()

	def _fetch(self):
		try:
			items = self._fetchScales()
		except xiaomi_cloud.CloudError as e:
			wx.CallAfter(self._onFailed, str(e))
		except Exception as e:
			# The exception text can hold addresses with sign-in data, so only its type is logged.
			log.error("bluetoothScaleReader: Xiaomi request failed: %s" % type(e).__name__)
			# Translators: an error when the Xiaomi server cannot be used.
			wx.CallAfter(self._onFailed, _("Could not connect to Xiaomi."))
		else:
			if items is not None:
				wx.CallAfter(self._onFetched, items)

	def _signIn(self):
		"""Return a cloud session, or None when the dialog was closed."""
		path = _accountPath()
		session = None
		account = xiaomi_cloud.load_account(path)
		if account:
			try:
				session = xiaomi_cloud.Session(*account)
			except xiaomi_cloud.SignInExpired:
				xiaomi_cloud.forget_account(path)
		if session is None:
			opener, loginUrl, waitUrl = xiaomi_cloud.qr_start()
			if self._closed or not loginUrl.startswith("https://"):
				return None
			wx.CallAfter(self._openSignIn, loginUrl)
			account = xiaomi_cloud.qr_wait(opener, waitUrl)
			if self._closed:
				return None
			os.makedirs(store.DATA_DIR, exist_ok=True)
			xiaomi_cloud.save_account(path, *account)
			session = xiaomi_cloud.Session(*account)
		return session

	def _fetchScales(self):
		session = self._signIn()
		if session is None:
			return None
		devices = session.devices()
		items = [d for d in devices if xiaomi_cloud.is_scale(d)]
		items = items or [d for d in devices if str(d.get("did", "")).startswith("blt.")]
		for item in items:
			if self._closed:
				return None
			try:
				item["bindkey"] = session.beacon_key(item["region"], str(item.get("did")))
			except Exception:
				item["bindkey"] = ""
		return items

	def _openSignIn(self, url):
		if self._closed or not self:
			return
		# Translators: spoken when the sign-in page is opened.
		ui.message(_("Sign in to Xiaomi in the browser, then come back here."))
		os.startfile(url)

	def _onFailed(self, message):
		if self._closed or not self:
			return
		self._setBusy(False)
		gui.messageBox(message, self.GetTitle(), wx.OK | wx.ICON_ERROR, self)

	def _onFetched(self, items):
		if self._closed or not self:
			return
		self._setBusy(False)
		self._items = items
		# Translators: spoken after the list of scales was fetched.
		ui.message(_("Scales found: {count}").format(count=len(items)))
		dialogs.fillList(
			self.list,
			[(str(d.get("name", "")), str(d.get("model", "")), str(d.get("mac", "")).upper()) for d in items],
		)
		if items:
			self.list.SetFocus()

	def _onSignOut(self, evt):
		try:
			xiaomi_cloud.forget_account(_accountPath())
		except OSError:
			# Translators: an error.
			ui.message(_("Could not sign out."))
			return
		self._items = []
		self.list.DeleteAllItems()
		self.get.SetFocus()
		self._setBusy(False)
		# Translators: spoken after the saved sign-in was removed.
		ui.message(_("Signed out."))

	def _onSelect(self, evt):
		index = self.list.GetFirstSelected()
		if not 0 <= index < len(self._items):
			return
		item = self._items[index]
		self.name.SetValue(str(item.get("name", "")))
		self.address.SetValue(str(item.get("mac", "")).upper())
		self.key.SetValue(item.get("bindkey", ""))

	def _onOk(self, evt):
		name = self.name.GetValue().strip()
		digits = re.sub(r"[\s:-]", "", self.address.GetValue()).upper()
		key = self.key.GetValue().strip().lower()
		if not name or not re.fullmatch(r"[0-9A-F]{12}", digits) or not re.fullmatch(r"[0-9a-f]{32}", key):
			# Translators: an error in the Add Xiaomi scale dialog.
			gui.messageBox(
				_("Enter a name, a Bluetooth address and a bindkey of 32 characters."),
				self.GetTitle(),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		try:
			protected = store.protect(key)
		except OSError:
			# Translators: an error.
			gui.messageBox(_("Could not encrypt the bindkey."), self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
			return
		self._closed = True
		self.device = {
			"address": ":".join(digits[i : i + 2] for i in range(0, 12, 2)),
			"name": name,
			"profile": xiaomi.PROFILE_ID,
			"kind": KIND_BODY,
			"bindkey": protected,
		}
		self.EndModal(wx.ID_OK)
