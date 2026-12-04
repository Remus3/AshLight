"""Test helper: point server.al.plug at a scratch folder for one test.

TEST-WORN-GAP-HOLDER-FLAKE: plug.reset() drops every server.al.plug.*
entry from sys.modules, so the next discovery imported fresh module
objects. A test file that bound 'from server.al.plug import worngap' at
import time then held a stale copy, and isinstance(core.worn_gap,
worngap.Holder) failed when an earlier test on the same xdist worker had
swapped the plug folder. This helper saves the real plug modules (the
sys.modules entries and the package attributes) before the swap and puts
the very same objects back afterwards, so discovery finds them again and
imports nothing twice.
"""

import contextlib
import sys

from server.al import plug


@contextlib.contextmanager
def plug_folder(tmp_path, name="plugs"):
    """Yield an empty folder under tmp_path that stands in for the real
    plug folder; the real plug modules come back unchanged afterwards."""
    folder = tmp_path / name
    folder.mkdir()
    prefix = plug.__name__ + "."
    saved_mods = {k: m for k, m in sys.modules.items() if k.startswith(prefix)}
    saved_attrs = {k[len(prefix):]: m for k, m in saved_mods.items()
                   if "." not in k[len(prefix):]
                   and getattr(plug, k[len(prefix):], None) is m}
    saved_path = list(plug.__path__)
    plug.__path__[:] = [str(folder)]
    plug.reset()
    try:
        yield folder
    finally:
        plug.__path__[:] = saved_path
        plug.reset()
        # drop the scratch modules' package attributes, keep everything else
        for attr, val in list(vars(plug).items()):
            if (attr not in saved_attrs and isinstance(val, type(sys))
                    and getattr(val, "__name__", "") == prefix + attr):
                delattr(plug, attr)
        sys.modules.update(saved_mods)
        for attr, mod in saved_attrs.items():
            setattr(plug, attr, mod)
