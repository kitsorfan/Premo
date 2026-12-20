"""Sign a release's SHA256SUMS.txt, so the app can check its updates:  sign_checksums.py TAG FOLDER

Reads the private key from the UPDATE_SIGNING_KEY environment variable, writes SHA256SUMS.txt.sig
next to SHA256SUMS.txt, and fails unless the app's own public keys accept the signature.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import update_signing  # noqa: E402

tag, folder = sys.argv[1], Path(sys.argv[2])
key = os.environ.get("UPDATE_SIGNING_KEY", "").strip()
if not key:
    sys.exit("UPDATE_SIGNING_KEY isn't set. Add the private key as a secret of the repository: without a signature, the app won't install this release.")
message = update_signing.signed_message(tag, (folder / update_signing.SUMS_NAME).read_bytes())
signature = update_signing.sign(message, key)
if not update_signing.verify(message, signature):
    sys.exit("UPDATE_SIGNING_KEY doesn't match UPDATE_KEYS in update_signing.py, so the app would refuse this release.")
(folder / update_signing.SIGNATURE_NAME).write_bytes(signature)
print(f"Signed {update_signing.SUMS_NAME} for {tag}.")
