"""Shared paths for the tests."""
import os
import sys
from pathlib import Path

# The scripts run in child processes; neither they nor the tests leave bytecode in the package.
sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

# The built pages must not depend on what this machine has installed: tests that want the detection engine name it
# themselves (ENGINE_UNDER_TEST, from DOCKET_DISCLOSURE_ENGINE); every other build runs the built-in screen.
import atexit
import shutil
import tempfile
ENGINE_UNDER_TEST = os.environ.pop("DOCKET_DISCLOSURE_ENGINE", None)
os.environ.pop("CLAUDE_CONFIG_DIR", None)
_EMPTY_HOME = tempfile.mkdtemp(prefix="docket-test-home-")
atexit.register(shutil.rmtree, _EMPTY_HOME, True)
os.environ["HOME"] = os.environ["USERPROFILE"] = _EMPTY_HOME

ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "skills" / "matter-docket" / "scripts"
DU = ROOT / "skills" / "docket-update" / "scripts"
FIX = Path(__file__).resolve().parent / "fixtures"
EXAMPLE = ROOT / "skills" / "matter-docket" / "assets" / "docket.example.json"
