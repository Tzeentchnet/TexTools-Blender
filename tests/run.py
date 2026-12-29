"""Run the TexTools tests in a background Blender:

	blender --background --factory-startup --python tests/run.py -- [module or test name ...]

Without names every tests/test_*.py module runs. Exits with 1 if a test fails.
"""
import os
import sys
import traceback
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True


def main():
	names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	loader = unittest.TestLoader()
	if names:
		suite = loader.loadTestsFromNames(names)
	else:
		suite = loader.discover(HERE, pattern="test_*.py", top_level_dir=HERE)
	result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
	return result.wasSuccessful()


try:
	ok = main()
except BaseException:
	traceback.print_exc()
	ok = False
sys.stdout.flush()
sys.stderr.flush()
os._exit(0 if ok else 1)
