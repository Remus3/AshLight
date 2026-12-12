"""CI-TEST-RUNTIME-RED: a script child under safe_path (as the embed's ._pth
implies) imports its sibling module once the leg's path0 hook ran at site
time - the loop_merge.py `hold` red (rc 1, sibling import missing)."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ci_runtime_leg as leg  # noqa: E402


def test_script_child_imports_its_sibling_under_safe_path(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / (leg.PATH0_MODULE + ".py")).write_text(leg.PATH0_SRC, "ascii")
    (site / "sitecustomize.py").write_text(
        "import %s\n%s.apply()\n" % (leg.PATH0_MODULE, leg.PATH0_MODULE), "ascii")
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "al_sibling_mod.py").write_text("VALUE = 'sibling ok'\n", "ascii")
    (tools / "main_script.py").write_text(
        "import sys, al_sibling_mod\nprint(al_sibling_mod.VALUE, sys.argv[1])\n", "ascii")
    env = dict(os.environ, PYTHONPATH=str(site))
    out = subprocess.run([sys.executable, "-P", str(tools / "main_script.py"), "x"],
                         cwd=str(tmp_path), env=env, capture_output=True, text=True,
                         timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "sibling ok x"
