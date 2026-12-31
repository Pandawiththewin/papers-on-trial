import pytest
from vault_keys import make_key

from pot.vault.sign import SignatureError, sign_file, verify_bytes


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
