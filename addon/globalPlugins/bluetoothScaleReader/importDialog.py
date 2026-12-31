# -*- coding: utf-8 -*-
"""Set up a device from the answer an AI gave about a report."""

import glob
import json
import os

import addonHandler
import api
import gui
import ui
import wx
from gui import guiHelper

from . import custom, dialogs, store

addonHandler.initTranslation()


def _reports():
	"""Return (path, content) of every report, newest first."""
	found = []
	for path in sorted(
		glob.glob(os.path.join(glob.escape(store.DATA_DIR), "reports", "*.json")),
		reverse=True,
	):
		try:
			with open(path, "r", encoding="utf-8") as f:
				found.append((path, json.load(f)))
		except (OSError, ValueError):
			pass
	return found


class ImportDialog(dialogs._Dialog):
	def __init__(self, parent):
		# Translators: title of a dialog.
		super().__init__(parent, title=_("Import device settings"))
		self.device = None
		self._reports = _reports()
		self._controls = {}
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		# Translators: label of the choice of the report the settings belong to.
		self.report = helper.addLabeledControl(
			_("&Report:"),
			wx.Choice,
			choices=[
				f"{content.get('name', '')} ({os.path.basename(path)})" for path, content in self._reports
			],
		)
		if self._reports:
			self.report.SetSelection(0)
		# Translators: a button that fills all fields from the answer on the clipboard.
		self.paste = helper.addItem(wx.Button(self, label=_("&Paste whole answer")))
		self.paste.Bind(wx.EVT_BUTTON, self._onPaste)
		# Translators: label of a field.
		self.name = helper.addLabeledControl(_("Device &name:"), wx.TextCtrl)
		# Translators: label of a field. Where the device sends its value.
		self._addChoice(helper, "source", _("&Source:"), custom.SOURCES)
		# Translators: label of a field.
		self._addText(helper, "identifier", _("&Identifier (company number or UUID):"))
		# Translators: label of a field.
		self._addText(helper, "length", _("Packet &length:"))
		# Translators: label of a field.
		self._addText(helper, "position", _("Value p&osition, counted from 0:"))
		# Translators: label of a field.
		self._addText(helper, "bytes", _("Number of value &bytes:"))
		# Translators: label of a field.
		self._addChoice(helper, "order", _("Byte or&der:"), custom.ORDERS)
		# Translators: label of a field: whether the value can be negative.
		self._addChoice(helper, "signed", _("Si&gned:"), ("no", "yes"))
		# Translators: label of a field.
		self._addText(helper, "divide", _("Di&vide by:"))
		# Translators: label of a field.
		self._addText(helper, "add", _("&Add (empty for none):"))
		# Translators: label of a field.
		self._addChoice(helper, "unit", _("&Unit:"), custom.UNITS)
		# Translators: label of a field.
		self._addText(helper, "stablePosition", _("Stable b&yte position (empty for none):"))
		# Translators: label of a field.
		self._addText(helper, "stableMask", _("Stable &mask (hex):"))
		# Translators: label of a field.
		self._addText(helper, "stableValue", _("Stable valu&e (hex):"))
		self._finish(helper, wx.OK | wx.CANCEL)
		self.Bind(wx.EVT_BUTTON, self._onOk, id=wx.ID_OK)
		self.report.SetFocus()

	def _addText(self, helper, field, label):
		self._controls[field] = helper.addLabeledControl(label, wx.TextCtrl)

	def _addChoice(self, helper, field, label, options):
		control = helper.addLabeledControl(label, wx.Choice, choices=list(options))
		self._controls[field] = control

	def _value(self, field):
		control = self._controls[field]
		if isinstance(control, wx.Choice):
			return control.GetStringSelection()
		return control.GetValue().strip()

	def _onPaste(self, evt):
		try:
			values = custom.parseAnswer(api.getClipData())
		except (OSError, TypeError):
			values = {}
		for field, value in values.items():
			control = self._controls[field]
			if isinstance(control, wx.Choice):
				index = control.FindString(value)
				control.SetSelection(index)
			else:
				control.SetValue(value)
		optional = ("add", "stablePosition", "stableMask", "stableValue")
		missing = [field for field in self._controls if field not in optional and not values.get(field)]
		if not missing:
			# Translators: spoken after pasting an answer that has every needed field.
			ui.message(_("All needed fields are filled."))
			return
		self._controls[missing[0]].SetFocus()
		# Translators: spoken after pasting an answer. {names} are names of fields.
		ui.message(
			_("Not found in the answer: {names}").format(
				names=", ".join(custom.HEADINGS[field] for field in missing),
			),
		)

	def _error(self, text, control):
		gui.messageBox(text, self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
		control.SetFocus()

	def _onOk(self, evt):
		index = self.report.GetSelection()
		if not 0 <= index < len(self._reports):
			# Translators: an error.
			self._error(_("Create a report of the device first."), self.report)
			return
		content = self._reports[index][1]
		name = self.name.GetValue().strip()
		if not name:
			# Translators: an error.
			self._error(_("Enter a name."), self.name)
			return
		try:
			spec = custom.validate({field: self._value(field) for field in self._controls})
		except custom.FieldError as e:
			# Translators: an error. The focus moves to the wrong field.
			self._error(_("This field is missing or not valid."), self._controls[e.field])
			return
		profile = custom.CustomProfile(spec)
		lines, total = [], 0
		for number, sample in enumerate(content.get("samples", []), 1):
			values = profile.decodeSample(sample)
			total += len(values)
			# Translators: one measurement of the report decoded with the imported settings.
			lines.append(
				_("Measurement {number}, you wrote: {measured}. Read: {values}").format(
					number=number,
					measured=sample.get("measured") or "-",
					values=", ".join(f"{value:g} {spec['unit']}" for value in values[:5]) or "-",
				),
			)
		if not total:
			# Translators: an error.
			self._error(_("These settings read no value from the report."), self._controls["source"])
			return
		# Translators: asked after the settings were tried on the report.
		question = "\n".join(lines + [_("Are these values right?")])
		if gui.messageBox(question, self.GetTitle(), wx.YES_NO | wx.NO_DEFAULT, self) != wx.YES:
			return
		self.device = {
			"address": content["address"],
			"name": name,
			"profile": custom.PROFILE_ID,
			"kind": profile.kind,
			"spec": spec,
		}
		self.EndModal(wx.ID_OK)
