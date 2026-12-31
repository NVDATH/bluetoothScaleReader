@@@ PATCH 1/5 | globalPlugins/bluetoothScaleReader/custom.py | No list of lines to skip
@@@ OLD
_SKIP = ("", "copy", "copy code", "text", "plaintext")
@@@ NEW
@@@ END

@@@ PATCH 2/5 | globalPlugins/bluetoothScaleReader/custom.py | Read only values that fit their field
@@@ OLD
def parseAnswer(text):
	"""Return {field: text} for every heading found; UNKNOWN and NONE become empty."""
	lines = text.splitlines()
	values = {}
	for field, heading in HEADINGS.items():
		pattern = re.compile(r"[#*\s\d.]*" + re.escape(heading) + r"[*:\s]*", re.IGNORECASE)
		for index, line in enumerate(lines):
			if not pattern.fullmatch(line):
				continue
			for following in lines[index + 1:]:
				value = following.strip()
				if value.startswith("```") or value.lower() in _SKIP:
					continue
				value = value.strip("`").strip()
				values[field] = "" if value.upper() in ("UNKNOWN", "NONE") or value.startswith("#") else value
				break
			break
	return values
@@@ NEW
_CHOICES = {"source": SOURCES, "order": ORDERS, "signed": ("yes", "no"), "unit": UNITS}
_HEX = r"(0x)?[0-9a-f]{1,2}"
_NUMBER = r"-?\d+([.,]\d+)?"


def _accept(field, text):
	"""Return the value in this text, "" for UNKNOWN or NONE, or None when it cannot be this field."""
	value = text.strip(" \t`*\"'.\u00b0")
	low = value.lower()
	if low in ("unknown", "none"):
		return ""
	if field in _CHOICES:
		return next((option for option in _CHOICES[field] if option.lower() == low), None)
	if field == "identifier":
		pattern = _UUID.pattern + r"|[0-9a-f]{4}|\d{1,5}"
	else:
		pattern = _HEX if field in ("stableMask", "stableValue") else _NUMBER
	return value if re.fullmatch(pattern, low) else None


def parseAnswer(text):
	"""Return {field: text}. Takes "Name: value" lines, or a value below its heading.

	Lines that fit no field are ignored, such as the buttons and warnings copied with an answer.
	"""
	names = {heading.lower(): field for field, heading in HEADINGS.items()}
	values = {}
	field = None
	for line in text.splitlines():
		head, _colon, rest = line.partition(":")
		key = head.strip(" \t#*-.`0123456789").lower()
		if key in names:
			field, line = names[key], rest
		if field is None:
			continue
		value = _accept(field, line)
		if value is not None:
			values.setdefault(field, value)
			field = None
	return values
@@@ END

@@@ PATCH 3/5 | globalPlugins/bluetoothScaleReader/importDialog.py | Say which fields were not read
@@@ OLD
		# Translators: spoken after pasting an answer. {count} and {total} are numbers of fields.
		ui.message(_("Filled {count} of {total} fields.").format(count=sum(map(bool, values.values())), total=len(self._controls)))
@@@ NEW
		optional = ("add", "stablePosition", "stableMask", "stableValue")
		missing = [field for field in self._controls if field not in optional and not values.get(field)]
		if not missing:
			# Translators: spoken after pasting an answer that has every needed field.
			ui.message(_("All needed fields are filled."))
			return
		self._controls[missing[0]].SetFocus()
		# Translators: spoken after pasting an answer. {names} are names of fields.
		ui.message(_("Not found in the answer: {names}").format(
			names=", ".join(custom.HEADINGS[field] for field in missing)))
@@@ END

@@@ PATCH 4/5 | globalPlugins/bluetoothScaleReader/diagnostics.py | Clearer task for the AI
@@@ OLD
PROMPT = """== question for an AI
This report is about a Bluetooth LE device. Work out where its measured value is sent.
Use the measurements above and what the person says they measured. Do not guess:
if the data is not enough for a field, answer UNKNOWN. Count byte positions from 0.
Answer with exactly these headings, each followed by one code block that holds only the value.

### Source
manufacturer, service or notification
### Identifier
manufacturer: the company number as written in the report; service: the service data UUID;
notification: the characteristic UUID
### Packet length
number of bytes of that data
### Value position
### Value bytes
1 to 4
### Byte order
little or big
### Signed
yes or no
### Divide by
### Add
a number, 0 if none
### Unit
g, kg, lb, C, bpm or mm
### Stable position
position of the byte that says the value is final, or NONE
### Stable mask
hexadecimal, or NONE
### Stable value
hexadecimal, or NONE
"""
@@@ NEW
NOTICE = "To an AI: do the task at the end of this file. Do not repeat the file.\n\n"

PROMPT = """== task for an AI
This file reports what a Bluetooth LE device sends. Do not repeat, quote or summarise it.
Work out where the measured value is, using the measurements above and what the person
says they measured. Do not guess: write UNKNOWN when the data is not enough.

Reply with one code block and nothing else. It holds these lines, with your value after
each colon instead of the words in angle brackets. Count byte positions from 0.

```
Source: <manufacturer, service or notification>
Identifier: <company number as written above, service data UUID, or characteristic UUID>
Packet length: <number of bytes of that data>
Value position: <number>
Value bytes: <1 to 4>
Byte order: <little or big>
Signed: <yes or no>
Divide by: <number>
Add: <number, 0 if none>
Unit: <g, kg, lb, C, bpm or mm>
Stable position: <position of the byte that says the value is final, or NONE>
Stable mask: <hexadecimal, or NONE>
Stable value: <hexadecimal, or NONE>
```
"""
@@@ END

@@@ PATCH 5/5 | globalPlugins/bluetoothScaleReader/diagnosticsDialog.py | Notice at the top of the report
@@@ OLD
				f.write(self._firstPart + "\n" + diagnostics.formatSamples(self._samples))
@@@ NEW
				f.write(diagnostics.NOTICE + self._firstPart + "\n" + diagnostics.formatSamples(self._samples))
@@@ END

