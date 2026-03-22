"""
download_musiccaps.py — Download human music clips from YouTube via yt-dlp.

HOW IT WORKS:
  MusicCaps is Google's dataset of 5,521 expert-captioned 10-second clips from
  YouTube. SunoCaps was built from 64 of those captions, so we download just
  those 64 matching YouTube clips to get perfectly paired AI/human samples.

PREREQUISITES:
  1. pip install -r requirements.txt
  2. Make sure ffmpeg is installed and on your PATH
     (yt-dlp needs it to extract/convert audio)

USAGE:
  python download_musiccaps.py --sunocaps ../data/sunocaps.csv --output ../audio/human/musiccaps

WHAT IT DOES:
  1. Reads the SunoCaps CSV to get the list of caption IDs (ytid column)
  2. Downloads the matching YouTube clips as MP3
  3. Trims each to exactly 10 seconds at the specified start time
  4. Saves as {ytid}.mp3 in the output folder
"""

import argparse
import csv
import os
import subprocess
import sys


def download_clip(ytid: str, start_sec: float, duration: float, output_dir: str, ffmpeg_dir: str = None) -> bool:
    """
    Download a single YouTube clip, trim it, and save as MP3.

    Args:
        ytid: YouTube video ID (the part after v= in the URL)
        start_sec: Where in the video to start the clip (seconds)
        duration: How long the clip should be (seconds)
        output_dir: Folder to save the MP3 into

    Returns:
        True if successful, False otherwise
    """
    output_path = os.path.join(output_dir, f"{ytid}.mp3")

    # Skip if already downloaded
    if os.path.exists(output_path):
        print(f"  [SKIP] {ytid} — already exists")
        return True

    url = f"https://www.youtube.com/watch?v={ytid}"

    # yt-dlp command explained:
    #   -x                → extract audio only (no video)
    #   --audio-format mp3 → convert to MP3
    #   --postprocessor-args → pass flags to ffmpeg for trimming
    #   -ss = start time, -t = duration
    cmd = [
        "yt-dlp",
        "-x",
        "--audio-format", "mp3",
        "--postprocessor-args",
        f"ffmpeg:-ss {start_sec} -t {duration}",
        "-o", output_path,
        "--no-playlist",
        "--quiet",
        url,
    ]

    # If a local ffmpeg directory is provided, tell yt-dlp where to find it
    if ffmpeg_dir:
        cmd.insert(1, "--ffmpeg-location")
        cmd.insert(2, ffmpeg_dir)

    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"  [OK]   {ytid}")
        return True
    except subprocess.CalledProcessError as e:
        # Videos get deleted/privated over time — this is expected
        print(f"  [FAIL] {ytid} — {e.stderr.strip()[:80] if e.stderr else 'unknown error'}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Download MusicCaps clips matching SunoCaps")
    parser.add_argument(
        "--sunocaps",
        default="../data/sunocaps.csv",
        help="Path to the SunoCaps CSV file (from Kaggle download)",
    )
    parser.add_argument(
        "--musiccaps",
        default="../data/musiccaps.csv",
        help="Path to the MusicCaps CSV file (optional, for start_sec lookup)",
    )
    parser.add_argument(
        "--output",
        default="../audio/human/musiccaps",
        help="Output directory for downloaded MP3 clips",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=10.0,
        help="Clip duration in seconds (default: 10)",
    )
    parser.add_argument(
        "--ffmpeg-dir",
        default=None,
        help="Path to directory containing ffmpeg binary (if not on PATH)",
    )
    args = parser.parse_args()

    # ── Load SunoCaps CSV to get the YouTube IDs we need ──
    if not os.path.exists(args.sunocaps):
        print(f"ERROR: SunoCaps CSV not found at: {args.sunocaps}")
        print("Download it from: https://www.kaggle.com/datasets/miguelcivit/sunocaps")
        print("Place the CSV in the data/ folder.")
        sys.exit(1)

    # Read SunoCaps to get ytid list
    # Column is "ytid_V" with values like "-0Gj8-vB1q4_1" (base_id + variant suffix)
    # Each caption has 4 variants — we only need the unique base YouTube IDs
    sunocaps_ids = {}
    with open(args.sunocaps, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ytid_v = row.get("ytid_V", "").strip()
            if not ytid_v:
                continue
            # Strip variant suffix: "-0Gj8-vB1q4_1" → "-0Gj8-vB1q4"
            base_ytid = ytid_v.rsplit("_", 1)[0]
            if base_ytid not in sunocaps_ids:
                sunocaps_ids[base_ytid] = row

    print(f"Found {len(sunocaps_ids)} unique YouTube IDs in SunoCaps CSV")

    # ── Optionally load MusicCaps for precise start times ──
    # MusicCaps has a 'start_s' column telling us where the 10s clip begins
    start_times = {}
    if os.path.exists(args.musiccaps):
        with open(args.musiccaps, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ytid = row.get("ytid", "").strip()
                start_s = row.get("start_s", "0")
                try:
                    start_times[ytid] = float(start_s)
                except ValueError:
                    start_times[ytid] = 0.0
        print(f"Loaded start times for {len(start_times)} clips from MusicCaps")
    else:
        print("MusicCaps CSV not found — using start_s=0 for all clips")
        print("(For precise timing, download from: https://huggingface.co/datasets/google/MusicCaps)")

    # ── Create output directory ──
    os.makedirs(args.output, exist_ok=True)

    # ── Download each clip ──
    print(f"\nDownloading {len(sunocaps_ids)} clips to {args.output}...\n")

    success = 0
    failed = 0
    for ytid in sunocaps_ids:
        start_sec = start_times.get(ytid, 0.0)
        if download_clip(ytid, start_sec, args.duration, args.output, args.ffmpeg_dir):
            success += 1
        else:
            failed += 1

    print(f"\nDone! {success} downloaded, {failed} failed.")
    if failed > 0:
        print("(Failed clips are usually deleted/private YouTube videos — this is normal.)")


if __name__ == "__main__":
    main()
