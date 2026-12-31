"""Write a .env with fresh passwords and two pairs of keys. It never overwrites one that's there."""

import base64
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def pair(name: str) -> list[str]:
    key = Ed25519PrivateKey.generate()
    private, public = key.private_bytes_raw(), key.public_key().public_bytes_raw()
    return [
        f"{name}_PRIVATE={base64.b64encode(private).decode()}",
        f"{name}_PUBLIC={base64.b64encode(public).decode()}",
    ]


lines = Path(".env.example").read_text(encoding="utf-8").splitlines()
with Path(".env").open("x", encoding="utf-8", newline="\n") as file:  # "x": fail if it exists
    for line in lines:
        print(line + (secrets.token_urlsafe(32) if line.endswith("=") else ""), file=file)
    print(*pair("DESK"), *pair("DOOR"), sep="\n", file=file)
print("wrote .env, and it stays on this computer")
