import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_pin_matches_package_and_lock():
    pin = json.loads((ROOT / "config" / "electron_pin.json").read_text())
    pkg = json.loads((ROOT / "app" / "package.json").read_text())
    lock = json.loads((ROOT / "app" / "package-lock.json").read_text())
    assert pin["version"] == pkg["dependencies"]["electron"] == "45.6.1"
    assert lock["packages"]["node_modules/electron"]["version"] == "45.6.1"
