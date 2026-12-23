import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # importing the scripts must not leave bytecode in the package

PKG = Path(__file__).resolve().parents[1]
SCRIPTS = PKG / "skills" / "life-arc" / "scripts"
LA = PKG / "skills" / "life-arc" / "assets"
CA = PKG / "skills" / "company-arc" / "assets"
FP = PKG / "skills" / "arc-forward-plan" / "assets"
sys.path.insert(0, str(SCRIPTS))


def run(script, *args):
    p = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj), encoding="utf-8")
