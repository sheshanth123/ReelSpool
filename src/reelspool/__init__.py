"""reelspool: generic video and ambient audio generation library."""

from reelspool.audio import MOOD_PRESETS, synthesize_ambient_audio
from reelspool.video import (
    download_file,
    fetch_nasa_images,
    mux_video_and_audio,
    render_slideshow,
)

__version__ = "0.1.0"

__all__ = [
    "MOOD_PRESETS",
    "__version__",
    "download_file",
    "fetch_nasa_images",
    "mux_video_and_audio",
    "render_slideshow",
    "synthesize_ambient_audio",
]
