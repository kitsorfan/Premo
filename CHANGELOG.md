# Changelog

All notable changes to Video Space Saver. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-15

### Added

- An About window (F1, or the link at the bottom right) with the version, the license and third-party notices, and buttons to report a bug, see the source code and get the latest version. **Report a bug** opens GitHub's bug form with your version and system already filled in.

### Changed

- The credit line under the status bar moved into the About window.

## [1.0.0] - 2026-12-15

The first public release.

### Desktop app

- Drag videos or whole folders onto the window. On Windows you can also right-click videos and use **Send to**; on Linux, **Open With**.
- Five quality levels, from **Smallest file** to **Near lossless**, calibrated with VMAF. The default, **Balanced**, is hard to tell from the original in normal viewing.
- H.265 (HEVC) or AV1 video, in MP4 or MKV.
- Encodes on an NVIDIA graphics card (NVENC) when there is one, and on the CPU otherwise. If the graphics card fails on a video, that video is retried on the CPU.
- Shows progress, encoding speed and time left, and how much space the batch saved.
- Keeps Windows from sleeping in the middle of a batch.
- Every control explains itself with a hint or tooltip, and the app remembers your settings.

### Command-line tool

- `compress_mp4.py` (`compress-video` when installed with pipx): the same encoder for scripts, with single-file and folder modes.

### Downloads

- Windows: an installer that needs no admin rights, and a portable zip.
- Linux: an AppImage for any distribution, and a .deb package for Ubuntu, Debian and their relatives.
- FFmpeg is included in every download.

[1.1.0]: https://github.com/kitsorfan/VideoSpaceSaver/releases/tag/v1.1.0
[1.0.0]: https://github.com/kitsorfan/VideoSpaceSaver/releases/tag/v1.0.0
