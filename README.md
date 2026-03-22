# Musical Turing Test

**Can you tell AI-generated music from human-made?**

Listen to short clips, place your bets, and find out. Genre-matched rounds, a streak-based scoring system, and shareable results.

---

## Play

Open `index.html` in a browser, or serve it locally:

```powershell
# Windows — double-click run.ps1, or:
python -m http.server 8000
# Then open http://localhost:8000
```

No install, no build step, no backend.

---

## How It Works

Each round you hear a clip and guess: **AI or Human?**

- Start with **1000 points**
- Set your bet (100 → ALL IN) before guessing
- Correct: `+bet` + streak bonus (+25 per consecutive correct, from the 2nd onward)
- Wrong: `−bet`
- Below 100 pts: forced minimum bet of 100
- Share your results as an emoji grid at the end

---

## Music Sources

| Source | Type | Format |
|---|---|---|
| [SunoCaps](https://www.kaggle.com/datasets/muiznazaruddin/sunocaps) (Kaggle) | AI | 10s MP3 |
| [MusicCaps](https://google.github.io/audioset/musiccaps/) (YouTube) | Human | 10s MP3 |
| [Deezer](https://developers.deezer.com/api) previews | Human | 30s MP3 |
| Suno Explore (manual) | AI | varies |

Current library: **127 songs** — 55 AI, 72 human across pop, electronic, classical, and jazz.

---

## Rebuilding the Song Library

### Prerequisites

- Python 3.8+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp): `pip install yt-dlp`
- [ffmpeg](https://ffmpeg.org/download.html) — install and add to PATH
- Firefox (for YouTube cookie auth)
- Node.js (for YouTube bot detection bypass)

### Download audio

```bash
cd scripts

# Human clips from YouTube (MusicCaps)
python download_musiccaps.py

# Human previews from Deezer
python fetch_deezer.py
```

AI clips (SunoCaps) come from [this Kaggle dataset](https://www.kaggle.com/datasets/muiznazaruddin/sunocaps) — download and place in `audio/ai/sunocaps/`.

### Rebuild songs.json

```bash
cd scripts && python prepare_dataset.py
```

This handles genre detection, deduplication, and AI/human balancing automatically.

---

## Project Structure

```
music-turing-test/
├── index.html          # Single page, 3 screens: PLAYING → REVEAL → RESULTS
├── css/style.css       # Dark theme, CSS custom properties
├── js/
│   ├── game.js         # State machine, scoring, audio player
│   └── share.js        # Clipboard share with emoji grid
├── data/songs.json     # Pre-curated song library
├── audio/              # Local audio files (not in repo — download separately)
│   ├── ai/sunocaps/
│   ├── ai/suno_explore/
│   ├── human/musiccaps/
│   └── human/deezer/
└── scripts/            # Data pipeline scripts
```

---

## License

Audio clips are used under their respective source licenses (Kaggle/SunoCaps, YouTube/MusicCaps fair use, Deezer 30s previews). This project's code is MIT.
