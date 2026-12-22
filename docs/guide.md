# ARITRI.eye player guide

[Back to the project and installation instructions](../README.md)

## How the desktop portrait works

The player decodes [eye.mp4](../assets/eye.mp4) into a fixed 320 × 103 grid. It measures the ink coverage of monospace glyphs, samples local contrast around the eyes and keeps quiet cells stable near character boundaries. The renderer follows the timestamps of all 240 source frames. At 60 Hz, the desktop can animate the decorative layers between frames of the 24 FPS recording.

The introduction takes four seconds for the text, one second for the dissolve and four seconds for assembly. The first video frame supplies the destination of each character. The botanical branches then grow for five seconds and stay in bloom between loops. The bindi tracker looks for visible red pigment in the source and leaves the area monochrome when it cannot find a match.

### Adjust the look

Edit [config/settings.json](../config/settings.json) and restart the player. Use the nested `video` section for the desktop clip.

| Setting | Default | What it changes |
| --- | --- | --- |
| `video.preset` | `"signature"` | Choose `pure`, `sakura` or `signature` |
| `video.columns` | 320 | More columns give finer glyphs. Try 240 for a smaller display |
| `video.speed` | 1 | Playback rate. Use 0.75 for three-quarter speed |
| `video.assemblySeconds` | 4 | Time spent forming the portrait after the title and dissolve |
| `video.seekSeconds` | 1 | Size of each arrow-key seek |
| `video.loop` | true | Repeat the clip after it finishes |
| `video.stabilize` | true | Reduce flicker in areas with little movement |
| `video.ornaments`, `video.bindi`, `video.shimmer` | true | Initial visibility of the goldwork, red pigment and moving highlights |
| `petals.count` | 20 | Number of flight paths. Some petals fade at the edges or near the eyes |
| `petals.windDirection`, `petals.windSpeed` | 1, 1 | Use −1 for a leftward wind or 0 for no prevailing wind |
| `petals.size`, `petals.brightness`, `petals.depth` | 1, 1, 1 | Scale petal size, opacity and differences between layers |
| `petals.foregroundBlur` | true | Soften nearby petals |

The player prefers an optional local `assets/eye-clean.mp4` if you have an authorized clean copy of the same footage. Git ignores that alternate file. If neither video is present, the desktop falls back to the photo mode.

## Photo mode and browser editor

The supplied [photograph](../assets/aritri-eyes.jpeg) is 1600 × 900. The [landmarks](../config/landmarks.json) are specific to this portrait. The photo player animates the eyelid contours, shifts the irises within those limits and adds a subtle camera drift. At the default speed each blink lasts 2.3 seconds, with 5–7 seconds of open time between blinks.

```bash
./run.sh --photo --windowed
./run.sh --browser
```

Run one command at a time. The browser editor starts a local server and prints its address. To choose a fixed port, run `./run.sh --no-browser --port 8765` and open [the local editor](http://127.0.0.1:8765/). Other local processes can access the photograph while this server runs. Press **Ctrl+C** in the terminal to stop it.

| Photo controls | Action |
| --- | --- |
| **Space** | Trigger a slow blink |
| **M** / **G** | Toggle camera drift / automatic gaze |
| **Arrow keys** | Glance briefly, then return to the original gaze |
| **R** / **P** / **C** | Replay assembly / pause the scene / toggle petals |
| **H** / **S** in the browser | Show settings / save a PNG snapshot |

Use **Adjust lids** in the browser to drag the upper lid, lower lid or crease points. **Apply** writes a local `config/custom.json` override. **Original** followed by **Apply** restores the supplied traces. Run `./run.sh analyze` to inspect the original photograph and calibration.

Top-level `interval`, `variation` and `duration` control photo blinking. Use `cameraIntensity`, `gazeRange`, `verticalRange`, `gazeDelay`, `gazeHold`, `gazeInterval` and `gazeSpeed` to tune photo motion. These controls leave the recorded movements in the video unchanged.

## Optional photo exports

The exporter creates `output/` on demand. It renders from the still portrait. It does not capture the live GTK window or its video-only gold ornaments. Repeating a command replaces its previous output. Git ignores the entire directory.

| Command | Output |
| --- | --- |
| `./run.sh export still` | Monochrome PNG and plain ASCII text |
| `./run.sh export desktop` | 1920 × 1080 MP4 |
| `./run.sh export reel --intro` | 1080 × 1920 MP4 with photo assembly |
| `./run.sh export 4k` | 2160 × 3840 MP4 |
| `./run.sh export loop` | 1080 × 1920 seamless photo loop |
| `./run.sh export gif` | 960 × 540 GIF |

Animations default to 15 seconds. Use `--seconds 24` for a longer animation or `--no-petals` for monochrome. The `loop` preset always skips the introduction. Run `./run.sh --help` for the full command list.

## Troubleshooting

- **Permission denied on launch** — Run `chmod +x setup.sh run.sh` from the project root, then run `./setup.sh`.
- **Missing GTK, Cairo or fonts** — Install the packages listed in the [README](../README.md). Use the distribution Python and run `./setup.sh` outside any other virtual environment.
- **No graphical display** — Launch from a terminal in a desktop session. Wayland may restrict window positioning or always-on-top behavior.
- **Unexpected photo animation** — Check for `assets/eye.mp4` and launch without `--photo` or `--browser`. The terminal reports the loaded clip.
- **Slow playback** — Try `./run.sh --columns 240 --presentation pure`. Installing GCC enables the optional C accelerator on the next launch.
