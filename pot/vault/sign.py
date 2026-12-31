"""Signing reports with ssh-keygen, which ships with Windows and with Git.

What a good signature proves: a program that could read the private key, which
lives inside the vault, signed exactly these bytes. What it does not prove: that
the release program was that program. Everything runs as one Windows user, so
code running while the vault is open could read the key as well.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

SIGNER = "pot-release"  # the name in the public signers file
NAMESPACE = "pot-report"  # keeps a signature made for anything else from counting here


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


def sign_file(path, key) -> Path:
    """Write <path>.sig next to the file."""
    signature = signature_path(path)
    signature.unlink(missing_ok=True)
    if _run(["-Y", "sign", "-f", str(key), "-n", NAMESPACE, str(path)]) != 0 or not signature.exists():
        raise SignatureError("signing failed")
    return signature


def verify_bytes(data: bytes, signature, signers) -> bool:
    """Whether the signature file fits these bytes and a key in the signers file."""
    arguments = ["-Y", "verify", "-f", str(signers), "-I", SIGNER, "-n", NAMESPACE, "-s", str(signature)]
    return _run(arguments, data) == 0


def signers_line(public_key: str) -> str:
    """One line for the signers file, from the text of a .pub file."""
    kind, key = public_key.split()[:2]
    return f'{SIGNER} namespaces="{NAMESPACE}" {kind} {key}\n'
