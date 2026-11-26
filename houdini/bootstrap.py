
import base64
import hashlib
import os
from pathlib import Path

import paramiko


DATA_DIR = Path("data")
HOST_KEY_PATH = DATA_DIR / "host_key"


def get_fingerprint(key):
    """Return an OpenSSH-compatible SHA256 fingerprint."""

    digest = hashlib.sha256(key.asbytes()).digest()
    encoded = base64.b64encode(digest).decode("ascii")

    return "SHA256:" + encoded.rstrip("=")


def bootstrap():
    """Generate or load Houdini's persistent SSH identity."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if HOST_KEY_PATH.exists():
        print("[HOUDINI] Loading existing SSH host key")

        key = paramiko.RSAKey.from_private_key_file(
            str(HOST_KEY_PATH)
        )

    else:
        print("[HOUDINI] Generating SSH host key")

        key = paramiko.RSAKey.generate(3072)

        key.write_private_key_file(
            str(HOST_KEY_PATH)
        )

        # Restrict private-key permissions on Linux.
        os.chmod(HOST_KEY_PATH, 0o600)

        print("[HOUDINI] SSH host key generated")

    print(
        f"[HOUDINI] Host key fingerprint: "
        f"{get_fingerprint(key)}"
    )

    return key


if __name__ == "__main__":
    bootstrap()
