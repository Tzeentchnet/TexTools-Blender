"""Print the notes for a GitHub release, made from CHANGELOG.md:

	python .github/release_notes.py v1.7.0

It stops with an error if the tag, the manifest, and the changelog don't match.
"""
import datetime
import pathlib
import re
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent

INSTALL = """## Install

1. Download `textools-{version}.zip` below.
2. In Blender, open **Edit > Preferences > Get Extensions**.
3. Click the arrow in the top right corner and choose **Install from Disk**."""


def get_notes(tag, version, changelog):
	"""Returns the notes and a list of problems"""
	problems = []
	if tag != f"v{version}":
		problems.append(f"The tag is {tag}, but the version in blender_manifest.toml is {version}")

	section = re.search(rf"^## {re.escape(version)} \(([^)\n]*)\)\n(.*?)(?=^## |\Z)", changelog, re.MULTILINE | re.DOTALL)
	if not section:
		return "", [*problems, f"CHANGELOG.md has no section '## {version} (date)'"]
	date, text = section[1], section[2].strip()
	try:
		datetime.date.fromisoformat(date)
	except ValueError:
		problems.append(f"CHANGELOG.md has '{date}' in place of the date of {version}, such as 2026-12-31")

	# The links are at the end of the section
	text, *links = re.split(r"^(?=\[[^\]]+\]: )", text, flags=re.MULTILINE)
	missing = set(re.findall(r"\]\[([^\]]+)\]", text)) - {link[1:link.index("]")] for link in links}
	if missing:
		problems.append(f"The section of {version} in CHANGELOG.md uses links that it doesn't define: {', '.join(sorted(missing))}")
	others = set(re.findall(r"/(?:blob|tree)/([^/\s)]+)/", section[2])) - {f"v{version}"}
	if others:
		problems.append(f"The section of {version} in CHANGELOG.md has links to {', '.join(sorted(others))} in place of v{version}")

	# The title of the release takes the place of the heading of the section
	text = re.sub(r"^###", "##", text.strip(), flags=re.MULTILINE)
	return "\n\n".join(filter(None, (text, INSTALL.format(version=version), "".join(links).strip()))) + "\n", problems


if __name__ == "__main__":
	if len(sys.argv) != 2:
		sys.exit(__doc__)
	manifest = tomllib.loads((ROOT / "blender_manifest.toml").read_text(encoding="utf-8"))
	notes, problems = get_notes(sys.argv[1], manifest["version"], (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
	if problems:
		sys.exit("\n".join(problems))
	sys.stdout.reconfigure(encoding="utf-8")
	print(notes, end="")
