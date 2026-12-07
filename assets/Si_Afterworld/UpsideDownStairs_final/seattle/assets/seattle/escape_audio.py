"""Deterministic original Foley for the first-person Seattle escape sequence.

Only mathematical oscillators and seeded noise are used; no audio recordings,
music, downloads, or sample libraries are required. Requires NumPy, included
with the installed TouchDesigner Python. Run this file to recreate the WAV.
"""
from pathlib import Path
import argparse
import json
import wave

import numpy as np

SAMPLE_RATE = 48000
DURATION = 16.0
QUAKES = (1.8, 6.2, 10.4, 13.6)
SEED = 20261120


def band_noise(rng, count, low, high):
    """Soft band edges keep the synthetic texture free of sharp FFT ringing."""
    frequencies = np.fft.rfftfreq(count, 1.0 / SAMPLE_RATE)
    spectrum = np.fft.rfft(rng.normal(size=count))
    safe = np.maximum(frequencies, 0.01)
    shape = 1.0 / np.sqrt(1.0 + (safe / high) ** 8)
    if low:
        shape *= 1.0 / np.sqrt(1.0 + (low / safe) ** 8)
    spectrum *= shape
    value = np.fft.irfft(spectrum, n=count)
    return value / max(1e-9, np.std(value))


def add_sound(track, mono, start_seconds, gain=1.0, pan=0.0):
    start = round(start_seconds * SAMPLE_RATE)
    source_offset = max(0, -start)
    start = max(0, start)
    count = min(len(mono) - source_offset, len(track) - start)
    if count <= 0:
        return
    # Constant-power pan; moderate panning avoids unnatural headphones bounce.
    angle = (np.clip(pan, -1.0, 1.0) + 1.0) * np.pi / 4.0
    sample = mono[source_offset:source_offset + count] * gain
    track[start:start + count, 0] += sample * np.cos(angle)
    track[start:start + count, 1] += sample * np.sin(angle)


def render(output):
    rng = np.random.default_rng(SEED)
    count = round(DURATION * SAMPLE_RATE)
    time = np.arange(count) / SAMPLE_RATE
    track = np.zeros((count, 2), dtype=np.float64)

    # Quiet wind and distant structural groan; stereo decorrelation is subtle.
    for channel in range(2):
        wind = band_noise(rng, count, 80, 650)
        distant = band_noise(rng, count, 28, 115)
        wind_envelope = .75 + .18 * np.sin(.83 * time + channel * .5) + .07 * np.sin(2.18 * time)
        track[:, channel] += .009 * wind * wind_envelope + .008 * distant

    # Short, dull heel impacts followed by irregular grit on broken pavement.
    footstep_times = []
    foot_time = .16
    side = -1
    while foot_time < 15.8:
        footstep_times.append(round(foot_time, 4))
        length = round(.22 * SAMPLE_RATE)
        local = np.arange(length) / SAMPLE_RATE
        body = np.sin(2 * np.pi * (74 * local - 73 * local ** 2)) * np.exp(-local / .035)
        low_texture = band_noise(rng, length, 50, 205) * np.exp(-local / .040)
        grit = band_noise(rng, length, 330, 2450) * np.exp(-local / .074)
        attack = np.minimum(local / .0025, 1.0)
        irregular = .55 + .45 * np.sin(2 * np.pi * 43 * local + rng.uniform(0, 6.28)) ** 2
        foot = (.72 * body + .34 * low_texture + .105 * grit * irregular) * attack
        foot *= .88 + .20 * rng.random()
        add_sound(track, foot, foot_time, gain=.28, pan=side * .17)
        # A lightly delayed gravel scuff follows the weight transfer.
        scuff = band_noise(rng, length, 500, 3400)
        scuff *= (1 - np.exp(-local / .012)) * np.exp(-local / .045)
        add_sound(track, scuff, foot_time + .034, gain=.035, pan=side * .20)
        side *= -1
        slowdown = 1.0 + max(0.0, foot_time - 13.8) * .45
        foot_time += (.345 + rng.uniform(-.013, .013)) * slowdown

    # Four low, broad shocks coincide with the camera and city quake envelopes.
    for quake_index, peak in enumerate(QUAKES):
        duration = min(3.0, DURATION - peak + .15)
        n = round(duration * SAMPLE_RATE)
        local = np.arange(n) / SAMPLE_RATE
        onset = 1 - np.exp(-local / .025)
        envelope = onset * np.exp(-local / (1.05 + quake_index * .05))
        low = band_noise(rng, n, 23, 130)
        sub = .45 * np.sin(2 * np.pi * 33.5 * local) + .22 * np.sin(2 * np.pi * 49.2 * local)
        tremor = (low * .75 + sub) * envelope
        gain = (.16, .19, .205, .18)[quake_index]
        add_sound(track, tremor, peak - .10, gain=gain, pan=(-.08, .10, -.05, .12)[quake_index])
        # Fracture dust and midrange crunch, kept below the foreground footsteps.
        dust = band_noise(rng, n, 240, 2400)
        dust_envelope = (1 - np.exp(-local / .06)) * np.exp(-local / .55)
        dust *= dust_envelope * (.7 + .3 * np.sin(2 * np.pi * 17 * local) ** 2)
        add_sound(track, dust, peak + .04, gain=.055, pan=.27)
        for _ in range(19):
            at = peak + rng.uniform(.08, 2.10)
            length = round(rng.uniform(.025, .085) * SAMPLE_RATE)
            tick_time = np.arange(length) / SAMPLE_RATE
            frequency = rng.uniform(230, 1250)
            stone = (.55 * np.sin(2 * np.pi * frequency * tick_time)
                     + .20 * np.sin(2 * np.pi * frequency * 1.61 * tick_time)
                     + .25 * rng.normal(size=length))
            stone *= np.minimum(tick_time / .001, 1) * np.exp(-tick_time / rng.uniform(.006, .018))
            add_sound(track, stone, at, gain=rng.uniform(.012, .036), pan=rng.uniform(-.45, .55))

    # Fade both ends; retain headroom for an editor's subsequent sound mix.
    fade = np.minimum(time / .12, 1) * np.minimum((DURATION - time) / .40, 1)
    track *= fade[:, None]
    original_peak = float(np.max(np.abs(track)))
    track *= .86 / max(original_peak, 1e-9)
    pcm = np.round(np.clip(track, -1, 1) * 32767).astype('<i2')
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output), 'wb') as stream:
        stream.setnchannels(2)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(pcm.tobytes())
    decoded = pcm.astype(np.float64) / 32768
    summary = {
        'file': str(output.resolve()), 'duration_seconds': DURATION,
        'sample_rate': SAMPLE_RATE, 'channels': 2, 'pcm_bits': 16,
        'frames': count, 'peak': float(np.max(np.abs(decoded))),
        'rms_per_channel': np.sqrt(np.mean(decoded ** 2, axis=0)).tolist(),
        'earthquake_peaks_seconds': list(QUAKES), 'footsteps': len(footstep_times),
        'footstep_times_seconds': footstep_times,
        'source': 'Original seeded mathematical synthesis; no recorded samples or music',
        'seed': SEED,
    }
    assert summary['peak'] <= .9
    with wave.open(str(output), 'rb') as stream:
        assert stream.getnframes() == count and stream.getnchannels() == 2
    report = output.with_suffix('.json')
    report.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('Seattle_FirstPerson_Earthquake_Foley.wav'))
    render(parser.parse_args().output)
