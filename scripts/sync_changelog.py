#!/usr/bin/env python3
"""Copy a section of changelog.md into addon_changelog of buildVars.py.

The text is written as a string literal, so that xgettext puts it in the .pot file.
The section is the one of CHANGELOG_VERSION or of the pushed tag, else the topmost one.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "changelog.md"
BUILD_VARS = ROOT / "buildVars.py"

START_MARK = "# CHANGELOG-START"
END_MARK = "# CHANGELOG-END"


def get_version_from_ref() -> str | None:
	ref = os.environ.get("GITHUB_REF", "")
	if ref.startswith("refs/tags/v"):
		return ref[len("refs/tags/v") :]
	return None


def get_section_by_version(text: str, version: str) -> str:
	pattern = re.compile(
		rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)",
		flags=re.MULTILINE | re.DOTALL,
	)
	match = pattern.search(text)
	if not match:
		raise SystemExit(f"No '## {version}' heading in changelog.md")
	return match.group(1).strip()


def get_topmost_section(text: str) -> str:
	parts = re.split(r"^## .*$", text, flags=re.MULTILINE)
	if len(parts) < 2:
		raise SystemExit("No '## ' heading in changelog.md")
	return parts[1].strip()


def inject(build_vars_text: str, changelog_body: str) -> str:
	safe_body = changelog_body.replace('"""', '\\"\\"\\"')
	pattern = re.compile(
		re.escape(START_MARK) + r".*?" + re.escape(END_MARK),
		flags=re.DOTALL,
	)
	# With the trailing comma, so that the add-trailing-comma hook leaves it alone.
	replacement = f'{START_MARK}\n        """{safe_body}""",\n        {END_MARK}'
	# A function, so that backslashes in the changelog are kept as they are.
	new_text, count = pattern.subn(lambda _match: replacement, build_vars_text)
	if count == 0:
		raise SystemExit(f"No {START_MARK} ... {END_MARK} markers in buildVars.py")
	return new_text


def main() -> None:
	changelog_text = CHANGELOG.read_text(encoding="utf-8")

	version = os.environ.get("CHANGELOG_VERSION") or get_version_from_ref()
	if version:
		body = get_section_by_version(changelog_text, version)
		print(f"Using the changelog of version {version}")
	else:
		body = get_topmost_section(changelog_text)
		print("No version given, using the topmost section of changelog.md")

	build_vars_text = BUILD_VARS.read_text(encoding="utf-8")
	BUILD_VARS.write_text(inject(build_vars_text, body), encoding="utf-8")
	print("addon_changelog in buildVars.py was updated")


if __name__ == "__main__":
	sys.exit(main())
