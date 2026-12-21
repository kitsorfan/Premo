"""Print the release notes for a tag: its CHANGELOG.md section, then how to download and install."""

import re
import sys
from pathlib import Path

REPO = "https://github.com/kitsorfan/VideoSpaceSaver"
tag = sys.argv[1]
version = tag.removeprefix("v")
changelog = (Path(__file__).resolve().parents[2] / "CHANGELOG.md").read_text(encoding="utf-8")
match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[[^\]]+\]: |\Z)", changelog, re.MULTILINE | re.DOTALL)
if not match:
    sys.exit(f"CHANGELOG.md has no section for {version}.")

print(match.group(1).strip())
print(
    f"""
## Download

| Your system | Download | How to install |
| --- | --- | --- |
| **Windows 10 / 11** (64-bit) | [VideoSpaceSaver-Setup.exe]({REPO}/releases/download/{tag}/VideoSpaceSaver-Setup.exe) | Run it. No admin rights needed. |
| Windows, without installing | [VideoSpaceSaver-Windows-portable.zip]({REPO}/releases/download/{tag}/VideoSpaceSaver-Windows-portable.zip) | Unzip, then run `VideoSpaceSaver.exe`. |
| **Ubuntu, Debian, Linux Mint, Pop!_OS** | [VideoSpaceSaver-amd64.deb]({REPO}/releases/download/{tag}/VideoSpaceSaver-amd64.deb) | `sudo apt install ./VideoSpaceSaver-amd64.deb` |
| **Any Linux** (x86_64) | [VideoSpaceSaver-x86_64.AppImage]({REPO}/releases/download/{tag}/VideoSpaceSaver-x86_64.AppImage) | `chmod +x VideoSpaceSaver-x86_64.AppImage`, then run it. |

FFmpeg and jpegtran are included, so there's nothing else to install.

> [!NOTE]
> The Windows downloads aren't code-signed, so Windows may say **"Windows protected your PC"**. Click **More info**, then **Run anyway**.

`SHA256SUMS.txt` lists the checksum of every file, and `SHA256SUMS.txt.sig` signs it: the app checks both before it installs an update."""
)
