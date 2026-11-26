#!/bin/bash
# Rebuilds the class tutorial video (PT-BR captions, no audio) by driving the real GUI.
#
#   tutorial/make_video/make_video.sh [out.mp4]
#
# Needs: ffmpeg, the package installed (the repo .venv is used if present), aula.tgz.
# A fresh copy of the class folder is extracted to $HOME/aula (removed at the end),
# STARLIGHT runs there for real (GUI and run script, ~1 min each).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
OUT=$(realpath -m "${1:-$REPO/tutorial/tutorial_starlight_runner_aula.mp4}")
PY="$REPO/.venv/bin/python"; [ -x "$PY" ] || PY=python3
WD=$HOME/aula
if [ -e "$WD" ] && [ ! -f "$WD/.made_by_video_builder" ]; then
    echo "$WD exists and was not created by this script: move it away first"; exit 1
fi
rm -rf "$WD"; tar xzf "$REPO/aula.tgz" -C "$HOME"; touch "$WD/.made_by_video_builder"
cd "$WD"
# GUI rendered at 1.14x so that its minimum height (816 px) fills the 930 px above the captions
export QT_SCALE_FACTOR=1.14
QT_QPA_PLATFORM=offscreen "$PY" "$HERE/build_video.py" "$WD" "$OUT" "$REPO/logo.png" 2>&1 \
  | grep -v -i -E "propagateSizeHints|wayland|tight layout|app.exec_|does not support raise" || true
cd "$HOME" && rm -rf "$WD"
ls -la "$OUT"
