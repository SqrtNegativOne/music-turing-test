"""
prepare_dataset.py — Merge all music sources into a single songs.json.

HOW IT WORKS:
  This script combines clips from all sources:
    1. SunoCaps AI clips (MP3s from Kaggle download)
    2. MusicCaps human clips (downloaded by download_musiccaps.py)
    3. Deezer human clips (downloaded by fetch_deezer.py)
    4. Manually downloaded Suno explore clips (AI, placed in audio/ai/suno_explore/)

  It assigns genres based on caption keywords, normalizes the metadata,
  and writes a single songs.json that the frontend reads.

USAGE:
  python prepare_dataset.py

WHAT IT PRODUCES:
  data/songs.json — Array of objects like:
  {
    "id": "sc_001",
    "source": "ai",
    "file": "audio/ai/sunocaps/001.mp3",
    "genre": "jazz",
    "duration": 10,
    "reveal": {
      "model": "Suno v3",
      "caption": "A smooth jazz piano piece with brushed drums..."
    }
  }
"""

import argparse
import csv
import json
import os
import re
import sys


# ── Genre detection from captions ──
# These keywords map caption text → genre. Order matters: first match wins.
GENRE_KEYWORDS = {
    "classical": [
        "classical", "orchestra", "symphony", "violin", "cello", "piano concerto",
        "chamber music", "baroque", "sonata", "opera", "string quartet",
    ],
    "jazz": [
        "jazz", "swing", "bebop", "blues", "saxophone", "trumpet solo",
        "improvisation", "big band", "smooth jazz", "bossa nova",
    ],
    "electronic": [
        "electronic", "edm", "synth", "techno", "house", "ambient",
        "drum and bass", "dubstep", "trance", "chillwave", "lo-fi",
    ],
    "pop": [
        "pop", "rock", "hip hop", "rap", "r&b", "country", "folk",
        "indie", "singer", "vocal", "guitar", "catchy",
    ],
}


def detect_genre(caption: str) -> str:
    """
    Guess the genre from a text caption by keyword matching.

    This is intentionally simple — MusicCaps/SunoCaps captions are very
    descriptive (e.g., "a smooth jazz piano trio playing over brushed drums
    with a walking bass line"), so keyword matching works well enough.

    Returns:
        Genre string, or "other" if no keywords match.
    """
    caption_lower = caption.lower()
    for genre, keywords in GENRE_KEYWORDS.items():
        for kw in keywords:
            if kw in caption_lower:
                return genre
    return "other"


