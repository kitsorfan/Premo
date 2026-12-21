"""Print the release notes for a tag: its CHANGELOG.md section, then how to download and install."""

import re
import sys
from pathlib import Path

REPO = "https://github.com/kitsorfan/Premo"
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
| **Windows 10 / 11** (64-bit) | [Premo-Setup.exe]({REPO}/releases/download/{tag}/Premo-Setup.exe) | Run it. No admin rights needed. |
| Windows, without installing | [Premo-Windows-portable.zip]({REPO}/releases/download/{tag}/Premo-Windows-portable.zip) | Unzip, then run `Premo.exe`. |
| **Ubuntu, Debian, Linux Mint, Pop!_OS** | [Premo-amd64.deb]({REPO}/releases/download/{tag}/Premo-amd64.deb) | `sudo apt install ./Premo-amd64.deb` |
| **Any Linux** (x86_64) | [Premo-x86_64.AppImage]({REPO}/releases/download/{tag}/Premo-x86_64.AppImage) | `chmod +x Premo-x86_64.AppImage`, then run it. |

FFmpeg and jpegtran are included, so there's nothing else to install.

> [!NOTE]
> The Windows downloads aren't code-signed, so Windows may say **"Windows protected your PC"**. Click **More info**, then **Run anyway**.

`SHA256SUMS.txt` lists the checksum of every file, and `SHA256SUMS.txt.sig` signs it: the app checks both before it installs an update.

The `VideoSpaceSaver-` files are the same as the `Premo-` ones. Premo was called Video Space Saver up to 1.8.0, and those copies update themselves with these."""
)
