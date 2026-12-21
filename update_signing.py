"""How releases are signed, and how the app checks a signature before it installs an update.

The release workflow writes SHA256SUMS.txt, the checksum of every download, then signs it with an
Ed25519 key that only the workflow has (the UPDATE_SIGNING_KEY secret): see
.github/scripts/sign_checksums.py. The signature, in SHA256SUMS.txt.sig, covers the release's tag
too, so an older release's files can't pass for a newer one. The app installs a download only
when the signature matches one of UPDATE_KEYS and the download matches its checksum.

The `cryptography` package does the signature maths. Only packaged builds, which can update
themselves, need it, so it's imported when it's used.
"""

from __future__ import annotations

import base64
import re

# Public keys whose signatures the app trusts. To change keys, add the new one here in a release
# that's still signed with the old one; once every copy has that release, the old one can go.
UPDATE_KEYS = ("QC17mpowwQdB/YYPnOWJMk64qRJEbx8Ex/nsZLCuB9A=",)

# Signed with the first key, so a packaged build can prove at start-up that checking signatures works.
# It has the app's old name, Video Space Saver: changing it would need a new signature.
SELF_TEST_MESSAGE = b"Video Space Saver: update signatures work"
SELF_TEST_SIGNATURE = "bs5SYZTDqnJ6MST7lGVNhLJe+kCJcPRvFWt6slcQeqWYDsWXHxHYnzSDU7xTfRmrKEO8229OCHrapULQLEbGCw=="

SUMS_NAME = "SHA256SUMS.txt"
SIGNATURE_NAME = "SHA256SUMS.txt.sig"


def signed_message(tag: str, sums: bytes) -> bytes:
    """What the signature covers: the release's tag, such as "v1.5.0", then SHA256SUMS.txt.

    It starts with the app's old name, Video Space Saver, as copies of 1.8.0 and older expect: with
    the new name, they would turn every update down.
    """
    return f"Video Space Saver {tag}\n".encode() + sums


def parse_sums(sums: bytes) -> dict[str, str]:
    """File name -> SHA-256 in lowercase hex, from the lines sha256sum writes."""
    found = {}
    for line in sums.decode("utf-8", errors="replace").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *](.+)", line.strip())
        if match:
            found[match.group(2)] = match.group(1).lower()
    return found


def verify(message: bytes, signature: bytes) -> bool:
    """Whether signature (base64, as in SHA256SUMS.txt.sig) is the signature of message by one of UPDATE_KEYS."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    try:
        raw_signature = base64.b64decode(signature.strip(), validate=True)
    except ValueError:
        return False
    for key in UPDATE_KEYS:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(raw_signature, message)
            return True
        except (InvalidSignature, ValueError):
            continue
    return False


def sign(message: bytes, private_key: str) -> bytes:
    """The base64 signature of message, with a base64 private key; for the release workflow."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_key.strip()))
    return base64.b64encode(key.sign(message)) + b"\n"


def available() -> bool:
    """Whether this copy can check signatures, and so update itself."""
    try:
        return verify(SELF_TEST_MESSAGE, SELF_TEST_SIGNATURE.encode())
    except ImportError:
        return False
