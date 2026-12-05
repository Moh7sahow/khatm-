#!/usr/bin/env bash
# Mux the rendered picture with the sound design: loudness -14 LUFS, true peak -1 dBTP, AAC 320k.
set -euo pipefail
cd "$(dirname "$0")/out"
ffmpeg -y -loglevel error -i khatm-ad-silent.mp4 -i khatm-ad-sound.wav \
  -filter_complex "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 320k -ar 48000 -shortest -movflags +faststart khatm-ad.mp4
echo "wrote $(pwd)/khatm-ad.mp4"
