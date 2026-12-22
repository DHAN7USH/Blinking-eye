#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
python3 -m venv --system-site-packages .venv
if ! .venv/bin/python -c 'import numpy, PIL, cv2' 2>/dev/null; then
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
fi
.venv/bin/python -c 'import cv2, numpy, PIL; from PIL import ImageFont; ImageFont.truetype("DejaVuSansMono-Bold.ttf",32); print("OpenCV",cv2.__version__, "NumPy",numpy.__version__, "Pillow",PIL.__version__)'
for tool in ffmpeg ffprobe; do
    command -v "$tool" >/dev/null || echo "Install ffmpeg for video export and inspection."
done
