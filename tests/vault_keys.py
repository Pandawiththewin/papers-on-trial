"""A throwaway signing key for tests."""

import subprocess

from pot.vault.sign import keygen_path, signers_line


def make_key(folder, name="signing_key"):
    """Create a key pair and its signers file. Returns (private key, signers file)."""
    folder.mkdir(parents=True, exist_ok=True)
    key = folder / name
    command = [keygen_path(), "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(key)]
    subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True)
    signers = folder / f"{name}.signers"
    signers.write_text(signers_line(key.with_suffix(".pub").read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    return key, signers
