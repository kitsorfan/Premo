"""Fail unless the release tag (such as v1.2.0) matches APP_VERSION in video_compressor_app.py."""

import re
import sys
from pathlib import Path

source = (Path(__file__).resolve().parents[2] / "video_compressor_app.py").read_text(encoding="utf-8")
version = re.search(r'^APP_VERSION = "([^"]+)"', source, re.MULTILINE).group(1)
tag = sys.argv[1]
if tag != f"v{version}":
    sys.exit(f"Tag {tag} doesn't match APP_VERSION {version}: set APP_VERSION to {tag[1:]} and add it to CHANGELOG.md.")
print(f"Tag {tag} matches APP_VERSION {version}.")
