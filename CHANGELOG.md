# Changelog

All notable changes to Premo, called Video Space Saver up to 1.8.0. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [2.3.0] - 2026-12-31

### Added

- **Skip files done before.** Premo now remembers the files it has done, even after you close it, so you can add the same folder again and only the new and changed files are compressed. It leaves alone the files it made itself, originals it copied with the same settings, even if the copy has been moved since, and originals it kept because those settings saved too little: until now, those were compressed all over again each time, only to be thrown away. Originals are compressed again once you change their settings. To compress a file anyway, right-click it and choose **Try again**, or untick **Skip files done before**. The list stays on your computer, and starts with the files you compress from this version on.

## [2.2.0] - 2026-12-22

### Added

- **Intel and AMD graphics cards.** Videos are now compressed on Intel graphics (Quick Sync) and on AMD cards (AMF) on Windows, and on either through VA-API on Linux, not only on NVIDIA cards. Most laptops have Intel graphics, so they no longer fall back to the much slower CPU. **Automatic** tries an NVIDIA card first, as its files are the smallest of the three; you can also choose **Intel GPU** or **AMD GPU** under **Encoder** (**Intel or AMD GPU** on Linux). Their files come out bigger than an NVIDIA card's at the same quality: about a fifth bigger, on the Intel graphics we measured. AV1 still needs an NVIDIA RTX 40-series card.
- **Estimate**, next to **Start**, tries your settings on a few of the files, and says how much space **Start** would save and about how long it would take. Nothing is saved, and the queue stays as it is.
- **Preview.** Right-click a file and choose **Preview with these settings** to see 10 seconds of a video, or a whole photo, compressed, over the original. Drag the line between the two to compare them, at actual size if you like, or play the compressed part.
- **Pause** holds the queue where it is while you need the computer, and **Resume** goes on from there: the file being compressed carries on where it stopped.
- **Let other programs go first**, on by default, compresses at low priority, so the computer stays quick for whatever else you're doing.
- **When finished** puts the computer to sleep, or shuts it down, once the queue is done, after a minute in which you can cancel. It's for that time only. And when the queue is finished while the window isn't in front, a notification says so.
- The command-line tool takes `--gpu qsv` and `--gpu amf` on Windows and `--gpu vaapi` on Linux, with `--hw-quality` for their quality.

### Fixed

- The command-line tool's `--gpu auto` checks that there's an NVIDIA card that encodes, rather than only that FFmpeg could use one, and uses the CPU when there isn't.

## [2.1.0] - 2026-12-22

### Changed

- **New versions are shown when the app starts.** Premo now asks GitHub whether there's a newer version each time it starts, not only once a day. When there is, the update window opens by itself with what's new, and **Update and restart** or **Later**. It waits while files are compressing, and the **Update available** button stays for later. Untick **Check for updates automatically**, now in that window too, to turn the checks off. The portable zip and pipx copies show the same window, with a link to the new version's page.
- Clearer Greek and French for the drop area and for **Keep the computer awake**.

## [2.0.0] - 2026-12-21

### Changed

