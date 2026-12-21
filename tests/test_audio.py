import wave
from pathlib import Path

from reelspool.audio import MOOD_PRESETS, synthesize_ambient_audio
from reelspool.cli import build_parser


def test_synthesize_ambient_audio_creates_valid_wav(tmp_path: Path):
    out = tmp_path / "test.wav"
    result = synthesize_ambient_audio(duration=1.0, output_path=out, mood="space", sample_rate=16000)
    assert result == out
    assert out.exists()
    with wave.open(str(out), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() == 16000


def test_cli_parser_has_expected_subcommands():
    parser = build_parser()
    args = parser.parse_args(["audio", "-d", "2", "--mood", "calm"])
    assert args.command == "audio"
    assert args.mood in MOOD_PRESETS
