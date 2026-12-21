"""Command-line interface for reelspool."""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from reelspool.audio import MOOD_PRESETS, synthesize_ambient_audio
from reelspool.video import (
    download_file,
    ensure_ffmpeg,
    fetch_nasa_images,
    mux_video_and_audio,
    probe_video,
    render_slideshow,
)


def _attach_audio_if_requested(
    ffmpeg: str,
    video_path: Path,
    output_path: Path,
    duration: float,
    music: str,
    mood: str,
    tmp_dir: Path,
) -> Path:
    if music == "none":
        if video_path != output_path:
            shutil.move(str(video_path), str(output_path))
        return output_path

    if music == "ambient":
        audio_path = tmp_dir / "generated_audio.wav"
        synthesize_ambient_audio(duration=duration, output_path=audio_path, mood=mood)
    else:
        audio_path = Path(music)
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

    mux_video_and_audio(ffmpeg, video_path, audio_path, output_path)
    return output_path


def _cmd_slideshow(args: argparse.Namespace) -> None:
    ffmpeg, _ = ensure_ffmpeg()
    slides = fetch_nasa_images(
        query=args.query,
        max_images=args.max_images,
        min_width=args.min_width,
        min_height=args.min_height,
    )
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        raw_mp4 = args.output if args.music == "none" else tmp_dir / "slideshow_raw.mp4"
        _, duration, _ = render_slideshow(
            slides,
            raw_mp4,
            ffmpeg=ffmpeg,
            width=args.width,
            height=args.height,
            fps=args.fps,
            seconds_per_image=args.seconds_per_image,
            transition_seconds=args.transition,
            zoom_max=args.zoom,
            show_captions=not args.no_captions,
            caption_prefix=args.caption_prefix,
            crf=args.crf,
        )
        _attach_audio_if_requested(
            ffmpeg, raw_mp4, args.output, duration, args.music, args.mood, tmp_dir
        )


def _cmd_download(args: argparse.Namespace) -> None:
    ffmpeg, ffprobe = ensure_ffmpeg()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        raw_mp4 = args.output if args.music == "none" else tmp_dir / "downloaded_raw.mp4"
        download_file(args.url, raw_mp4)
        duration, frames, w, h = probe_video(raw_mp4, ffprobe)
        print(f"Video info: {w}x{h}, {frames} frames, {duration:.2f}s")
        _attach_audio_if_requested(
            ffmpeg, raw_mp4, args.output, duration, args.music, args.mood, tmp_dir
        )


def _cmd_mux(args: argparse.Namespace) -> None:
    ffmpeg, ffprobe = ensure_ffmpeg()
    if not args.video.exists():
        raise FileNotFoundError(f"Video file not found: {args.video}")
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        if args.audio:
            audio_path = args.audio
        else:
            duration, _, _, _ = probe_video(args.video, ffprobe)
            audio_path = tmp_dir / "generated_audio.wav"
            synthesize_ambient_audio(duration=duration, output_path=audio_path, mood=args.mood)
        mux_video_and_audio(ffmpeg, args.video, audio_path, args.output)


def _cmd_audio(args: argparse.Namespace) -> None:
    synthesize_ambient_audio(
        duration=args.duration,
        output_path=args.output,
        mood=args.mood,
        sample_rate=args.sample_rate,
        fade_in_sec=args.fade_in,
        fade_out_sec=args.fade_out,
        echo=not args.no_echo,
    )


def build_parser() -> argparse.Namespace | argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reelspool",
        description="Turn images, videos, and ambient audio into social-ready MP4 reels.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_slide = sub.add_parser("slideshow", help="Build a slideshow MP4 from NASA Image Library")
    p_slide.add_argument("-q", "--query", default="moon", help="Image search query")
    p_slide.add_argument("-n", "--max-images", type=int, default=50)
    p_slide.add_argument("-o", "--output", type=Path, default=Path("output_slideshow.mp4"))
    p_slide.add_argument("--width", type=int, default=1280)
    p_slide.add_argument("--height", type=int, default=720)
    p_slide.add_argument("--fps", type=int, default=24)
    p_slide.add_argument("--seconds-per-image", type=float, default=1.5)
    p_slide.add_argument("--transition", type=float, default=0.35)
    p_slide.add_argument("--zoom", type=float, default=1.06)
    p_slide.add_argument("--min-width", type=int, default=400)
    p_slide.add_argument("--min-height", type=int, default=300)
    p_slide.add_argument("--crf", type=int, default=22)
    p_slide.add_argument("--caption-prefix", default="NASA")
    p_slide.add_argument("--no-captions", action="store_true")
    p_slide.add_argument("--music", default="none", help="'none', 'ambient', or path to audio file")
    p_slide.add_argument("--mood", choices=sorted(MOOD_PRESETS), default="space")
    p_slide.set_defaults(func=_cmd_slideshow)

    p_dl = sub.add_parser("download", help="Download a video URL and optionally add audio")
    p_dl.add_argument("-u", "--url", required=True)
    p_dl.add_argument("-o", "--output", type=Path, default=Path("output_video.mp4"))
    p_dl.add_argument("--music", default="ambient")
    p_dl.add_argument("--mood", choices=sorted(MOOD_PRESETS), default="space")
    p_dl.set_defaults(func=_cmd_download)

    p_mux = sub.add_parser("mux", help="Merge a local video with an audio file or generated audio")
    p_mux.add_argument("-v", "--video", type=Path, required=True)
    p_mux.add_argument("-a", "--audio", type=Path, default=None)
    p_mux.add_argument("-o", "--output", type=Path, default=Path("output_muxed.mp4"))
    p_mux.add_argument("--mood", choices=sorted(MOOD_PRESETS), default="space")
    p_mux.set_defaults(func=_cmd_mux)

    p_aud = sub.add_parser("audio", help="Generate a standalone ambient WAV track")
    p_aud.add_argument("-d", "--duration", type=float, required=True)
    p_aud.add_argument("-o", "--output", type=Path, default=Path("ambient_audio.wav"))
    p_aud.add_argument("--mood", choices=sorted(MOOD_PRESETS), default="space")
    p_aud.add_argument("--sample-rate", type=int, default=44100)
    p_aud.add_argument("--fade-in", type=float, default=3.0)
    p_aud.add_argument("--fade-out", type=float, default=4.0)
    p_aud.add_argument("--no-echo", action="store_true")
    p_aud.set_defaults(func=_cmd_audio)

    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
