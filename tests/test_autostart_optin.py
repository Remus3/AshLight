"""TEST-AUTOSTART-OPTIN-FAIL-CLOSED: read_optin is the fail-closed gate of
the logon autostart (decision 0011). Only {"enabled": true} turns it on;
anything else reads False and never raises."""

import pytest

from server.al.autostart_entry import read_optin


def test_enabled_true_reads_true(tmp_path):
    p = tmp_path / "autostart.json"
    p.write_text('{"enabled": true}', encoding="utf-8")
    assert read_optin(p) is True


def test_missing_file_reads_false(tmp_path):
    assert read_optin(tmp_path / "absent.json") is False


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{not json",
        b"\xff\xfe\x80{\"enabled\": true}",
        b"[true]",
        b'{"enabled": 1}',
        b'{"enabled": "true"}',
        b'{"enabled": false}',
    ],
    ids=[
        "empty",
        "invalid-json",
        "non-utf8",
        "json-list",
        "int-one",
        "string-true",
        "false",
    ],
)
def test_bad_or_off_content_reads_false(tmp_path, raw):
    p = tmp_path / "autostart.json"
    p.write_bytes(raw)
    assert read_optin(p) is False
