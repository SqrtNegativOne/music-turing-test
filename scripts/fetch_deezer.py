"""
fetch_deezer.py — Fetch 30-second preview MP3s from Deezer's free API.

HOW IT WORKS:
  Deezer provides free 30-second MP3 previews for most tracks. Their API
  requires no authentication. We use the /radio/{id}/tracks endpoint to get
  curated tracks by genre, then download the preview MP3s.

  Genre radio IDs (found by browsing Deezer's API):
    Pop: 132, Jazz: 129, Classical: 98, Electronic: 106

USAGE:
  python fetch_deezer.py --output ../audio/human/deezer --count 3

WHAT IT DOES:
  1. Queries Deezer API for tracks in each genre
  2. Downloads the 30-second preview MP3 for each track
  3. Saves metadata to a JSON file for later use by prepare_dataset.py
"""

import argparse
import json
import os
import time

import requests

# Deezer genre radio IDs → human-readable genre names
GENRE_RADIOS = {
    "pop": 132,
    "jazz": 129,
    "classical": 98,
    "electronic": 106,
}


def fetch_genre_tracks(genre_name: str, radio_id: int, count: int) -> list[dict]:
    """
    Fetch tracks from a Deezer genre radio.

    The Deezer API returns up to 40 tracks per request. Each track object
    includes a 'preview' field — a direct URL to a 30-second MP3 file hosted
    on Deezer's CDN.

    Args:
        genre_name: Human-readable genre name (for metadata)
        radio_id: Deezer radio ID for this genre
        count: How many tracks to fetch

    Returns:
        List of dicts with track metadata
    """
    url = f"https://api.deezer.com/radio/{radio_id}/tracks"
    print(f"  Fetching {genre_name} tracks from {url}")

    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, json.JSONDecodeError) as e:
        print(f"  [ERROR] Failed to fetch {genre_name}: {e}")
        return []

    tracks = []
    for item in data.get("data", [])[:count]:
        preview_url = item.get("preview", "")
        if not preview_url:
            continue

        tracks.append({
            "deezer_id": item["id"],
            "title": item.get("title", "Unknown"),
            "artist": item.get("artist", {}).get("name", "Unknown"),
            "album": item.get("album", {}).get("title", "Unknown"),
            "preview_url": preview_url,
            "genre": genre_name,
            "duration": 30,  # Deezer previews are always 30s
        })

    print(f"  Got {len(tracks)} {genre_name} tracks")
    return tracks


def download_preview(track: dict, output_dir: str) -> str | None:
    """
    Download a single 30-second preview MP3.

    Args:
        track: Track metadata dict (must have 'preview_url' and 'deezer_id')
        output_dir: Where to save the MP3

    Returns:
        Filename if successful, None if failed
    """
    filename = f"deezer_{track['deezer_id']}.mp3"
    output_path = os.path.join(output_dir, filename)

    if os.path.exists(output_path):
        print(f"    [SKIP] {track['artist']} - {track['title']}")
        return filename

    try:
        resp = requests.get(track["preview_url"], timeout=30)
        resp.raise_for_status()
        with open(output_path, "wb") as f:
            f.write(resp.content)
        print(f"    [OK]   {track['artist']} - {track['title']}")
        return filename
    except requests.RequestException as e:
        print(f"    [FAIL] {track['artist']} - {track['title']} — {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="Fetch Deezer preview MP3s by genre")
    parser.add_argument(
        "--output",
        default="../audio/human/deezer",
        help="Output directory for preview MP3s",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=3,
        help="Number of tracks per genre to download (default: 3)",
    )
    parser.add_argument(
        "--metadata-out",
        default="../data/deezer_metadata.json",
        help="Where to save track metadata JSON",
    )
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)
    os.makedirs(os.path.dirname(args.metadata_out), exist_ok=True)

    all_tracks = []

    print("Fetching tracks from Deezer API...\n")
    for genre_name, radio_id in GENRE_RADIOS.items():
        tracks = fetch_genre_tracks(genre_name, radio_id, args.count)
        all_tracks.extend(tracks)
        # Be polite to the API — small delay between requests
        time.sleep(0.5)

    print(f"\nDownloading {len(all_tracks)} preview MP3s...\n")
    for track in all_tracks:
        filename = download_preview(track, args.output)
        if filename:
            track["filename"] = filename
        # Small delay to avoid hammering the CDN
        time.sleep(0.3)

    # Save metadata for prepare_dataset.py to use later
    successful = [t for t in all_tracks if "filename" in t]
    with open(args.metadata_out, "w", encoding="utf-8") as f:
        json.dump(successful, f, indent=2, ensure_ascii=False)

    print(f"\nDone! {len(successful)} tracks saved.")
    print(f"Metadata written to {args.metadata_out}")


if __name__ == "__main__":
    main()
