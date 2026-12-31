import base64

import pytest
from vault_keys import make_key

from pot.vault.sign import SignatureError, is_canonical_signature, sign_file, verify_bytes


def test_a_signature_fits_its_file_and_its_key(tmp_path):
    key, signers = make_key(tmp_path / "keys")
    path = tmp_path / "report.json"
    path.write_bytes(b'{"a": 1}\n')
    signature = sign_file(path, key)
    assert signature.name == "report.json.sig"
    assert verify_bytes(path.read_bytes(), signature, signers)
    assert not verify_bytes(b'{"a": 2}\n', signature, signers)
    _, other_signers = make_key(tmp_path / "keys", "other")
    assert not verify_bytes(path.read_bytes(), signature, other_signers)


def test_signing_again_replaces_the_old_signature(tmp_path):
    key, signers = make_key(tmp_path / "keys")
    path = tmp_path / "report.json"
    path.write_bytes(b"one")
    sign_file(path, key)
    path.write_bytes(b"two")
    assert verify_bytes(b"two", sign_file(path, key), signers)


def spoiled_signatures(good: bytes):
    """Name to bytes: the same signature with something added or written differently."""
    lines = good.split(b"\n")
    begin, end = lines[0], lines[-2]
    blob = base64.b64decode(b"".join(lines[1:-2]))

    def armour(data, width=70):
        text = base64.b64encode(data)
        return b"\n".join([begin, *(text[i : i + width] for i in range(0, len(text), width)), end, b""])

    assert armour(blob) == good
    longer_namespace = blob.replace(b"\x00\x00\x00\x00\x00\x00\x00\x06sha512", b"\x00\x00\x00\x03row\x00\x00\x00\x06sha512")
    assert longer_namespace != blob
    return {
        "text after": good + b"93436 0.0123\n",
        "a second newline": good + b"\n",
        "no newline": good[:-1],
        "text before": b"93436 0.0123\n" + good,
        "Windows line ends": good.replace(b"\n", b"\r\n"),
        "a space at a line end": good.replace(b"\n", b" \n", 2),
        "other line width": armour(blob, 64),
        "one long line": armour(blob, 1000),
        "an empty line": good.replace(b"\n", b"\n\n", 1),
        "bytes after the blob": armour(blob + b"93436"),
        "a short blob": armour(blob[:-1]),
        "a filled reserved field": armour(longer_namespace),
        "other magic": armour(b"SSHSIH" + blob[6:]),
        "other version": armour(blob[:9] + b"\x02" + blob[10:]),
        "not base64": good.replace(lines[2][:1], b"!", 1),
        "nothing": b"",
    }


def test_only_the_standard_form_of_a_signature_counts(tmp_path):
    key, signers = make_key(tmp_path / "keys")
    path = tmp_path / "report.json"
    path.write_bytes(b"one")
    signature = sign_file(path, key)
    good = signature.read_bytes()
    assert is_canonical_signature(good)
    for name, data in spoiled_signatures(good).items():
        assert not is_canonical_signature(data), name
        signature.write_bytes(data)
        assert not verify_bytes(b"one", signature, signers), name
    signature.write_bytes(good)
    assert verify_bytes(b"one", signature, signers)


def test_a_missing_key_is_an_error_without_details(tmp_path):
    path = tmp_path / "report.json"
    path.write_bytes(b"one")
    with pytest.raises(SignatureError) as caught:
        sign_file(path, tmp_path / "SECRETVALUE")
    assert "SECRETVALUE" not in str(caught.value)


def test_a_damaged_signature_does_not_verify(tmp_path):
    _, signers = make_key(tmp_path / "keys")
    bad = tmp_path / "bad.sig"
    bad.write_bytes(b"not a signature")
    assert not verify_bytes(b"one", bad, signers)
    assert not verify_bytes(b"one", tmp_path / "missing.sig", signers)
