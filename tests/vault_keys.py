"""A throwaway signing key for tests."""

import getpass
import subprocess
import sys

from pot.vault.sign import keygen_path, signers_line


def protect_copied_key(key) -> None:
    """A copy takes the permissions of its new folder, and Windows' ssh-keygen refuses a key that others may read."""
    if sys.platform == "win32":
        command = ["icacls", str(key), "/inheritance:r", "/grant:r", f"{getpass.getuser()}:F"]
        subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True)


def make_key(folder, name="signing_key"):
    """Create a key pair and its signers file. Returns (private key, signers file)."""
    folder.mkdir(parents=True, exist_ok=True)
    key = folder / name
    command = [keygen_path(), "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(key)]
    subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True)
    signers = folder / f"{name}.signers"
    signers.write_text(signers_line(key.with_suffix(".pub").read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    return key, signers
