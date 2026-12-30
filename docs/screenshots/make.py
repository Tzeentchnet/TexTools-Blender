"""Makes the images of the manual: captures Blender, then crops and labels the captures.

	python docs/screenshots/make.py --blender <path to blender>          all the images
	python docs/screenshots/make.py --blender <path> rectify bake-setup  only these

See README.md in this folder.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True

import compose  # noqa: E402

SCENES = {  # Size of the Blender window. None runs without a window.
	'addon_preferences': (1300, 1323),
	'bake': (2100, 1180),
	'bake_cage': (1700, 1250),
	'bake_mode_menu': (1700, 1323),
	'bake_samples': None,
	'banner_bake': None,  # For artwork.py
	'banner_render': None,
	'color_id': (1500, 1050),
	'install': (1700, 1250),
	'layout_panel': (1700, 1323),
	'mesh_uv_tools': (1500, 1050),
	'model_tools': (1500, 900),
	'overview': (2100, 1180),
	'uv_tools': (1700, 1250),
}
TIME_LIMIT = 150  # Seconds for one Blender process


def main():
	options = parse_arguments()
	names = options.images or sorted(compose.IMAGES)
	scenes = sorted({scene for name in names for scene in compose.IMAGES[name][0]})
	raw_folder = os.path.join(options.work, 'raw')
	os.makedirs(raw_folder, exist_ok=True)
	os.makedirs(options.out, exist_ok=True)

	failed = set()
	if not options.reuse:
		print(f"Capturing {len(scenes)} scenes")
		with ThreadPoolExecutor(options.jobs) as pool:
			results = pool.map(lambda scene: capture_scene(options.blender, options.work, scene), scenes)
			for scene, error in zip(scenes, results):
				print(f"  {scene}: {error or 'done'}")
				if error:
					failed.add(scene)

	print(f"Writing images to {options.out}")
	compose.load_captures(raw_folder)
	skipped = 0
	for name in names:
		missing = failed.intersection(compose.IMAGES[name][0])
		if missing:
			skipped += 1
			print(f"  {name}: skipped, no captures from {', '.join(sorted(missing))}")
		else:
			print("  " + compose.save(name, options.out))
	return 1 if skipped else 0


def parse_arguments():
	parser = argparse.ArgumentParser(description="Makes the images of the TexTools manual.")
	parser.add_argument('images', nargs='*', metavar='image', help="file names without .png; all of them if left out")
	parser.add_argument('--blender', default=shutil.which('blender'), help="path of Blender, if it isn't on PATH")
	parser.add_argument('--out', default=os.path.join(REPO, 'docs', 'ui'), help="folder for the images")
	parser.add_argument('--work', default=os.path.join(tempfile.gettempdir(), 'textools-screenshots'), help="folder for the captures and logs")
	parser.add_argument('--jobs', type=int, default=3, help="number of Blender windows at the same time")
	parser.add_argument('--reuse', action='store_true', help="use the captures of the last run, to try out changes in compose.py")
	options = parser.parse_args()
	unknown = [name for name in options.images if name not in compose.IMAGES]
	if unknown:
		parser.error(f"unknown image: {', '.join(unknown)}. Choose from: {', '.join(sorted(compose.IMAGES))}")
	if not options.reuse and not (options.blender and os.path.isfile(options.blender)):
		parser.error("Blender not found, give its path with --blender")
	options.work = os.path.abspath(options.work)
	return options


def run_blender(blender, work, scene, *arguments):
	"""Run Blender with settings of its own, so that neither the user's settings nor another scene matter"""
	profile = os.path.join(work, 'profiles', scene)
	os.makedirs(profile, exist_ok=True)
	with open(os.path.join(work, scene + '.log'), 'a', encoding='utf-8') as log:
		process = subprocess.run(
			[blender, *arguments], env={**os.environ, 'BLENDER_USER_RESOURCES': profile},
			stdout=log, stderr=subprocess.STDOUT, timeout=TIME_LIMIT)
	return process.returncode


def capture_scene(blender, work, scene):
	"""Returns what went wrong, or None"""
	log = os.path.join(work, scene + '.log')
	open(log, 'w').close()
	try:
		if scene == 'addon_preferences' and not install_extension(blender, work, scene):
			return f"can't install the extension, see {log}"
		size = SCENES[scene]
		if size:
			window = ('--no-window-focus', '--enable-event-simulate', '--window-geometry', '40', '40', *map(str, size))
		else:
			window = ('--background',)
		code = run_blender(
			blender, work, scene, '--factory-startup', *window,
			'--python', os.path.join(HERE, 'session.py'), '--', scene, os.path.join(work, 'raw'), *map(str, size or ()))
	except subprocess.TimeoutExpired:
		return f"stopped after {TIME_LIMIT} seconds, see {log}"
	return f"failed, see {log}" if code else None


def install_extension(blender, work, scene):
	folder = os.path.join(work, 'package')
	os.makedirs(folder, exist_ok=True)
	for old in glob.glob(os.path.join(folder, 'textools-*.zip')):
		os.remove(old)
	if run_blender(blender, work, scene, '--command', 'extension', 'build', '--source-dir', REPO, '--output-dir', folder):
		return False
	package = glob.glob(os.path.join(folder, 'textools-*.zip'))[0]
	return run_blender(blender, work, scene, '--command', 'extension', 'install-file', '--repo', 'user_default', '--enable', package) == 0


if __name__ == "__main__":
	sys.exit(main())
