import shutil
import wave

import numpy as np
import pytest
from phonestream import audio, client
from phonestream.config import RATE, split
from phonestream.session import Upsampler, decode_mulaw


def tone(hertz: float, seconds: float = 2.0) -> np.ndarray:
    return (0.3 * np.sin(2 * np.pi * hertz * np.arange(int(RATE * seconds)) / RATE)).astype(np.float32)


@pytest.mark.parametrize("level", [20, 0])
def test_the_mix_has_the_asked_signal_to_noise_ratio(level):
    sound = np.concatenate([tone(440), np.zeros(RATE * 3, dtype=np.float32)])  # the pause must not count
    noise = audio.pink(len(sound), np.random.default_rng(1))
    noisy = audio.mix(sound, noise, level)
    scale = np.dot(noisy, sound) / np.dot(sound, sound)  # the mix may be made quieter
    added = noisy / scale - sound
    found = 20 * np.log10(audio.speech_level(sound) / np.sqrt((added ** 2).mean()))
    assert found == pytest.approx(level, abs=0.3)
    assert np.abs(noisy).max() <= 1


def test_pink_noise_loses_three_decibels_per_octave():
    power = np.abs(np.fft.rfft(audio.pink(RATE * 60, np.random.default_rng(2)))) ** 2
    f = np.fft.rfftfreq(RATE * 60, 1 / RATE)
    low, high = (power[(f >= a) & (f < b)].mean() for a, b in ((500, 600), (1000, 1200)))
    assert 10 * np.log10(low / high) == pytest.approx(3, abs=0.3)


def test_the_noise_of_a_recording_is_always_the_same():
    a, b, c = (audio.generator(i, "pink").standard_normal(5) for i in ("x", "x", "y"))
    assert (a == b).all() and (a != c).any()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is missing")
def test_the_phone_copy_is_mulaw_8_khz_and_loses_the_high_tones(tmp_path):
    target = tmp_path / "x.wav"
    audio.write_phone(tone(1000), target)
    raw = target.read_bytes()
    assert int.from_bytes(raw[20:22], "little") == 7  # the WAV number of G.711 mu-law
    assert int.from_bytes(raw[24:28], "little") == 8000
    with pytest.raises(wave.Error):
        wave.open(str(target))  # Python's reader knows only plain samples
    kept = np.sqrt((audio.load(target) ** 2).mean())
    audio.write_phone(tone(6000), target)
    assert np.sqrt((audio.load(target) ** 2).mean()) < kept / 30


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is missing")
def test_our_mulaw_reader_and_upsampler_agree_with_ffmpeg(tmp_path):
    target = tmp_path / "x.wav"
    audio.write_phone(tone(700), target)
    up = Upsampler()
    data = client.mulaw_payload(target)
    ours = np.concatenate([up(decode_mulaw(data[i:i + 160])) for i in range(0, len(data), 160)])
    theirs = audio.load(target)
    middle = slice(4000, 20000)
    best = max(np.corrcoef(ours[middle], np.roll(theirs, d)[middle])[0, 1] for d in range(60))
    assert best > 0.999
    assert np.sqrt((ours[middle] ** 2).mean()) == pytest.approx(np.sqrt((theirs[middle] ** 2).mean()), rel=0.02)


def test_the_split_of_the_speakers_is_fixed():
    assert {split(s) for s in map(str, range(200))} == {"train", "dev", "test"}
    assert split("x") == split("x")
