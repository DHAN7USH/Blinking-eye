# ARITRI.eye · Golden Botanical Edition

> Of all the things I could code,<br>
> I chose her eyes.

A silent, interactive ASCII portrait for your desktop. The opening dedication breaks into thousands of characters that settle into the first frame of a ten-second video. Every blink, glance and camera movement in the main portrait comes from that clip.

![ARITRI.eye in Golden Botanical mode, with monochrome ASCII eyes, a red bindi, drifting pink petals and gold flowers in opposite corners](docs/preview.png)

The preview is a frame from the desktop renderer. The player draws the portrait locally, tracks the bindi and animates the petals and goldwork independently. Both source files are included. Playback works offline after setup.

[Linux](#linux) · [macOS](#macos) · [Windows](#windows) · [Make your own portrait](#make-your-own-portrait) · [Controls](#desktop-controls)

## Get the project

On GitHub, choose **Code → Download ZIP**, extract it and open the folder containing `main.py`. If you use Git, you can also clone the repository.

```bash
git clone https://github.com/subhradeepkundu270305/ARITRI.eye.git
cd ARITRI.eye
```

Try the included portrait first. Choose the instructions for your operating system below. Linux is the tested desktop setup. The macOS and Windows instructions use [Miniforge](https://github.com/conda-forge/miniforge#install) to provide [GTK 3](https://anaconda.org/channels/conda-forge/packages/gtk3) and [PyGObject](https://pygobject.gnome.org/getting_started.html#conda) and have not been tested on those systems.

### Linux

On Ubuntu or Zorin OS, open a terminal in the project folder. In VS Code, use **Terminal → New Terminal**. Use the distribution's Python 3.10 or newer in a graphical desktop session.

```bash
sudo apt update
sudo apt install python3-venv python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 fonts-dejavu-core ffmpeg gcc
chmod +x setup.sh run.sh
./setup.sh
./run.sh --windowed --always-on-top --borderless
```

Setup creates `.venv/` with access to the system GTK packages. GCC accelerates character placement and FFmpeg supports exports and tests. For later launches, run only the last command. On other Linux distributions you can also use the [Conda setup](#conda-setup) below.

### macOS

1. Install [Miniforge](https://github.com/conda-forge/miniforge#install) for your Mac. Choose **arm64** for Apple Silicon or **x86_64** for Intel.
2. Open a new **Terminal** window. Type `cd ` with a trailing space, drag the extracted project folder into Terminal and press Return.
3. Follow the [Conda setup](#conda-setup) below. If `conda` is unavailable, use the shell initialization instructions in the Miniforge installer and reopen Terminal.

### Windows

1. Install [Miniforge for Windows](https://github.com/conda-forge/miniforge#install) on a 64-bit Intel or AMD PC. Keep the Start menu shortcuts enabled.
2. Open **Miniforge Prompt** from the Start menu. In File Explorer, open the folder containing `main.py` and copy its path from the address bar.
3. Change to that folder using your actual path, then follow the [Conda setup](#conda-setup).

```bat
cd /d "C:\Users\YourName\Downloads\ARITRI.eye-main"
```

### Conda setup

**For macOS, Windows and other Linux distributions.** Download the TrueType ZIP from the [DejaVu Fonts release](https://github.com/dejavu-fonts/dejavu-fonts/releases/tag/version_2_37). Extract it and copy **DejaVuSansMono.ttf** and **DejaVuSansMono-Bold.ttf** from its `ttf` folder into the project folder beside `main.py`. Keep these local font copies out of your commits.

From the project folder, create the environment once.

```sh
conda create -n aritri -c conda-forge python=3.12 pip gtk3 pygobject pycairo ffmpeg
conda activate aritri
python -m pip install -r requirements.txt
```

**Windows only** — In Miniforge Prompt, tell PyGObject where to find the GTK libraries after activating the environment. Repeat this step in each new prompt.

```bat
set "PYGI_DLL_PATH=%CONDA_PREFIX%\Library\bin"
```

Start the desktop portrait.

```sh
python main.py --windowed --always-on-top --borderless
```

For later launches, open the project folder, run `conda activate aritri`, apply the Windows step if needed, then run the launch command. Use `python main.py` wherever this guide shows `./run.sh` when using Conda. If your desktop restricts floating windows, try `python main.py --fullscreen`.

## Make your own portrait

The nicest part to personalize is the moment the words become the eyes. Pick a short clip and a line that means something to the two of you.

1. **Choose a clip with permission.** Aim for 5–10 seconds of steady, softly lit footage with both eyes and eyebrows visible. A landscape 1280 × 720 H.264 MP4 at 24 FPS is a good starting point. Pick a first frame you like because it becomes the destination of the opening animation.
2. **Save it as `assets/eye-clean.mp4`.** The desktop player prefers this file over the bundled `assets/eye.mp4`. Git ignores the extra MP4. Check the filename printed in the terminal at launch. To return to the original portrait, move your clip out of `assets/`.
3. **Write your dedication.** Open [src/opening.py](src/opening.py) and replace the `MESSAGE` assignment. Keep the literal `\n` between two short lines. Aim for about 30 characters or fewer on the first line and 20 or fewer on the second so the typing finishes before the dissolve.

   ```python
   MESSAGE = "My favorite part of the day?\nSeeing you smile."
   ```

4. **Set the mood.** In [config/settings.json](config/settings.json), choose `"signature"` for gold flowers or `"sakura"` for petals alone under `video.preset`. Set `video.bindi` to `false` if the clip has no bindi. Try a smaller `petals.count` for fewer petals.
5. **Save and relaunch.** Press **F** for fullscreen and **R** to replay the dedication. Press **E** after the assembly for a gentle ending.

The desktop player uses the clip's own blinking and gaze. The browser and export commands use the bundled JPEG and its calibrated eyelid positions. Replacing only the JPEG can misalign the eyes. Use the desktop video workflow for a different person.

**Keep the gift private.** The message and settings are tracked by Git even though the extra MP4 is ignored. Review `git diff` and `git status` before sharing changes. Ask before publishing someone else's portrait or a personal dedication.

## First playback

The first launch takes a few seconds to prepare the glyphs. The window starts black, types the dedication and begins video playback at nine seconds. Only the footage loops. Drag the picture to move it, drag an edge to resize it, or click the window and press **R** to replay the introduction.

If the window does not open, check that you are in the folder containing `main.py`. A font error usually means one of the two DejaVu files is missing. For a photo-only preview without GTK, try `python main.py --browser` in the active environment. See the [troubleshooting guide](docs/guide.md#troubleshooting) for more help.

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
- **Run the tests** with `.venv/bin/python -m unittest discover -s tests -v` on Linux or `python -m unittest discover -s tests -v` in Conda. Use the original dedication, settings and media for these checks. They check the supplied media, playback timestamps, ASCII rendering, eye motion and effects.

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
