#!/usr/bin/env bash
# Compress a raw clip for the site: H.264 MP4 + VP9 WebM + JPG poster, each target <= 5 MB.
#
# Usage (from the landing folder):
#   ./scripts/encode-clip.sh path/to/raw-video.mov final-day
# Writes public/videos/final-day.mp4, .webm and .jpg, then prints the line to paste
# into content/site.ts. Needs ffmpeg (brew install ffmpeg).
#
# Optional: MAX_SECONDS=20 to trim long clips (default 30). Vertical clips stay vertical.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <input-video> <name-without-extension>" >&2
  exit 1
fi
command -v ffmpeg >/dev/null || { echo "ffmpeg not found. Install it: brew install ffmpeg" >&2; exit 1; }

IN="$1"
NAME="$2"
if [[ ! "$NAME" =~ ^[a-z0-9-]+$ ]]; then
  echo "Name must be lowercase letters, numbers and dashes only (e.g. final-day)" >&2
  exit 1
fi
cd "$(dirname "$0")/.."
OUT="public/videos"
mkdir -p "$OUT"
MAX="${MAX_SECONDS:-30}"

# Longest side 1280 px, keep aspect ratio, even dimensions, 30 fps, no audio track larger than needed.
SCALE="scale='if(gt(iw,ih),min(1280,iw),-2)':'if(gt(iw,ih),-2,min(1280,ih))',fps=30"

echo "MP4 (H.264)…"
ffmpeg -hide_banner -loglevel error -y -i "$IN" -t "$MAX" -vf "$SCALE" \
  -c:v libx264 -preset slow -crf 28 -maxrate 1.2M -bufsize 2.4M -pix_fmt yuv420p \
  -c:a aac -b:a 96k -ac 2 -movflags +faststart "$OUT/$NAME.mp4"

echo "WebM (VP9)…"
ffmpeg -hide_banner -loglevel error -y -i "$IN" -t "$MAX" -vf "$SCALE" \
  -c:v libvpx-vp9 -crf 38 -b:v 0 -row-mt 1 -deadline good -cpu-used 4 \
  -c:a libopus -b:a 80k "$OUT/$NAME.webm"

echo "Poster…"
ffmpeg -hide_banner -loglevel error -y -ss 1 -i "$IN" -frames:v 1 -vf "$SCALE" -q:v 4 "$OUT/$NAME.jpg"

for f in "$OUT/$NAME.mp4" "$OUT/$NAME.webm"; do
  size=$(wc -c <"$f")
  printf "%-32s %5.1f MB\n" "$f" "$(echo "$size / 1048576" | bc -l)"
  if (( size > 5242880 )); then
    echo "  Over 5 MB: re-run with MAX_SECONDS=15 (or a shorter clip)." >&2
  fi
done

W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$OUT/$NAME.mp4")
H=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$OUT/$NAME.mp4")
ORIENT=landscape; (( H > W )) && ORIENT=vertical

cat <<SNIPPET

Paste into content/site.ts → clips (fill in title, venue, date):
    {
      id: "$NAME",
      title: "TOURNAMENT NAME",
      venue: "VENUE",
      date: "YYYY-MM-DD",
      mp4: "/videos/$NAME.mp4",
      webm: "/videos/$NAME.webm",
      poster: "/videos/$NAME.jpg",
      orientation: "$ORIENT",
    },
SNIPPET
