# reelspool

Generic Python library and CLI to turn images, remote videos, and synthesized ambient audio into social-ready MP4 reels (YouTube, Instagram, Facebook, and more).

## Features

- **Slideshow builder (`reelspool slideshow`)** — Fetch images (e.g., from NASA's public Image Library API) and render H.264 MP4s with Ken Burns zoom, crossfades, captions, and optional audio.
- **Video downloader & muxer (`reelspool download` / `reelspool mux`)** — Download a remote video or combine local video + audio files with `ffmpeg`.
- **Ambient audio synthesizer (`reelspool audio`)** — Generate stereo ambient WAV tracks purely in Python (`numpy` + `wave`) with mood presets (`space`, `calm`, `deep`).

## Installation

```bash
pip install -e ".[dev,ffmpeg]"
```

## Quick Start

```bash
# Generate a 15-second ambient audio track
reelspool audio -d 15 --mood space -o track.wav

# Build a slideshow video with ambient music
reelspool slideshow -q moon -n 20 --music ambient --mood space -o moon_reel.mp4

# Download a video URL and add ambient music
reelspool download -u https://example.com/clip.mp4 --music ambient -o out.mp4

# Merge a local video with a custom audio track
reelspool mux -v clip.mp4 -a music.mp3 -o final.mp4
```

## Python API

```python
from reelspool import synthesize_ambient_audio

synthesize_ambient_audio(duration=30, output_path="ambient.wav", mood="calm")
```

## License

MIT
