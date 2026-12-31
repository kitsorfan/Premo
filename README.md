<div align="center">

<img src="docs/icon.png" width="96" alt="">

# Premo

**Make videos and photos smaller. Keep them looking the same.**

Drag in your videos and photos, press Start, and get copies that take a fraction of the space and are hard to tell from the originals.<br>
Free and open source, for Windows and Linux. Formerly Video Space Saver.

[![Download the latest version](https://img.shields.io/github/v/release/kitsorfan/Premo?label=Download&style=for-the-badge&color=4f8cff)](https://github.com/kitsorfan/Premo/releases/latest)

[![Downloads](https://img.shields.io/github/downloads/kitsorfan/Premo/total?color=8b5cf6)](https://github.com/kitsorfan/Premo/releases)
[![Tests](https://github.com/kitsorfan/Premo/actions/workflows/ci.yml/badge.svg)](https://github.com/kitsorfan/Premo/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-4cc26b)](LICENSE)
![Windows and Linux](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-969ca7)

<img src="docs/screenshot.png" width="880" alt="Premo after compressing six videos and seven photos: 5.58 GB saved, 72% smaller, with its video and photo settings">

</div>

## Features

- **Drag and drop.** Drop videos, photos or whole folders onto the window, subfolders included. On Windows you can also right-click files and use **Send to**; on Linux, **Open With**.
- **Looks the same, takes less space.** Five quality levels, calibrated with VMAF. The default, **Balanced**, is hard to tell from the original in normal viewing.
- **Photos too.** JPEGs often come out around half the size at the default quality, keeping their date, place and camera details. Choose **AVIF** for files about a third smaller again, or **JPEG, lossless** to save 5–10% without changing a pixel. PNGs are always made smaller without changing a pixel. Under **Compress**, choose videos, photos or both; each has its own **Quality** slider. See [Photos](#photos).
- **Shrink a whole library in place.** Add the folder that holds years of camera and phone videos and photos, and choose **Replace the originals**. Each file, in every subfolder, is swapped for its smaller version. See [Shrink a whole folder in place](#shrink-a-whole-folder-in-place).
- **Or keep your originals.** By default, each copy is saved next to its original as `name_smaller.mp4` or `name_smaller.jpg`, or in a folder you choose, with the subfolders mirrored.
- **Keeps the recording date and place.** Videos keep the date they were recorded and, from phones, where and on which camera. Photos keep their EXIF details and colour profile.
- **Runs for days if it has to.** It keeps the computer awake until it's done, and an interrupted run never leaves a half-written video behind. It skips videos that are already H.265 or AV1, and remembers the files it has done, even after you close it, so running the same folder again only does the new and changed ones.
- **Stays out of your way.** It compresses at low priority, so the programs you use stay quick. **Pause** holds it whenever you want the computer to yourself, and **Resume** goes on from where it was. When the queue is finished, it can put the computer to sleep or shut it down.
- **Know before you start.** **Estimate** tries your settings on a few of the files, and tells you how much space **Start** would save and how long it would take. Right-click a file and choose **Preview** to see part of it compressed, over the original, with a line to drag between the two.
- **Run it again.** After a batch, change a setting and press **Start** again: only the videos your change affects are compressed again. **Rescan** picks up videos added to your folders since.
- **Fast on graphics cards.** Encodes on NVIDIA cards (NVENC), Intel graphics (Quick Sync) and AMD cards (AMF on Windows, VA-API on Linux), and with the CPU (x265) when there's no card that can. If the card can't handle a video, that video is redone on the CPU.
- **H.265 or AV1, MP4 or MKV.** AV1 files are another 15–20% smaller, on an RTX 40-series card or newer.
- **Reads almost anything:** `.mp4`, `.m4v`, `.mov`, `.avi`, `.mkv`, `.webm`, `.wmv`, `.flv`, `.mpg`, `.mpeg` and `.ts`; camcorders' `.mts`, `.m2ts`, `.mod` and `.tod`, MiniDV tapes' `.dv` and DVD camcorders' `.vob`; and older phones' `.3gp`. Interlaced video from camcorders and tapes is deinterlaced, so it plays smoothly on phones and TVs. Photos: `.jpg`, `.jpeg` and `.png`.
- **Light or dark, like your system.** It follows your system's setting, and switches when you change it. Or pick **Light** or **Dark** under **Theme**, at the bottom of the window.
- **In English, Greek or French.** It uses your system's language when it's one of those, and English otherwise. Pick another under **Language**, at the bottom of the window; it takes effect the next time the app opens.
- **Always tells you what's going on.** It shows progress, speed and time left, then how much space you saved. Every control explains itself when you hover over it.
- **Updates itself.** Each time it starts, and once a day while it runs, it asks GitHub whether there's a newer version. If there is, it shows what's new, and installs it with a click once it has checked the download's signature. You can turn the checks off.
- **Nothing else to install.** FFmpeg and jpegtran are included, and the Windows installer needs no admin rights.
- **A command-line tool too**, with the same encoder, for scripts and batch jobs.

## Download and install

> [!NOTE]
> Premo was called **Video Space Saver** up to version 1.8.0. If you have it, it updates itself to Premo: click **Update available** at the bottom right of its window. Your settings stay as they were. The portable zip, and copies installed with pipx, don't update themselves: download Premo below instead.

| Your system | Download | How to install |
| --- | --- | --- |
| **Windows 10 / 11** (64-bit) | [Premo-Setup.exe](https://github.com/kitsorfan/Premo/releases/latest/download/Premo-Setup.exe) | Run it. |
| Windows, without installing | [Premo-Windows-portable.zip](https://github.com/kitsorfan/Premo/releases/latest/download/Premo-Windows-portable.zip) | Unzip it, then run `Premo.exe`. |
| **Ubuntu, Debian, Linux Mint, Pop!_OS** | [Premo-amd64.deb](https://github.com/kitsorfan/Premo/releases/latest/download/Premo-amd64.deb) | `sudo apt install ./Premo-amd64.deb` |
| **Any Linux** (Fedora, Arch, openSUSE, ...) | [Premo-x86_64.AppImage](https://github.com/kitsorfan/Premo/releases/latest/download/Premo-x86_64.AppImage) | Make it executable, then run it. |

Every release lists SHA-256 checksums in `SHA256SUMS.txt`, signed in `SHA256SUMS.txt.sig`. Older versions are on the [releases page](https://github.com/kitsorfan/Premo/releases).

### Windows

Run `Premo-Setup.exe`. It installs for your user only, into `%LOCALAPPDATA%\Programs\Premo`, so it needs no admin rights. It adds a Start menu entry, and you can choose a desktop icon and a right-click **Send to → Premo** entry. To uninstall, use **Settings → Apps**.

> [!NOTE]
> The app isn't code-signed yet, so Windows may say **"Windows protected your PC"**. Click **More info**, then **Run anyway**.

The portable zip needs no installing: unzip it anywhere and run `Premo.exe`. Keep the `_internal` folder next to it.

### Linux

**Ubuntu, Debian and their relatives:** install the .deb package. It adds Premo to your app menu and to **Open With** for videos and photos.

```bash
wget https://github.com/kitsorfan/Premo/releases/latest/download/Premo-amd64.deb
sudo apt install ./Premo-amd64.deb
```

Start it from the app menu, or run `premo`. To uninstall: `sudo apt remove premo`.

**Any other distribution:** use the AppImage. It's a single file that runs without installing.

```bash
wget https://github.com/kitsorfan/Premo/releases/latest/download/Premo-x86_64.AppImage
chmod +x Premo-x86_64.AppImage
./Premo-x86_64.AppImage
```

Both need a 64-bit system from 2022 or later (glibc 2.35+: Ubuntu 22.04, Debian 12, Fedora 36 or newer).

> [!TIP]
> If the AppImage says it could not load the Qt platform plugin "xcb", install `libxcb-cursor0` (Debian, Ubuntu) or `xcb-util-cursor` (Fedora, Arch).

### With pipx, on any system

If you have Python 3.10 or newer, [pipx](https://pipx.pypa.io) installs the app straight from this repository:

```bash
pipx install git+https://github.com/kitsorfan/Premo
premo
```

This also installs the `compress-video` command-line tool.

## How to use it

1. Drag videos, photos or folders onto the window, or click **Add files** or **Add folder**.
2. Under **Compress**, choose **Videos and photos**, **Only videos** or **Only photos**. The queue shows only the files you chose.
3. Pick a quality for videos and one for photos. The defaults, **Balanced**, suit most files.
4. Press **Start**.

Double-click a file in the queue to open it, or to find its compressed copy once it's done. Right-click for more. The app remembers your settings.

Not sure about a setting? Press **Estimate**, next to **Start**: the app compresses a few seconds of some of the videos, and some of the photos, then says how much space **Start** would save and about how long it would take. Or right-click a file and choose **Preview with these settings**: the app compresses 10 seconds of the video, or the whole photo, and shows it over the original. Drag the line across to compare the two, at actual size if you like. Neither saves anything.

While the queue runs, **Pause** holds it where it is, and **Resume** goes on from there. **Let other programs go first**, on by default, keeps the computer quick for whatever else you're doing; untick it to compress a little faster on a busy computer. Under **When finished**, choose **Sleep** or **Shut down** for the computer to do that once the queue is done. It waits a minute first, in which you can cancel, and it's for that time only: the next time, it's back to **Do nothing**.

When the queue is done, you can change a setting and press **Start** again. The app compresses again only the files your change affects: untick **Skip videos already in H.265 or AV1** and the ones it skipped get compressed, or choose **Replace the originals** after making copies, and the originals are replaced. To make copies again at another quality, tick **Replace outputs that already exist** too.

**Rescan** looks in the folders you added again, as if you'd cleared the queue and added them anew: new videos and photos join it, files no longer there leave it, and the rest wait to be compressed again. Files that replaced their originals stay done, and it doesn't add the compressed files made since the app opened.

**Skip files done before**, on by default, keeps the app from doing the same work twice, even weeks later. It leaves alone:

- the files it made itself, as copies or in place of their originals;
- originals it made a copy of with the same settings, even if you have moved the copy since;
- originals it kept because the same settings saved too little.

Originals are compressed again once you change the settings they were compressed with, and a file that you edit, move or rename counts as a new one. To compress one file anyway, right-click it and choose **Try again**; for all of them, untick the box. The list stays on your computer, in `%LOCALAPPDATA%\kitsorfan\Premo\history.sqlite3` on Windows and `~/.local/share/kitsorfan/Premo/history.sqlite3` on Linux. To forget everything, close the app and delete that file.

Press **F1**, or click **About Premo** at the bottom right, for the version and license, to check for updates, and to report a bug.

When a new version is out, the app shows what's new in it as it starts, and an **Update available** button appears next to **About Premo**. Choose **Update and restart**: the app downloads the new version, installs it and opens again. If you installed the .deb, it asks for your password first. Or choose **Later**, and click the button when you're ready. The app doesn't show the update while it's compressing. To stop checking, untick **Check for updates automatically**, in that window or in the About window.

Before it installs anything, the app checks that the download matches the release's checksums, and that the checksums are signed by Premo's own releases. If either check fails, nothing is installed. The portable zip, and copies installed with pipx or run from source, can't update themselves: for those, the window and the button lead to the new version's page.

### Shrink a whole folder in place

For years of videos and photos from cameras and phones, spread over many folders:

1. Click **Add folder** and pick the top folder. The app searches every subfolder and lists each video and photo it finds. You can press **Start** before the search ends; the rest join the queue as they're found.
2. Under **Save to**, choose **Replace the originals**.
3. Press **Start**, and confirm.

Each video is compressed next to its original as `name.compressing.mp4`, then checked: it must be as long as the original, and at least 5% smaller. Only then does it take the original's place, with the original's name and dates. MP4, MOV and M4V files keep their names; other formats get the new extension, so `clip.avi` becomes `clip.mp4`. A video that wouldn't shrink by 5% stays as it is. Photos must shrink by 5% too (2% for lossless JPEGs), and keep their names and dates, unless you choose AVIF: then `photo.jpg` becomes `photo.avif`.

The originals go to the Recycle Bin (the Trash, on Linux), so you can get one back until you empty it. To free the space right away instead, untick **Move the originals to the Recycle Bin**, and they're deleted for good.

A big library can take days. Leave **Keep the computer awake** ticked, and the computer won't go to sleep until the queue is finished; the screen can still turn off. You can keep using it meanwhile, or press **Pause** when you need it all; to leave it overnight, choose **When finished: Sleep**. If the run is interrupted anyway, add the same folder again: the files that are already done are skipped, and so are those that wouldn't shrink enough. Other files are never touched, and neither are photos when **Compress** is set to **Only videos**.

> [!TIP]
> Try a small folder first, and check a few videos and photos, before you start on the whole library.

### Which settings should I pick?

| Quality | What it's for |
| --- | --- |
| Smallest file | Sending in a chat or by email. Visibly softer. |
| Small | Much smaller, with slight softening of fine detail. |
| **Balanced** (default) | Hard to tell from the original in normal viewing. |
| High | Footage you want to edit or archive. |
| Near lossless | The largest files. Hard to tell apart even up close. |

- **Encoder:** **Automatic** uses the graphics card when there's one that can encode, NVIDIA's first, and the CPU otherwise. Graphics cards are many times faster than the CPU. Intel graphics and AMD cards make bigger files than an NVIDIA card at the same quality: about a fifth bigger, on the Intel graphics we measured.
- **Speed:** **Fast** finishes sooner, but its files come out 20–30% bigger. **Thorough** makes files a few percent smaller still, but takes longer.
- **Codec:** **H.265** plays on almost any recent phone, TV or computer. **AV1** is 15–20% smaller, but older devices can't play it, and encoding it needs an NVIDIA RTX 40-series card or newer.
- **Format:** **MP4** plays almost everywhere. **MKV** keeps every audio and subtitle track untouched.

### Photos

Photos have their own settings, under **Photos**, with their own **Quality** slider. The **Format** decides what happens to JPEGs:

| Format | What you get |
| --- | --- |
| **JPEG** (default) | Opens everywhere. At **Balanced**, photos straight from a phone or camera often come out around half the size. |
| AVIF | About a third smaller than JPEG at the same quality, but opening it needs Windows 11, Android 12, iOS 16 or newer. Each `photo.jpg` becomes `photo.avif`. |
| JPEG, lossless | Every pixel stays the same, so JPEGs only get 5–10% smaller. The quality slider doesn't apply. |

PNGs, such as screenshots, are always made smaller without changing a pixel, and stay PNGs.

Photos keep their details: the date, place and camera (EXIF), XMP, and the colour profile. JPEGs keep all of these exactly as they were. AVIFs keep them too, and turn the picture the way the camera recorded it.

A compressed photo has to be at least 5% smaller (2% for lossless), or the original stays as it is. Photos the app has already compressed are left alone the next time: see **Skip files done before**, under [How to use it](#how-to-use-it). The app also leaves alone:

- **Photos that hold more than a picture**, such as motion photos with a short video, HDR photos with a gain map, or portrait photos with a depth map. Compressing them would lose that part.
- **CMYK photos**, made for printing, when the format is AVIF, which can't keep their colours. Choose JPEG for those.

## Command-line tool

`compress_mp4.py` is the same encoder without the window. Installed with pipx, it's the `compress-video` command. Run from source, it needs Python 3 and FFmpeg: either FFmpeg on your `PATH`, or `pip install imageio-ffmpeg`.

```bash
# One file; writes input_smaller.mkv next to it
python compress_mp4.py input.avi

# One file, to a chosen name
python compress_mp4.py input.avi -o output.mp4 --container mp4

# A folder; writes to input_folder_output/ unless you pass -o
python compress_mp4.py input_folder -o output_folder --recursive

# NVIDIA GPU if there is one, AV1 codec
python compress_mp4.py input.mp4 --gpu auto --codec av1

# Intel graphics, on Windows
python compress_mp4.py input.mp4 --gpu qsv
```

| Option | What it does |
| --- | --- |
| `--gpu {off,auto,nvenc,qsv,amf,vaapi}` | `auto` uses the first graphics card that works, NVIDIA's first. `qsv` (Intel) and `amf` (AMD) are for Windows, `vaapi` (Intel or AMD) for Linux. Default `off` (CPU). |
| `--codec {hevc,av1}` | AV1 is smaller but needs an RTX 40-series GPU. Default `hevc`. |
| `--container {mkv,mp4}` | Default `mkv`. |
| `--crf N` | CPU quality: lower is better and bigger. Default 25, sensible range 22–28. |
| `--nvenc-cq N` | NVIDIA quality: lower is better and bigger. Default 30 (HEVC) or 37 (AV1). |
| `--hw-quality N` | Intel and AMD quality: lower is better and bigger. Default 21 on Intel (ICQ), 29 on AMD (QP). |
| `--recursive` | Include subfolders when the input is a folder. |
| `--overwrite` | Replace output files that already exist. |

Run `python compress_mp4.py --help` for the rest.

## For developers

### Run from source

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements-gui.txt      # Windows: .venv\Scripts\python
.venv/bin/python video_compressor_app.py
```

You can pass videos, photos or folders as arguments to queue them at start-up. On Linux, Qt needs a few system libraries; on Ubuntu: `sudo apt install libxcb-cursor0 libxkbcommon-x11-0`.

### Run the tests

```bash
.venv/bin/python -m pip install pytest
.venv/bin/python build.py --fetch-jpegtran      # once: for lossless JPEGs
.venv/bin/python -m pytest
```

The tests encode generated clips and photos with the command-line tool and with the app, in a folder tree of its own, including replacing the originals, pausing, the estimate and the preview. Encoding on Intel or AMD graphics is tested where there's such a card. They also check each way that replacing a file can go wrong, and the update checks and in-app updates against a stand-in for GitHub, including downloads that are damaged or wrongly signed.

### Build the packages

```bash
.venv/bin/python build.py      # Windows: .venv\Scripts\python build.py
```

On Windows this makes `dist\Premo\Premo.exe` and the portable zip. If [Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed (`winget install JRSoftware.InnoSetup`), it also makes the installer.

On Linux it makes `dist/Premo/Premo`, plus the .deb package if `dpkg-deb` is installed, and the AppImage if [appimagetool](https://github.com/AppImage/appimagetool/releases) is on your `PATH` or named by `APPIMAGETOOL`.

`build.py --onefile` makes a single portable executable instead.

### Make a release

1. Set `APP_VERSION` in `video_compressor_app.py`, and describe the changes in `CHANGELOG.md`.
2. Commit, then tag and push: `git tag v1.2.0 && git push origin main v1.2.0`.

The [Release workflow](.github/workflows/release.yml) builds every package on Windows and Linux and checks that each one starts. It installs the .deb on Ubuntu 22.04, 24.04 and 26.04, and checks that the Windows installer and the .deb update Video Space Saver 1.8.0 to Premo. Then it publishes the release with its notes and checksums. Each release also has the Windows installer, the AppImage and the .deb under their old names, `VideoSpaceSaver-…`, as copies of Video Space Saver download those to update themselves. To try the packages without publishing, run the workflow by hand from the **Actions** tab.

The workflow signs the checksums with the Ed25519 private key in the repository's `UPDATE_SIGNING_KEY` secret (base64, 32 bytes). Its public key is in `UPDATE_KEYS`, in `update_signing.py`, and the apps already out there only trust the keys listed there. To change keys, first release a version that lists both the old key and the new one.

### Project layout

| File | Purpose |
| --- | --- |
| `video_compressor_app.py` | The desktop app (PySide6). |
| `compress_mp4.py` | The command-line tool, and the encoding settings the app uses. |
| `encode_job.py` | Probing files, finding the graphics cards that encode, and running FFmpeg with progress, at low priority and paused if need be, for the app. |
| `samples.py` | Trying the settings before compressing: the preview's matching frames, and the estimate from a few files. |
| `update_check.py` | Asking GitHub, at start-up and once a day, whether there's a newer version. |
| `update_install.py` | Downloading a newer version, checking it, and installing it from inside the app. |
| `update_signing.py` | The key that release checksums are signed with, and checking their signature. |
| `photo_files.py` | Compressing photos: JPEG, AVIF, lossless JPEG with jpegtran, and lossless PNG. |
| `file_history.py` | Remembering the files done before, so they aren't done again. |
| `video_files.py` | Finding the videos and photos in folder trees, and putting compressed files in place, or in place of their originals. |
| `translations.py` | The app in the language chosen: its words, plurals and numbers. The Greek and French are in `translations_el.py` and `translations_fr.py`, keyed by the English. |
| `build.py` | Fetches jpegtran, builds the app with PyInstaller, then the Windows installer or the Linux packages. |
| `installer.iss` | The Inno Setup script for the Windows installer. |
| `tests/` | End-to-end tests. |
| `.github/workflows/` | Tests on every push; builds and publishes releases on version tags. |

## Contributing

Bug reports and ideas are welcome: [open an issue](https://github.com/kitsorfan/Premo/issues/new/choose), or use **Report a bug** in the app's About window, which fills in your version and system. Pull requests too. Please run the tests first.

## License

Premo is under the [MIT License](LICENSE). The downloads also include FFmpeg (GPL v3), Qt and PySide6 (LGPL v3), Pillow, libjpeg-turbo and the Python runtime, each under its own license: see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

<div align="center">
<sub>Made by Kitsos Orfanopoulos · <a href="https://www.kitsorfan.com">www.kitsorfan.com</a></sub>
</div>
