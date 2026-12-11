# Video Compressor

Made by Kitsos Orfanopoulos · [www.kitsorfan.com](https://www.kitsorfan.com)

Makes video files smaller while keeping them looking almost the same as the original. It re-encodes video to H.265 (HEVC) or AV1 with FFmpeg, on an NVIDIA graphics card when there is one, or on the CPU otherwise.

There are two ways to use it:

- **The desktop app** (`video_compressor_app.py`): drag videos or folders onto the window, pick a quality, press Start.
- **The command-line tool** (`compress_mp4.py`): the same encoder, for scripts and batch jobs.

It reads `.mp4`, `.m4v`, `.mov`, `.avi`, `.mkv`, `.webm`, `.wmv`, `.flv`, `.mpg`, `.mpeg` and `.ts`, and writes `.mp4` or `.mkv`.

## Install the desktop app

The app runs on 64-bit Windows. FFmpeg is included, so there is nothing else to install.

**With the installer:** run `VideoCompressor-Setup.exe`. By default it installs for your user only, into `%LOCALAPPDATA%\Programs\Video Compressor`, so it needs no admin rights. It adds a Start menu entry, and you can choose a desktop icon and a right-click **Send to → Video Compressor** entry. Uninstall it from **Settings → Apps**.

**Without installing:** copy the whole `VideoCompressor` folder from `dist\` anywhere and run `VideoCompressor.exe` in it. Keep the `_internal` folder next to the exe; the app doesn't start without it.

To get either of these, build them first: see [Build the app](#build-the-app).

## Use the desktop app

1. Drag videos or folders onto the window, or open them with **Send to**.
2. Pick a quality, a speed, a codec (H.265 or AV1) and a format (MP4 or MKV). The defaults, **Balanced** quality and **Balanced** speed, give files that are hard to tell from the original in normal viewing.
3. Press **Start**.

By default each result is saved next to its original as `name_smaller.mp4` (or `.mkv`); you can choose an output folder instead. The app remembers your settings.

Notes on the choices:

- **MP4** plays almost everywhere. **MKV** keeps every audio and subtitle track untouched.
- **AV1** files are 15–20% smaller than H.265, but encoding them needs an NVIDIA RTX 40-series card or newer, and older phones and TVs can't play them.
- If the graphics card fails on a file, the app retries it on the CPU.

## Use the command-line tool

You need Python 3 and FFmpeg: either FFmpeg on your `PATH`, or `pip install imageio-ffmpeg`.

```powershell
# One file; writes input_smaller.mkv next to it
python compress_mp4.py input.avi

# One file, to a chosen name
python compress_mp4.py input.avi -o output.mp4 --container mp4

# A folder; writes to input_folder_output\ unless you pass -o
python compress_mp4.py input_folder -o output_folder --recursive

# NVIDIA GPU if there is one, AV1 codec
python compress_mp4.py input.mp4 --gpu auto --codec av1
```

Useful options:

| Option | What it does |
| --- | --- |
| `--gpu {off,auto,nvenc}` | `auto` uses the NVIDIA GPU when available. Default `off` (CPU). |
| `--codec {hevc,av1}` | AV1 is smaller but needs an RTX 40-series GPU. Default `hevc`. |
| `--container {mkv,mp4}` | Default `mkv`. |
| `--crf N` | CPU quality: lower is better and bigger. Default 25, sensible range 22–28. |
| `--nvenc-cq N` | GPU quality: lower is better and bigger. Default 30 (HEVC) or 37 (AV1). |
| `--recursive` | Include subfolders when the input is a folder. |
| `--overwrite` | Replace output files that already exist. |

Run `python compress_mp4.py --help` for the rest.

## Run the app from source

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-gui.txt
.venv\Scripts\python video_compressor_app.py
```

You can pass videos or folders as arguments to queue them at start-up.

## Build the app

You need 64-bit Python on Windows. Do the virtual environment setup from [Run the app from source](#run-the-app-from-source) once, then:

```powershell
.venv\Scripts\python build_exe.py
```

This makes `dist\VideoCompressor\VideoCompressor.exe`. If [Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, it also makes the installer `dist\VideoCompressor-Setup.exe`. To install Inno Setup:

```powershell
winget install JRSoftware.InnoSetup
```

`build_exe.py --onefile` makes a single portable `dist\VideoCompressor.exe` instead. It needs no folder or installer, but takes 10 seconds or more to start every time, because Windows unpacks and virus-scans about 170 MB on each launch.

The version number comes from `APP_VERSION` in `video_compressor_app.py`.

## Files

| File | Purpose |
| --- | --- |
| `video_compressor_app.py` | The desktop app (PySide6). |
| `compress_mp4.py` | The command-line tool, and the encoding settings the app uses. |
| `encode_job.py` | Probing files, detecting the GPU and running FFmpeg with progress, for the app. |
| `build_exe.py` | Builds the exe with PyInstaller and the installer with Inno Setup. |
| `installer.iss` | The Inno Setup script. |
| `requirements-gui.txt` | Python packages for the app and its build. |
