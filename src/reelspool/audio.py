"""Generic stereo ambient audio synthesizer (pure Python + NumPy)."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

DEFAULT_SAMPLE_RATE = 44100

MOOD_PRESETS: dict[str, dict] = {
    "space": {
        "chords": [
            [110.00, 164.81, 196.00, 246.94, 261.63],  # Am9
            [87.31, 130.81, 174.61, 220.00, 261.63],   # Fmaj7
            [65.41, 130.81, 196.00, 246.94, 293.66],   # Cmaj9
            [98.00, 146.83, 196.00, 246.94, 329.63],   # G6
        ],
        "shimmer": [523.25, 659.25, 783.99, 987.77],
        "chord_len": 12.0,
        "fade_len": 3.5,
        "sub_gain": 0.20,
        "shimmer_gain": 0.032,
        "lfo_hz": 0.08,
    },
    "calm": {
        "chords": [
            [130.81, 164.81, 196.00, 246.94],  # Cmaj7
            [110.00, 130.81, 164.81, 196.00],  # Am7
            [87.31, 130.81, 164.81, 220.00],   # Fmaj7
            [98.00, 123.47, 146.83, 220.00],   # Gadd9
        ],
        "shimmer": [523.25, 587.33, 659.25],
        "chord_len": 10.0,
        "fade_len": 3.0,
        "sub_gain": 0.14,
        "shimmer_gain": 0.022,
        "lfo_hz": 0.06,
    },
    "deep": {
        "chords": [
            [73.42, 110.00, 130.81, 164.81],   # Dm7
            [58.27, 87.31, 116.54, 146.83],    # Bbmaj7
            [65.41, 98.00, 130.81, 155.56],    # Cm7
            [55.00, 82.41, 110.00, 130.81],    # Am7
        ],
        "shimmer": [392.00, 440.00, 523.25],
        "chord_len": 14.0,
        "fade_len": 4.0,
        "sub_gain": 0.28,
        "shimmer_gain": 0.018,
        "lfo_hz": 0.05,
    },
}


def synthesize_ambient_audio(
    duration: float,
    output_path: str | Path,
    *,
    mood: str = "space",
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    fade_in_sec: float = 3.0,
    fade_out_sec: float = 4.0,
    peak_level: float = 0.84,
    echo: bool = True,
    chord_length: float | None = None,
) -> Path:
    """Generate a stereo ambient WAV track of the requested duration."""
    if duration <= 0:
        raise ValueError(f"duration must be positive, got {duration}")
    if mood not in MOOD_PRESETS:
        raise ValueError(f"Unknown mood {mood!r}. Choose from: {', '.join(MOOD_PRESETS)}")

    preset = MOOD_PRESETS[mood]
    chords = preset["chords"]
    chord_len = float(chord_length or preset["chord_len"])
    fade_len = float(preset["fade_len"])
    shimmer_freqs = preset["shimmer"]

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Synthesizing {duration:.1f}s stereo '{mood}' audio -> {out_path}...")
    n_samples = int(np.ceil(duration * sample_rate))
    t = np.arange(n_samples, dtype=np.float32) / sample_rate

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    start = 0.0
    idx = 0
    while start < duration:
        freqs = chords[idx % len(chords)]
        seg_start = max(0, int((start - fade_len * 0.5) * sample_rate))
        seg_end = min(n_samples, int((start + chord_len + fade_len * 0.5) * sample_rate))
        seg_t = t[seg_start:seg_end] - (start - fade_len * 0.5)

        env = np.ones_like(seg_t)
        f_samp = min(len(seg_t) // 2, int(fade_len * sample_rate))
        if f_samp > 0:
            ramp_in = 0.5 * (1.0 - np.cos(np.linspace(0, np.pi, f_samp, dtype=np.float32)))
            env[:f_samp] = ramp_in
            env[-f_samp:] = ramp_in[::-1]

        lfo = 0.80 + 0.20 * np.sin(2.0 * np.pi * preset["lfo_hz"] * seg_t + idx * 0.7)

        pad_l = np.zeros_like(seg_t)
        pad_r = np.zeros_like(seg_t)
        for j, freq in enumerate(freqs):
            detune = 0.0028 * (j + 1)
            weight = 0.22 / (1.0 + 0.35 * j)
            phase_l = 2.0 * np.pi * (freq * (1.0 - detune)) * seg_t + j * 1.1
            phase_r = 2.0 * np.pi * (freq * (1.0 + detune)) * seg_t + j * 1.7
            pad_l += weight * (np.sin(phase_l) + 0.18 * np.sin(2.0 * phase_l))
            pad_r += weight * (np.sin(phase_r) + 0.18 * np.sin(2.0 * phase_r))

        root = freqs[0] * 0.5 if freqs[0] > 90 else freqs[0]
        sub_lfo = 0.6 + 0.4 * np.sin(2.0 * np.pi * 0.12 * seg_t)
        sub = preset["sub_gain"] * np.sin(2.0 * np.pi * root * seg_t) * sub_lfo

        left[seg_start:seg_end] += (pad_l + sub) * env * lfo
        right[seg_start:seg_end] += (pad_r + sub) * env * lfo

        start += chord_len
        idx += 1

    for k, sf in enumerate(shimmer_freqs):
        swell = np.clip(np.sin(2.0 * np.pi * (0.04 + 0.013 * k) * t + k * 2.1), 0.0, 1.0) ** 3
        pan = 0.5 + 0.45 * np.sin(2.0 * np.pi * (0.05 + 0.01 * k) * t + k)
        tone = preset["shimmer_gain"] * np.sin(2.0 * np.pi * sf * t) * swell
        left += tone * (1.0 - pan)
        right += tone * pan

    if echo:
        for delay_s, gain in [(0.37, 0.28), (0.61, 0.19), (0.93, 0.12)]:
            d = int(delay_s * sample_rate)
            if d < n_samples:
                left[d:] += right[:-d] * gain
                right[d:] += left[:-d] * gain

    fi = min(n_samples // 4, int(max(0.0, fade_in_sec) * sample_rate))
    fo = min(n_samples // 4, int(max(0.0, fade_out_sec) * sample_rate))
    if fi > 0:
        ramp = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        left[:fi] *= ramp
        right[:fi] *= ramp
    if fo > 0:
        ramp = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        left[-fo:] *= ramp
        right[-fo:] *= ramp

    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    scale = min(max(peak_level, 0.05), 0.99) / peak
    stereo = np.stack([left * scale, right * scale], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())

    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"DONE audio: {out_path} ({size_mb:.2f} MB, {duration:.1f}s)")
    return out_path
