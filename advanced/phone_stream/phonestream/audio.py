"""Phone copies (ffmpeg, 8 kHz, G.711 mu-law) and noise that is made here, with a fixed seed for each recording."""

import hashlib
import subprocess
from pathlib import Path

import numpy as np

from .config import CONDITIONS, PHONE_RATE, RATE, RUNS, SEED, TALKERS

BAND = "highpass=f=300,lowpass=f=3400"  # the voice band of the phone network


def load(path: Path) -> np.ndarray:
    from speechaudio.transcribe import decode_wav
    return decode_wav(path)


def phone_command(target: Path) -> list[str]:
    """Reads 16 kHz float samples from standard input, writes one mu-law WAV file."""
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-",
            "-af", BAND, "-ar", str(PHONE_RATE), "-ac", "1", "-c:a", "pcm_mulaw", str(target)]


def write_phone(sound: np.ndarray, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.stem + ".part.wav")
    subprocess.run(phone_command(part), input=sound.astype("<f4").tobytes(), check=True)
    part.replace(target)


def speech_level(sound: np.ndarray) -> float:
    """The root mean square of the parts with speech: 20 ms frames within 30 dB of the loud frames (95th percentile).

    Pauses do not count, so a recording with long pauses does not get weaker noise than the others.
    """
    frame = RATE // 50
    power = (sound[:len(sound) // frame * frame].reshape(-1, frame).astype(np.float64) ** 2).mean(axis=1)
    return float(np.sqrt(power[power >= np.percentile(power, 95) / 1000].mean()))


def generator(*names: str) -> np.random.Generator:
    """The same noise for one recording at every level, so the levels can be compared in pairs."""
    text = "|".join((str(SEED), *names))
    return np.random.default_rng(int.from_bytes(hashlib.sha256(text.encode()).digest()[:8]))


def pink(length: int, rng: np.random.Generator) -> np.ndarray:
    """Noise whose power falls with 1/frequency, between 20 Hz and 8 kHz."""
    spectrum = np.fft.rfft(rng.standard_normal(length))
    frequency = np.fft.rfftfreq(length, 1 / RATE)
    scale = np.zeros_like(frequency)
    scale[frequency >= 20] = 1 / np.sqrt(frequency[frequency >= 20])
    noise = np.fft.irfft(spectrum * scale, length)
    return noise / np.sqrt((noise ** 2).mean())


def babble(length: int, voices: list[np.ndarray], rng: np.random.Generator) -> np.ndarray:
    """Several voices at the same level, each from a random start, repeated when it is too short."""
    total = np.zeros(length)
    for voice in voices:
        total += np.resize(np.roll(voice, -int(rng.integers(len(voice)))), length) / speech_level(voice)
    return total / np.sqrt((total ** 2).mean())


def mix(sound: np.ndarray, noise: np.ndarray, level: float) -> np.ndarray:
    """Add noise at a signal-to-noise ratio in dB. The mix is made quieter when it would clip; the ratio stays."""
    noisy = sound + noise * speech_level(sound) / 10 ** (level / 20)
    peak = np.abs(noisy).max()
    return (noisy / peak * 0.99 if peak > 0.99 else noisy).astype(np.float32)


def make(recording, condition: str, everyone, folder: Path) -> np.ndarray:
    """The sound of one recording in one condition, at 16 kHz. Phone copies are kept as files."""
    noise, level, phone = CONDITIONS[condition]
    target = RUNS / "audio" / condition / f"{recording.id}.wav"
    if phone and target.exists():
        return load(target)
    sound = load(folder / recording.file)
    if noise:
        rng = generator(recording.id, noise)
        if noise == "pink":
            added = pink(len(sound), rng)
        else:
            others = [r for r in everyone if r.speaker != recording.speaker]
            speakers = sorted({r.speaker for r in others})
            chosen = rng.choice(speakers, TALKERS, replace=False)
            voices = [[r for r in others if r.speaker == s] for s in chosen]
            added = babble(len(sound), [load(folder / v[int(rng.integers(len(v)))].file) for v in voices], rng)
        sound = mix(sound, added, level)
    if phone:
        write_phone(sound, target)
        return load(target)
    return sound