- **Video Space Saver is now Premo**, Latin for "I press": the app shrinks photos and whole folders too, not only videos. It has a new icon, a folder of photos and videos squeezed between the old chevrons, now orange on graphite, and the app's blue buttons and highlights are orange to match. Your settings carry over.
- Video Space Saver updates itself to Premo, as it would to any new version. On Windows, Premo takes its place in the same folder, and in the Start menu, on the desktop and in **Send to**. On Linux, the .deb package is now `premo`, which replaces `video-space-saver`: start it with `premo`. The AppImage keeps its file name. The portable zip and pipx copies don't update themselves: download Premo, or run `pipx uninstall video-space-saver`, then `pipx install git+https://github.com/kitsorfan/Premo`.
- The downloads are now `Premo-Setup.exe`, `Premo-Windows-portable.zip`, `Premo-x86_64.AppImage` and `Premo-amd64.deb`, from [github.com/kitsorfan/Premo](https://github.com/kitsorfan/Premo). Each release also has the installer, the AppImage and the .deb under their old names, for copies of Video Space Saver to update themselves.

## [1.8.0] - 2026-12-21

### Added

- **Greek and French.** The app is now in Greek (Ελληνικά) and French (Français) as well as English, numbers included. It uses your system's language when it's one of those, and English otherwise. To pick another, use the new **Language** button at the bottom of the window; the app switches the next time it opens. On Linux, the app's menu entry is translated too. The Windows installer is still in English.

### Fixed

- The command-line tool no longer stops when its output goes to a file or another program and a file name has letters that output can't hold, such as Greek letters on a Western copy of Windows. Those letters are written as `\u` codes instead.

## [1.7.0] - 2026-12-21

### Added

- **Photos.** JPEGs and PNGs can now be compressed along with videos. A new setting, **Compress**, chooses **Videos and photos**, **Only videos** or **Only photos**, and the queue shows only the files you chose. Photos have their own settings, with their own **Quality** slider:
  - **JPEG**, the default, opens everywhere. At **Balanced**, photos straight from a phone or camera often come out around half the size.
  - **AVIF** is about a third smaller than JPEG at the same quality, but opening it needs Windows 11, Android 12, iOS 16 or newer.
  - **JPEG, lossless** keeps every pixel the same, and makes JPEGs 5–10% smaller with jpegtran, which is now included.
  - PNGs are always made smaller without changing a pixel.
- Photos keep their date, place and camera details (EXIF), XMP and colour profile, and **Replace the originals** works for them too: JPEGs keep their names, and become `.avif` files if you choose AVIF. A compressed photo must be at least 5% smaller (2% for lossless), or the original stays.
- Photos that hold more than a picture, such as motion photos with a short video, HDR photos with a gain map or portrait photos with a depth map, are left as they are, so that part isn't lost.

### Changed

- If you used an earlier version, **Compress** starts at **Only videos**, so folders you add work as before. New installs start at **Videos and photos**.
- **Next to each original** no longer names the copies itself; the line under **Save to** does, for each kind of file.

## [1.6.0] - 2026-12-21

### Added

- **Run the queue again with new settings.** Once a batch is done, change a setting, and **Start** works again: it compresses the videos your change affects. Their results stay in the queue until you press it. Untick **Skip videos already in H.265 or AV1**, and the videos it skipped are compressed. Choose **Replace the originals** after making copies, and the originals are replaced. To make the copies again at another quality, tick **Replace outputs that already exist** too. Videos that replaced their originals are never compressed again.
- **Rescan**, next to **Add folder**, looks in the folders you added again, as if you'd cleared the queue and added them anew: new videos join it, videos no longer there leave it, and the rest wait to be compressed again. Videos that replaced their originals stay done.

### Changed

- Searching a folder no longer adds the compressed videos the app has made since it opened, such as the `name_smaller.mp4` copies next to their originals.

## [1.5.0] - 2026-12-21

Updating from inside the app starts with this version: download it once yourself, and later versions install with a click.

### Added

- **Updates from inside the app.** Click **Update available**, read what's new, and choose **Update and restart**. The app downloads the new version, checks it, installs it and opens again. This works with the Windows installer, the AppImage and the .deb, which asks for your password first. The portable zip, and copies installed with pipx or run from source, still open the new version's page to download it yourself.
- Releases include `SHA256SUMS.txt.sig`, a signature of their checksums. The app installs an update only if the signature comes from Video Space Saver's own releases and the download matches its checksum.

### Changed

- In the About window, **Version … is available** opens the update window, in copies that can update themselves.

## [1.4.1] - 2026-12-21

### Added

- **Theme**, at the bottom right of the window. **System** follows your system's light or dark setting, as in 1.4.0; **Light** and **Dark** keep the app that way whatever the system does. On Windows the title bar matches too.

## [1.4.0] - 2026-12-21

### Added

- **Light mode.** The app now follows your system's light or dark setting, and switches as soon as you change it. When the system doesn't say, as on some Linux desktops, it stays dark.

## [1.3.0] - 2026-12-20

### Added

- **Update checks.** Once a day the app asks GitHub whether there's a newer version. When there is, an **Update available** button appears at the bottom of the window, and opens the new version's page, with what's new and the downloads. Only the version number is fetched. Untick **Check for updates automatically**, in the About window, to turn it off.

### Changed

- The About window's **Latest version** button is now **Check for updates**, and the window shows whether you have the newest version.

## [1.2.0] - 2026-12-20

### Added

- **Replace the originals**, a new choice under **Save to**, shrinks a whole video library in place. Each video, in every subfolder of the folders you add, is swapped for its compressed version. The compressed version must be as long as the original and at least 5% smaller, or the original stays. It keeps the original's name and dates (`clip.avi` becomes `clip.mp4`). The originals go to the Recycle Bin, or the Trash on Linux, unless you untick **Move the originals to the Recycle Bin** to delete them for good.
- **Skip videos already in H.265 or AV1**, on by default. These are compressed well already, and it means running the same folder again only compresses the new videos.
- **Keep the computer awake**, next to Start, which you can change while a batch runs. It now works on Linux too, through systemd-inhibit.
- More camera formats: camcorders' `.mts`, `.m2ts`, `.mod` and `.tod`, MiniDV tapes' `.dv`, DVD camcorders' `.vob`, and older phones' `.3gp`.

### Changed

- Folders are searched in the background, so huge folder trees no longer freeze the window. The queue fills as videos are found, and you can press Start before the search ends. The Recycle Bin, hidden and system folders, and macOS `._` files are left out.
- The queue shows each video's subfolder within the folder you added.
- A video being compressed is written as `name.compressing.mp4`, and only takes its real name once it's complete. A crash or power cut no longer leaves a half-written video that a later run would skip as done.
- Time left counts in days for very long batches.

### Fixed

- Compressed videos lost the date they were recorded. MP4s from phones also lost where they were recorded and the camera model.
- Interlaced video, from camcorders, DV tapes and DVDs, came out as interlaced H.265, which most phones and TVs play badly. It's now deinterlaced, and the files are about 25% smaller.
- On the CPU, videos with 4:2:2 or 4:1:1 colour (professional cameras, NTSC DV) became 4:2:2 H.265, which many phones and TVs can't play. They now get 4:2:0 colour, like everything else.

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

[2.3.0]: https://github.com/kitsorfan/Premo/releases/tag/v2.3.0
[2.2.0]: https://github.com/kitsorfan/Premo/releases/tag/v2.2.0
[2.1.0]: https://github.com/kitsorfan/Premo/releases/tag/v2.1.0
[2.0.0]: https://github.com/kitsorfan/Premo/releases/tag/v2.0.0
[1.8.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.8.0
[1.7.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.7.0
[1.6.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.6.0
[1.5.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.5.0
[1.4.1]: https://github.com/kitsorfan/Premo/releases/tag/v1.4.1
[1.4.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.4.0
[1.3.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.3.0
[1.2.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.2.0
[1.1.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.1.0
[1.0.0]: https://github.com/kitsorfan/Premo/releases/tag/v1.0.0
