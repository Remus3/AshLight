"""LIVE-DATA-INSTALLED: a scratch checkout and a scratch installed copy under
tmp_path for the tests of the live tools and watch sources. The resolver
(server/al/paths.py installed_data_dir) finds the copy through
AL_SIDECAR_ROOT, as it does on the dev host. A non-test module so no test
file imports another."""

from server.al import paths


def two_homes(tmp_path, monkeypatch, installed=True):
    """(checkout root, its runtime dir, the installed data dir); with
    installed=False the copy is absent (no marker, no folder)."""
    root = tmp_path / "repo"
    runtime = root / "ops" / "runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    home = tmp_path / "sidecar" / paths.INSTALL_DIR
    for key in (paths.HOME_ENV, paths.RUNTIME_ENV):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(paths.SIDECAR_ENV, str(tmp_path / "sidecar"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lad"))
    monkeypatch.setattr(paths, "repo_root", lambda: root)
    data = home.resolve() / paths.DATA_DIR
    if installed:
        data.mkdir(parents=True)
        (home / paths.MARKER_NAME).write_text("{}", encoding="ascii")
    return root, runtime, data


def files(folder):
    """{relative path: (bytes, mtime)} of every file under folder."""
    return {p.relative_to(folder).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in folder.rglob("*") if p.is_file()}
