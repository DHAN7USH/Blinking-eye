# ARITRI.eye · Golden Botanical Edition

> Of all the things I could code,<br>
> I chose her eyes.

A silent, interactive ASCII portrait for the Linux desktop. The opening dedication breaks into thousands of characters that settle into the first frame of a ten-second video. Every blink, glance and camera movement in the main portrait comes from that clip.

![ARITRI.eye in Golden Botanical mode, with monochrome ASCII eyes, a red bindi, drifting pink petals and gold flowers in opposite corners](docs/preview.png)

The preview is a frame from the desktop renderer. The player draws the portrait locally, tracks the bindi and animates the petals and goldwork independently. Both source files are included. Playback works offline after setup.

## Run it on Ubuntu or Zorin OS

Use Python 3.10 or newer and a graphical Linux session. Open the project folder in VS Code, then open **Terminal → New Terminal**. Run these commands from the folder containing `run.sh`.

```bash
sudo apt update
sudo apt install python3-venv python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 fonts-dejavu-core ffmpeg gcc
./setup.sh
./run.sh --windowed --always-on-top --borderless
```

Setup creates `.venv/` with access to the system GTK packages. It installs missing Python dependencies from [requirements.txt](requirements.txt). GCC accelerates character placement and FFmpeg supports exports and tests.

The first launch takes a few seconds to prepare the glyphs. The window starts black, types the dedication and begins video playback at nine seconds. Only the footage loops. Drag the picture to move it, drag an edge to resize it, or click the window and press **R** to replay the introduction.

## Choose a presentation

Switch during playback without losing your place.

| Key | Appearance | Launch command |
| --- | --- | --- |
| **1** | Pure ASCII in monochrome | `./run.sh --presentation pure` |
| **2** | Sakura Cinema with pink petals, subtle glow and a red bindi | `./run.sh --presentation sakura` |
| **3** | Golden Botanical with flowering corners, the default | `./run.sh` |

For fullscreen use `./run.sh --fullscreen`. For a smaller floating window, add `--width 880 --height 495` to the launch command.

## Desktop controls

| Key | Action |
| --- | --- |
| **Space** / **P** | Pause the footage / pause the whole scene |
| **←** / **→** | Seek one second backward or forward after the opening |
| **R** / **L** | Replay from black / toggle video looping |
| **C** / **V** | Toggle petals / bindi color |
| **O** / **S** | Toggle gold ornaments / their shimmer |
| **E** | Disperse the portrait into darkness. Press **Space** to resume |
| **F** / **Esc** | Toggle fullscreen / return to the window |
| **T** / **B** | Toggle always-on-top / window borders |
| **Q** | Quit |

## Explore the project

- **Tune playback.** Try `./run.sh --columns 240 --speed 0.75`. To keep changes, edit the `video` and `petals` sections in [settings.json](config/settings.json) and restart.
- **Try the still portrait.** Run `./run.sh --photo` for animated eyelids and gaze based on the JPEG. Use `./run.sh --browser` for the local photo editor. The browser and export commands use this photo mode.
- **Read the [player guide](docs/guide.md)** for customization, controls, exports and troubleshooting.
- **Run the tests** with `.venv/bin/python -m unittest discover -s tests -v` after setup. They check the supplied media, playback timestamps, ASCII rendering, eye motion and effects.

```text
assets/       Source video and calibrated portrait photograph
config/       Playback defaults and eyelid landmarks
docs/         Player guide and preview
src/          Python renderer, GTK window and optional C accelerator
tests/        Unit tests and manual playback checks
web/          Browser-based photo editor
main.py       Command-line entry point
run.sh        Launcher
setup.sh      Python environment setup
```

The original portrait media depicts a real person. Please respect her privacy and ask permission before reusing or redistributing the footage or photograph.
