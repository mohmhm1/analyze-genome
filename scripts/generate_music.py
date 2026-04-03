#!/usr/bin/env python3
"""
Generate ambient background music for the genomic report video.
Uses numpy for fast generation + wave for output.

Produces a calm, atmospheric pad with gentle chord progression.
"""

import wave
import struct
import sys
import os
import numpy as np

SAMPLE_RATE = 44100


def generate_ambient(duration_seconds, output_path):
    """Generate ambient music track using numpy vectorized ops."""
    n = int(SAMPLE_RATE * duration_seconds)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Chord progression: Dm7 -> Am7 -> Fmaj7 -> Cmaj7
    chords = [
        [146.83, 174.61, 220.00, 261.63],  # Dm7
        [110.00, 130.81, 164.81, 196.00],  # Am7
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [130.81, 164.81, 196.00, 246.94],  # Cmaj7
    ]

    chord_dur = 8.0  # seconds per chord
    signal = np.zeros(n, dtype=np.float64)

    for ci, chord in enumerate(chords):
        # Mask for when this chord is active (with crossfade)
        cycle_t = t % (chord_dur * len(chords))
        start = ci * chord_dur
        end = start + chord_dur

        # Envelope per chord instance — fade in/out within each chord window
        active = np.zeros(n)
        for rep in range(int(np.ceil(duration_seconds / (chord_dur * len(chords)))) + 1):
            offset = rep * chord_dur * len(chords)
            local_t = t - offset - start
            mask = (local_t >= 0) & (local_t < chord_dur)
            env = np.where(
                local_t < 2.0, local_t / 2.0,
                np.where(local_t > chord_dur - 2.5, (chord_dur - local_t) / 2.5, 1.0)
            ) * 0.6
            active += np.where(mask, env, 0)

        active = np.clip(active, 0, 1)

        for freq in chord:
            detune = 0.003
            # Detuned pad
            osc1 = np.sin(2 * np.pi * freq * t)
            osc2 = np.sin(2 * np.pi * freq * (1 + detune) * t)
            osc3 = np.sin(2 * np.pi * freq * (1 - detune) * t)
            # Harmonics
            h1 = np.sin(2 * np.pi * freq * 2 * t) * 0.3
            h2 = np.sin(2 * np.pi * freq * 3 * t) * 0.1
            pad = (osc1 + osc2 + osc3 + h1 + h2) / 4.0
            # LFO
            lfo = 1.0 + 0.15 * np.sin(2 * np.pi * (0.12 + freq * 0.0001) * t)
            signal += pad * lfo * active

        # Sub bass
        root = chord[0] / 2.0
        signal += np.sin(2 * np.pi * root * t) * 0.4 * active

        # Shimmer
        shimmer_freq = chord[3] * 2
        shimmer_lfo = 1.0 + 0.5 * np.sin(2 * np.pi * 0.3 * t)
        signal += np.sin(2 * np.pi * shimmer_freq * t) * 0.05 * shimmer_lfo * active

    # Master volume
    signal *= 0.10
    signal = np.clip(signal, -0.95, 0.95)

    # Stereo
    pan = 0.5 + 0.15 * np.sin(t * 0.07)
    left = (signal * (1 - pan) * 1.4 * 32767).astype(np.int16)
    right = (signal * pan * 1.4 * 32767).astype(np.int16)

    # Interleave stereo samples
    stereo = np.column_stack((left, right)).flatten()

    with wave.open(output_path, 'w') as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(stereo.tobytes())

    file_size = os.path.getsize(output_path)
    print(f'{{"output_file": "{output_path}", "duration_seconds": {duration_seconds}, "size_bytes": {file_size}}}')


if __name__ == '__main__':
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 35
    output = sys.argv[2] if len(sys.argv) > 2 else '/tmp/genomic_ambient.wav'
    generate_ambient(duration, output)
