"""TEST-GAP-STRUCTURE-ONLY: behaviour of server/al/filehash.py on a missing
or unreadable path and at the block boundary. The one-form check is
tests/test_file_sha256_one_form.py."""

import hashlib

import pytest

from server.al import filehash


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        filehash.file_sha256(tmp_path / "absent.bin")


def test_a_directory_raises_oserror(tmp_path):
    with pytest.raises(OSError):
        filehash.file_sha256(tmp_path)


@pytest.mark.parametrize("size", [
    filehash.CHUNK - 1, filehash.CHUNK, filehash.CHUNK + 1, 2 * filehash.CHUNK])
def test_block_boundaries_hash_every_byte(tmp_path, size):
    blob = (b"0123456789abcdef" * (size // 16 + 1))[:size]
    f = tmp_path / "blob.bin"
    f.write_bytes(blob)
    assert filehash.file_sha256(f) == (hashlib.sha256(blob).hexdigest(), size)


def test_line_ends_are_hashed_as_stored(tmp_path):
    f = tmp_path / "crlf.txt"
    f.write_bytes(b"a\r\n\x1a\x00b")
    assert filehash.file_sha256(f) == (
        hashlib.sha256(b"a\r\n\x1a\x00b").hexdigest(), 6)