def process_sunocaps(sunocaps_csv: str, audio_dir: str) -> list[dict]:
    """Process SunoCaps AI clips from the Kaggle download."""
    songs = []

    if not os.path.exists(sunocaps_csv):
        print(f"  [SKIP] SunoCaps CSV not found: {sunocaps_csv}")
        return songs

    # Pick only variant _1 per caption to avoid overwhelming the pool
    # (Each caption produced 4 Suno variants; we only need one)
    seen_base_ids = set()

    with open(sunocaps_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            caption = row.get("caption", "")
            # Column is "ytid_V" with values like "-0Gj8-vB1q4_1"
            ytid_v = row.get("ytid_V", "").strip()
            if not ytid_v:
                continue

            # Only take variant _1 per base YouTube ID
            base_ytid = ytid_v.rsplit("_", 1)[0]
            if base_ytid in seen_base_ids:
                continue
            seen_base_ids.add(base_ytid)

            # Audio files are named {ytid_V}.mp3 (e.g., "-0Gj8-vB1q4_1.mp3")
            filename = f"{ytid_v}.mp3"
            filepath = os.path.join(audio_dir, filename)

            # Only include if the audio file actually exists
            if not os.path.exists(filepath):
                continue

            genre = detect_genre(caption)
            if genre == "other":
                continue  # Skip unclassifiable clips

            songs.append({
                "id": f"sc_{ytid_v}",
                "source": "ai",
                "file": filepath.replace("\\", "/"),
                "genre": genre,
                "duration": 10,
                "reveal": {
                    "model": "Suno",
                    "caption": caption[:200],
                },
            })

    print(f"  SunoCaps: {len(songs)} AI clips (1 per caption, {len(seen_base_ids)} captions)")
    return songs


def process_musiccaps(sunocaps_csv: str, audio_dir: str, musiccaps_csv: str = None) -> list[dict]:
    """Process MusicCaps human clips that match SunoCaps."""
    songs = []

    if not os.path.exists(sunocaps_csv):
        print(f"  [SKIP] SunoCaps CSV not found: {sunocaps_csv}")
        return songs

    # Load MusicCaps metadata for richer info
    musiccaps_meta = {}
    if musiccaps_csv and os.path.exists(musiccaps_csv):
        with open(musiccaps_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ytid = row.get("ytid", "").strip()
                if ytid:
                    musiccaps_meta[ytid] = row

    # Get base YouTube IDs from SunoCaps (strip _N variant suffix, deduplicate)
    seen_ytids = set()
    with open(sunocaps_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            ytid_v = row.get("ytid_V", "").strip()
            if not ytid_v:
                continue
            # Strip variant suffix: "-0Gj8-vB1q4_1" → "-0Gj8-vB1q4"
            ytid = ytid_v.rsplit("_", 1)[0]
            if ytid in seen_ytids:
                continue  # Only need one entry per YouTube video
            seen_ytids.add(ytid)

            filepath = os.path.join(audio_dir, f"{ytid}.mp3")
            if not os.path.exists(filepath):
                continue

            # Use MusicCaps caption if available, else SunoCaps caption
            mc_row = musiccaps_meta.get(ytid, {})
            caption = mc_row.get("caption", row.get("caption", ""))
            artist = mc_row.get("author_description", "Unknown artist")

            genre = detect_genre(caption)
            if genre == "other":
                continue

            songs.append({
                "id": f"mc_{ytid}",
                "source": "human",
                "file": filepath.replace("\\", "/"),
                "genre": genre,
                "duration": 10,
                "reveal": {
                    "artist": artist,
                    "caption": caption[:200],
                    "youtube_id": ytid,
                },
            })

    print(f"  MusicCaps: {len(songs)} human clips")
    return songs


def process_deezer(metadata_json: str) -> list[dict]:
    """Process Deezer preview clips from fetch_deezer.py output."""
    songs = []

    if not os.path.exists(metadata_json):
        print(f"  [SKIP] Deezer metadata not found: {metadata_json}")
        return songs

    with open(metadata_json, "r", encoding="utf-8") as f:
        tracks = json.load(f)

    for track in tracks:
        audio_path = os.path.join("audio/human/deezer", track.get("filename", ""))
        if not os.path.exists(audio_path):
            continue

        songs.append({
            "id": f"dz_{track['deezer_id']}",
            "source": "human",
            "file": audio_path.replace("\\", "/"),
            "genre": track.get("genre", "pop"),
            "duration": 30,
            "reveal": {
                "artist": track.get("artist", "Unknown"),
                "title": track.get("title", "Unknown"),
                "album": track.get("album", ""),
            },
        })

    print(f"  Deezer: {len(songs)} human clips")
    return songs


def process_suno_explore(audio_dir: str, metadata_file: str = None) -> list[dict]:
    """
    Process manually downloaded Suno explore clips.

    Users download these manually from suno.com/explore → sunodownloader.io.
    They should place MP3s in audio/ai/suno_explore/ and optionally create a
    suno_explore.json metadata file.
    """
    songs = []

    if not os.path.exists(audio_dir):
        print(f"  [SKIP] Suno explore folder not found: {audio_dir}")
        return songs

    # Load optional metadata
    meta = {}
    if metadata_file and os.path.exists(metadata_file):
        with open(metadata_file, "r", encoding="utf-8") as f:
            meta_list = json.load(f)
            for item in meta_list:
                meta[item.get("filename", "")] = item

    for filename in sorted(os.listdir(audio_dir)):
        if not filename.endswith(".mp3"):
            continue

        filepath = os.path.join(audio_dir, filename)
        track_meta = meta.get(filename, {})

        genre = track_meta.get("genre", "pop")
        caption = track_meta.get("caption", track_meta.get("title", filename))

        # Generate a clean ID from the filename
        clean_name = re.sub(r"[^a-z0-9]", "_", filename.lower().replace(".mp3", ""))

        songs.append({
            "id": f"sx_{clean_name}",
            "source": "ai",
            "file": filepath.replace("\\", "/"),
            "genre": genre,
            "duration": track_meta.get("duration", 25),
            "reveal": {
                "model": "Suno",
                "caption": caption[:200],
            },
        })

    print(f"  Suno Explore: {len(songs)} AI clips")
    return songs


def main():
    parser = argparse.ArgumentParser(description="Build songs.json from all music sources")
    parser.add_argument("--output", default="data/songs.json", help="Output JSON path")
    args = parser.parse_args()

    # Resolve all paths relative to the project root (one level up from scripts/)
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    os.chdir(project_root)
    print(f"Project root: {project_root}")
    print("Building songs.json from all sources...\n")

    all_songs = []

    # Tier 1: SunoCaps AI clips
    all_songs.extend(process_sunocaps(
        "data/sunocaps.csv",
        "audio/ai/sunocaps",
    ))

    # Tier 1: MusicCaps human clips (paired with SunoCaps)
    all_songs.extend(process_musiccaps(
        "data/sunocaps.csv",
        "audio/human/musiccaps",
        "data/musiccaps.csv",
    ))

    # Tier 2: Deezer human clips
    all_songs.extend(process_deezer("data/deezer_metadata.json"))

    # Tier 2: Suno explore AI clips
    all_songs.extend(process_suno_explore(
        "audio/ai/suno_explore",
        "data/suno_explore.json",
    ))

    # ── Balance AI/Human counts ──
    # Cap AI clips so the pool is roughly 50/50
    ai_songs = [s for s in all_songs if s["source"] == "ai"]
    human_songs = [s for s in all_songs if s["source"] == "human"]
    human_count = len(human_songs)

    if len(ai_songs) > human_count and human_count > 0:
        # Keep a balanced set: pick AI clips spread across genres
        import random
        random.seed(42)  # Reproducible selection
        random.shuffle(ai_songs)

        # Try to keep genre distribution balanced
        ai_by_genre = {}
        for s in ai_songs:
            ai_by_genre.setdefault(s["genre"], []).append(s)

        target_per_genre = max(1, human_count // len(ai_by_genre)) if ai_by_genre else 0
        balanced_ai = []
        for genre, songs in ai_by_genre.items():
            balanced_ai.extend(songs[:target_per_genre])

        # Fill remaining slots if we haven't reached human_count
        remaining = [s for s in ai_songs if s not in balanced_ai]
        while len(balanced_ai) < human_count and remaining:
            balanced_ai.append(remaining.pop(0))

        print(f"\n  Balanced: {len(ai_songs)} AI -> {len(balanced_ai)} AI (to match {human_count} human)")
        all_songs = balanced_ai + human_songs
    else:
        print(f"\n  No balancing needed ({len(ai_songs)} AI, {human_count} human)")

    # ── Summary ──
    ai_count = sum(1 for s in all_songs if s["source"] == "ai")
    human_count = sum(1 for s in all_songs if s["source"] == "human")
    genres = {}
    for s in all_songs:
        genres[s["genre"]] = genres.get(s["genre"], 0) + 1

    print(f"\n{'='*40}")
    print(f"Total: {len(all_songs)} songs ({ai_count} AI, {human_count} human)")
    print(f"Genres: {genres}")
    print(f"{'='*40}")

    if len(all_songs) == 0:
        print("\nWARNING: No songs found! Make sure you've:")
        print("  1. Downloaded SunoCaps from Kaggle → data/sunocaps.csv + audio/ai/sunocaps/")
        print("  2. Run download_musiccaps.py → audio/human/musiccaps/")
        print("  3. Run fetch_deezer.py → audio/human/deezer/")
        print("  4. (Optional) Placed Suno explore MP3s in audio/ai/suno_explore/")

    # Write output
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(all_songs, f, indent=2, ensure_ascii=False)

    print(f"\nWrote {args.output}")


if __name__ == "__main__":
    main()
