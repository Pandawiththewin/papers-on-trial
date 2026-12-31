"""Signing reports with ssh-keygen, which ships with Windows and with Git.

What a good signature proves: a program that could read the private key, which
lives inside the vault, signed exactly these bytes. What it does not prove: that
the release program was that program. Everything runs as one Windows user, so
code running while the vault is open could read the key as well.
"""

import base64
import binascii
import os
import shutil
import subprocess
import sys
from pathlib import Path

SIGNER = "pot-release"  # the name in the public signers file
NAMESPACE = "pot-report"  # keeps a signature made for anything else from counting here


BEGIN, END = b"-----BEGIN SSH SIGNATURE-----", b"-----END SSH SIGNATURE-----"
LINE = 70  # characters of base64 per line, as ssh-keygen writes them


def _field(data: bytes) -> bytes:
    return len(data).to_bytes(4, "big") + data


# An Ed25519 signature file has two free parts: the public key (32 bytes) and the signature (64 bytes).
HEAD = b"SSHSIG" + (1).to_bytes(4, "big") + (4 + 11 + 4 + 32).to_bytes(4, "big") + _field(b"ssh-ed25519") + (32).to_bytes(4, "big")
MIDDLE = _field(NAMESPACE.encode()) + _field(b"") + _field(b"sha512")
MIDDLE += (4 + 11 + 4 + 64).to_bytes(4, "big") + _field(b"ssh-ed25519") + (64).to_bytes(4, "big")


class SignatureError(RuntimeError):
    """Signing or verifying failed. The message never repeats program output."""


def keygen_path() -> str:
    """Windows' own copy where there is one. It refuses a key that other accounts can read; Git's does not."""
    windows = Path(os.environ.get("SYSTEMROOT", "")) / "System32" / "OpenSSH" / "ssh-keygen.exe"
    found = str(windows) if sys.platform == "win32" and windows.is_file() else shutil.which("ssh-keygen")
    if found is None:
        raise SignatureError("ssh-keygen was not found")
    return found


def _run(arguments, data: bytes | None = None) -> int:
    feed = {"stdin": subprocess.DEVNULL} if data is None else {"input": data}
    done = subprocess.run([keygen_path(), *arguments], capture_output=True, timeout=60, **feed)
    return done.returncode


def signature_path(path) -> Path:
    path = Path(path)
    return path.with_name(path.name + ".sig")


def is_canonical_signature(data: bytes) -> bool:
    """Whether a signature file is, byte for byte, what ssh-keygen writes for an Ed25519 key.

    ssh-keygen itself accepts any text around the signature block, so without this
    check a file could carry anything past the closed schema of the report.
    """
    try:
        blob = base64.b64decode(b"".join(data.split(b"\n")[1:-2]), validate=True)
    except binascii.Error:
        return False
    key, signature = blob[len(HEAD) : len(HEAD) + 32], blob[-64:]
    if blob != HEAD + key + MIDDLE + signature or len(blob) != len(HEAD) + 32 + len(MIDDLE) + 64:
        return False
    text = base64.b64encode(blob)
    lines = [text[start : start + LINE] for start in range(0, len(text), LINE)]
    return data == b"\n".join([BEGIN, *lines, END, b""])


def sign_file(path, key) -> Path:
    """Write <path>.sig next to the file."""
    signature = signature_path(path)
    signature.unlink(missing_ok=True)
    if _run(["-Y", "sign", "-f", str(key), "-n", NAMESPACE, str(path)]) != 0 or not signature.exists():
        raise SignatureError("signing failed")
    if not is_canonical_signature(signature.read_bytes()):
        raise SignatureError("ssh-keygen wrote a signature in an unknown form")
    return signature


def verify_bytes(data: bytes, signature, signers) -> bool:
    """Whether the signature file is in the standard form and fits these bytes and a key in the signers file."""
    try:
        if not is_canonical_signature(Path(signature).read_bytes()):
            return False
    except OSError:
        return False
    arguments = ["-Y", "verify", "-f", str(signers), "-I", SIGNER, "-n", NAMESPACE, "-s", str(signature)]
    return _run(arguments, data) == 0


def signers_line(public_key: str) -> str:
    """One line for the signers file, from the text of a .pub file."""
    kind, key = public_key.split()[:2]
    return f'{SIGNER} namespaces="{NAMESPACE}" {kind} {key}\n'
