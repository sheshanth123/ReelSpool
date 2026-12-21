"""Generic video building, downloading, and audio-muxing utilities."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

NASA_SEARCH_URL = "https://images-api.nasa.gov/search"
DEFAULT_SKIP_WORDS = (
    "logo",
    "patch",
    "badge",
    "infographic",
    "chart",
    "diagram",
    "poster",
    "graphic",
    "artist",
)


def ensure_ffmpeg() -> tuple[str, str | None]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return ffmpeg, ffprobe
    if ffmpeg:
        return ffmpeg, None
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg"]
    )
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe(), ffprobe


def probe_video(path: Path, ffprobe: str | None) -> tuple[float, int, int, int]:
    if not ffprobe:
        raise RuntimeError("ffprobe is required to inspect video duration and metadata.")
    cmd = [
        ffprobe,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_streams",
        "-show_format",
        str(path),
    ]
    info = json.loads(subprocess.check_output(cmd, text=True))
    duration = float(info["format"]["duration"])
    vstream = next(s for s in info["streams"] if s["codec_type"] == "video")
    frames = int(vstream.get("nb_frames") or 0)
    width = int(vstream.get("width", 0))
    height = int(vstream.get("height", 0))
    return duration, frames, width, height


def load_font(size: int = 22):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _download_image(candidate: tuple[str, str], min_width: int, min_height: int):
    title, img_url = candidate
    try:
        r = requests.get(img_url, timeout=20)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        if img.width < min_width or img.height < min_height:
            return None
        return (img, title, img_url)
    except Exception:
        return None


def fetch_nasa_images(
    query: str,
    max_images: int = 50,
    min_width: int = 400,
    min_height: int = 300,
    max_pages: int = 6,
    workers: int = 10,
    skip_words: tuple[str, ...] = DEFAULT_SKIP_WORDS,
) -> list[tuple[Image.Image, str, str]]:
    """Fetch images from the NASA Image and Video Library API for any search query."""
    print(f"Querying NASA Image Library API for '{query}' (up to {max_images} images)...")
    candidates: list[tuple[str, str]] = []
    seen_titles: set[str] = set()

    for page in range(1, max_pages + 1):
        if len(candidates) >= int(max_images * 1.4):
            break
        resp = requests.get(
            NASA_SEARCH_URL,
            params={"q": query, "media_type": "image", "page_size": 100, "page": page},
            timeout=30,
        )
        resp.raise_for_status()
        items = resp.json().get("collection", {}).get("items", [])
        if not items:
            break

        for item in items:
            data_list = item.get("data", [])
            links = item.get("links", [])
            if not data_list or not links:
                continue
            title = (data_list[0].get("title") or query).strip()
            if title.lower() in seen_titles:
                continue
            if skip_words and any(w in title.lower() for w in skip_words):
                continue

            img_url = None
            for link in links:
                href = link.get("href", "")
                if link.get("render") == "image" and href.lower().endswith(
                    (".jpg", ".jpeg", ".png")
                ):
                    img_url = href
                    break
            if not img_url:
                continue
            seen_titles.add(title.lower())
            candidates.append((title, img_url))

    print(f"Found {len(candidates)} candidate images. Downloading...")
    selected: list[tuple[Image.Image, str, str]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(_download_image, c, min_width, min_height) for c in candidates
        ]
        for fut in as_completed(futures):
            result = fut.result()
            if result is not None:
                selected.append(result)
                if len(selected) % 10 == 0 or len(selected) == max_images:
                    print(f"  Downloaded {len(selected)}/{max_images}")
                if len(selected) >= max_images:
                    for pending in futures:
                        pending.cancel()
                    break

    if not selected:
        raise RuntimeError(f"No usable images found for query {query!r}.")
    print(f"Ready with {len(selected)} images.")
    return selected


def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url} -> {dest}")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", 0))
        got = 0
        next_report = 20
        with open(dest, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                f.write(chunk)
                got += len(chunk)
                if total:
                    pct = int(got * 100 / total)
                    if pct >= next_report:
                        print(f"  {pct}% ({got / (1024*1024):.1f} / {total / (1024*1024):.1f} MB)")
                        next_report += 20
    print(f"Downloaded: {dest} ({dest.stat().st_size / (1024*1024):.2f} MB)")
    return dest


def draw_caption(
    frame: Image.Image,
    title: str,
    font,
    prefix: str = "",
) -> Image.Image:
    short = textwrap.shorten(title, width=68, placeholder="...")
    caption = f"{prefix}  |  {short}" if prefix else short
    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    bar_h = 54
    w, h = frame.size
    draw.rectangle([(0, h - bar_h), (w, h)], fill=(0, 0, 0, 165))
    bbox = draw.textbbox((0, 0), caption, font=font)
    text_h = bbox[3] - bbox[1]
    text_y = h - bar_h + (bar_h - text_h) // 2 - 2
    draw.text((28, text_y), caption, font=font, fill=(240, 244, 248, 255))
    return Image.alpha_composite(frame.convert("RGBA"), overlay).convert("RGB")


def render_slideshow(
    slides: list[tuple[Image.Image, str, str]],
    output_path: Path,
    *,
    ffmpeg: str,
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    seconds_per_image: float = 1.5,
    transition_seconds: float = 0.35,
    zoom_max: float = 1.06,
    show_captions: bool = True,
    caption_prefix: str = "",
    crf: int = 22,
) -> tuple[Path, float, int]:
    """Render a slideshow MP4 with optional Ken Burns zoom, crossfades, and captions."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    font = load_font(22) if show_captions else None
    hold_frames = max(1, int(round(seconds_per_image * fps)))
    fade_frames = max(0, int(round(transition_seconds * fps)))

    cmd = [
        ffmpeg,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-crf",
        str(crf),
        str(output_path),
    ]

    print(f"Encoding {len(slides)} slides ({width}x{height} @ {fps} fps) -> {output_path}...")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    prev_tail = None
    total_frames = 0

    try:
        for idx, (img, title, _url) in enumerate(slides):
            base = ImageOps.contain(img, (width, height), method=Image.Resampling.LANCZOS)
            frames_this_slide = []
            for f in range(hold_frames):
                t = f / max(hold_frames - 1, 1)
                zoom = 1.0 + (zoom_max - 1.0) * t
                if zoom > 1.0:
                    zw = int(round(base.width * zoom))
                    zh = int(round(base.height * zoom))
                    scaled = base.resize((zw, zh), Image.Resampling.BILINEAR)
                    crop_w = min(zw, width)
                    crop_h = min(zh, height)
                    left = (zw - crop_w) // 2
                    top = (zh - crop_h) // 2
                    scaled = scaled.crop((left, top, left + crop_w, top + crop_h))
                else:
                    scaled = base
                canvas = Image.new("RGB", (width, height), (0, 0, 0))
                canvas.paste(scaled, ((width - scaled.width) // 2, (height - scaled.height) // 2))
                if show_captions and font is not None:
                    canvas = draw_caption(canvas, title, font, prefix=caption_prefix)
                frames_this_slide.append(canvas)

            if prev_tail is not None and fade_frames > 0:
                blend_count = min(fade_frames, len(prev_tail), len(frames_this_slide))
                for b in range(blend_count):
                    alpha = (b + 1) / (blend_count + 1)
                    blended = Image.blend(prev_tail[b], frames_this_slide[b], alpha)
                    proc.stdin.write(blended.tobytes())
                    total_frames += 1
                start_idx = blend_count
            else:
                start_idx = 0

            if idx < len(slides) - 1 and fade_frames > 0:
                end_idx = max(start_idx, len(frames_this_slide) - fade_frames)
                for frame in frames_this_slide[start_idx:end_idx]:
                    proc.stdin.write(frame.tobytes())
                    total_frames += 1
                prev_tail = frames_this_slide[end_idx:]
            else:
                for frame in frames_this_slide[start_idx:]:
                    proc.stdin.write(frame.tobytes())
                    total_frames += 1
                prev_tail = None

            if (idx + 1) % 10 == 0 or idx == len(slides) - 1:
                print(f"  Encoded slide {idx + 1}/{len(slides)} ({total_frames} frames)")

        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed:\n{stderr[-1500:]}")
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()

    duration = total_frames / fps
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"DONE video: {output_path} ({size_mb:.2f} MB, {duration:.1f}s, {total_frames} frames)")
    return output_path, duration, total_frames


def mux_video_and_audio(
    ffmpeg: str,
    video_in: Path,
    audio_in: Path,
    output_path: Path,
    audio_bitrate: str = "192k",
) -> Path:
    """Combine a video file and an audio file into an H.264/AAC MP4."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Merging {video_in} + {audio_in} -> {output_path}...")
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_in),
        "-i",
        str(audio_in),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        audio_bitrate,
        "-movflags",
        "+faststart",
        "-shortest",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg mux failed:\n{proc.stderr[-1500:]}")
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"DONE muxed: {output_path} ({size_mb:.2f} MB)")
    return output_path
