# Third-party notices

Video Space Saver's own code is under the [MIT License](LICENSE). The ready-to-run downloads (the Windows installer and zip, the AppImage and the .deb package) also contain the third-party software below, each under its own license. In an installed copy, the license texts are in the `licenses` folder next to the program.

## FFmpeg

The downloads include a copy of the FFmpeg program (`ffmpeg.exe` on Windows, `ffmpeg` on Linux). Video Space Saver runs it as a separate program to read and encode videos.

- Copyright © the FFmpeg developers, <https://ffmpeg.org>.
- This build of FFmpeg is licensed under the **GNU General Public License, version 3** (`GPL-3.0.txt`), because it includes GPL libraries such as x264 and x265.
- `FFmpeg-build.txt` records the exact version and build configuration of the bundled copy.
- The build comes from the [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) Python package. On Windows it is a [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) build.
- FFmpeg's source code: <https://ffmpeg.org/download.html>. For the complete source code of the FFmpeg build in a particular release of Video Space Saver, [open an issue](https://github.com/kitsorfan/VideoSpaceSaver/issues); it will be provided for at least three years after that release.

## Qt, Qt for Python (PySide6) and Shiboken6

The user interface is built with Qt 6 through PySide6.

- Copyright © The Qt Company Ltd and other contributors.
- Licensed under the **GNU Lesser General Public License, version 3** (`LGPL-3.0.txt`, together with `GPL-3.0.txt`).
- The Qt and PySide6 libraries are included unmodified, as separate library files in the program's `_internal` folder. You may replace them with your own build of the same version.
- Source code: <https://code.qt.io> and <https://download.qt.io/official_releases/QtForPython/>.

## Python

The downloads contain the Python runtime and standard library.

- Copyright © Python Software Foundation.
- Licensed under the **PSF License Agreement** (`Python-LICENSE.txt`).

## PyInstaller

The program's launcher is PyInstaller's bootloader.

- Copyright © PyInstaller Development Team.
- Licensed under the **GNU General Public License, version 2, with an exception** that allows bundled programs to be distributed under any license (`pyinstaller-COPYING.txt`).

## imageio-ffmpeg

Supplies the FFmpeg program above, and finds FFmpeg when Video Space Saver runs from source.

- Copyright © imageio contributors.
- Licensed under the **BSD 2-Clause License** (`imageio-ffmpeg-LICENSE`).

## cryptography, with OpenSSL

Checks the signature of an update before the app installs it.

- cryptography: Copyright © individual contributors. Licensed under **either the Apache License, version 2.0, or the BSD 3-Clause License** (`cryptography-LICENSE`, `cryptography-LICENSE.APACHE` and `cryptography-LICENSE.BSD`).
- cryptography contains a copy of OpenSSL: Copyright © The OpenSSL Project Authors. Licensed under the **Apache License, version 2.0** (the same text as `cryptography-LICENSE.APACHE`). Source code: <https://www.openssl.org/source/>.
- Source code of cryptography: <https://github.com/pyca/cryptography>.

## cffi

cryptography uses its C library interface, `_cffi_backend`.

- Licensed under the **MIT No Attribution License** (`cffi-LICENSE`).
