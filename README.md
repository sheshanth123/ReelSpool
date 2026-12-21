# reelspool

Generic Python library and CLI to turn images, remote videos, and synthesized ambient audio into social-ready MP4 reels (YouTube, Instagram, Facebook, and more).

## Installation

Install from PyPI (once published):

```bash
pip install reelspool
# or with uv
uv add reelspool
```

Include optional `ffmpeg` fallback support:

```bash
pip install "reelspool[ffmpeg]"
```

For local development from source:

```bash
uv sync --extra dev --extra ffmpeg
```

## Usage

### CLI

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

### Python API

```python
from reelspool import synthesize_ambient_audio

synthesize_ambient_audio(duration=30, output_path="ambient.wav", mood="calm")
```

## Dependencies

| Category | Packages | Purpose |
|---|---|---|
| Runtime | `numpy` (`>=1.24`) | Ambient stereo audio synthesis |
| Runtime | `pillow` (`>=10.0`) | Image processing and caption rendering |
| Runtime | `requests` (`>=2.31`) | Remote image fetches and video downloads |
| Optional (`ffmpeg`) | `imageio-ffmpeg` (`>=0.4.9`) | Fallback `ffmpeg` binary when not on `PATH` |
| Optional (`dev`) | `pytest` (`>=8.0`), `build` (`>=1.2`) | Unit testing and PEP 517 builds |
| Build & Tooling | `hatchling` (`>=1.24`), `uv` | Build backend, lockfile (`uv.lock`), and packaging |

Standard library modules used include `argparse`, `concurrent.futures`, `io`, `json`, `os`, `pathlib`, `shutil`, `subprocess`, `sys`, `tempfile`, `textwrap`, and `wave`.

## Development

```bash
uv run --extra dev pytest
uv build
```

## License

MIT — see [LICENSE](LICENSE).
