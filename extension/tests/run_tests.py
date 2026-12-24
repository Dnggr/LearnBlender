"""Runs every test_*.py beside this file. Start it with `npm run test:blender`."""

import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS.parent))

suite = unittest.defaultTestLoader.discover(str(TESTS), pattern="test_*.py")
result = unittest.TextTestRunner(verbosity=2).run(suite)
if result.testsRun == 0:
    sys.exit(f"No tests found in {TESTS}")
if not result.wasSuccessful():
    sys.exit(1)
