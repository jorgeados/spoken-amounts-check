"""One call: frames go in, partial and final text comes out. No network and no clock in here.

Silero voice activity detection (the network file that faster-whisper brings) finds the start and the end of an
utterance. The sound of the open utterance is decoded again and again, and `LocalAgreement` settles the words.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np

from .agreement import LocalAgreement, Word
from .config import RATE

CHUNK = 512  # samples of one voice decision, 32 ms
CONTEXT = 64
Decoder = Callable[[np.ndarray, str], list[Word]]  # the sound, and the text before it (or nothing)


@dataclass(frozen=True)
class Settings:
    step: float = 1.0  # seconds of new sound between two decodes
    end_silence: float = 0.5  # this much silence ends an utterance
    early: bool = True  # decode after `early_silence`, so the final text is ready when the end is certain
    early_silence: float = 0.2
    before: float = 0.4  # seconds kept before the first voice
    behind: float = 0.2  # seconds kept behind the last voice
    longest: float = 15.0  # a longer open utterance is cut before its last settled word
    start_level: float = 0.5
    end_level: float = 0.35
    context: float = 0.0  # seconds of the utterance before that the model hears again, so it knows the context
    prompt: int = 0  # give the model this many characters of the text settled before the sound


class Voice:
    """The probability of speech for each 32 ms, with the state of the network carried along."""

    def __init__(self) -> None:
        from faster_whisper.vad import get_vad_model
        self.session = get_vad_model().session
        self.h = self.c = np.zeros((1, 1, 128), dtype=np.float32)
        self.context = np.zeros(CONTEXT, dtype=np.float32)

    def __call__(self, chunk: np.ndarray) -> float:
        sound = np.concatenate([self.context, chunk]).astype(np.float32)[None, :]
        out, self.h, self.c = self.session.run(None, {"input": sound, "h": self.h, "c": self.c})
        self.context = chunk[-CONTEXT:]
        return float(np.ravel(out)[0])


MULAW = None


def decode_mulaw(data: bytes) -> np.ndarray:
    """G.711 mu-law bytes to float samples between -1 and 1."""
    global MULAW
    if MULAW is None:
        code = ~np.arange(256, dtype=np.uint8)
        size = (((code & 0x0F).astype(np.int32) << 3) + 0x84 << ((code >> 4) & 7).astype(np.int32)) - 0x84
        MULAW = (np.where(code & 0x80, -size, size) / 32768).astype(np.float32)
    return MULAW[np.frombuffer(data, dtype=np.uint8)]


class Upsampler:
    """8 kHz to 16 kHz, frame by frame: zeros between the samples, then a low-pass filter that keeps its state."""

    def __init__(self) -> None:
        from scipy.signal import firwin
        self.taps = firwin(63, 3900, fs=RATE) * 2
        self.state = np.zeros(len(self.taps) - 1)

    def __call__(self, sound: np.ndarray) -> np.ndarray:
        from scipy.signal import lfilter
        wide = np.zeros(2 * len(sound))
        wide[::2] = sound
        out, self.state = lfilter(self.taps, 1.0, wide, zi=self.state)
        return out.astype(np.float32)


class Session:
    def __init__(self, decode: Decoder, settings: Settings, voice: Callable[[np.ndarray], float] | None = None) -> None:
        self.decode, self.set, self.voice = decode, settings, voice or Voice()
        self.sound = np.zeros(0, dtype=np.float32)  # from `offset` on
        self.offset = 0  # sample number of sound[0]
        self.seen = 0  # samples that the voice detector has judged
        self.utterance = -1
        self.open = False
        self.speech_start = self.speech_end = 0.0
        self.decoded_to = 0.0
        self.agreement = LocalAgreement()
        self.ended = False

    @property
    def now(self) -> float:
        return self.seen / RATE

    def push(self, sound: np.ndarray) -> bool:
        """Take new sound. Returns True when an utterance has just ended: then call `step` before the next push."""
        self.sound = np.concatenate([self.sound, sound])
        ended = False
        while self.offset + len(self.sound) >= self.seen + CHUNK:
            start = self.seen - self.offset
            level = self.voice(self.sound[start:start + CHUNK])
            self.seen += CHUNK
            if not self.open and level >= self.set.start_level:
                self.open = True
                self.utterance += 1
                self.speech_start = self.now - CHUNK / RATE
                self._begin()
            if self.open and level >= self.set.end_level:
                self.speech_end = self.now
            if self.open and self.now - self.speech_end >= self.set.end_silence:
                ended = True
        if not self.open:
            self._drop(self.now - self.set.before - 0.1 - self.set.context)
        self.ended = ended
        return ended

    def _begin(self) -> None:
        """A new utterance: keep a little sound before it, and with `context` also the last settled words before it."""
        self.decoded_to = self.speech_start
        settled, start = self.agreement.settled, self.speech_start - self.set.before
        kept = [i for i, w in enumerate(settled) if w.start - 0.05 >= max(self.offset / RATE, start - self.set.context)]
        self.agreement.gone = kept[0] if self.set.context and kept else len(settled)
        self._drop(min(start, settled[kept[0]].start - 0.05) if self.set.context and kept else start)

    def _drop(self, before: float) -> None:
        """Forget the sound before this second."""
        cut = min(max(0, int(before * RATE) - self.offset), len(self.sound))
        self.sound = self.sound[cut:]
        self.offset += cut

    def due(self) -> bool:
        """Is it time to decode?"""
        if not self.open:
            return False
        if self.ended:
            return True
        silence = self.now - self.speech_end
        if self.set.early and silence >= self.set.early_silence:
            return self.decoded_to < self.speech_end
        return silence < self.set.early_silence and self.now - self.decoded_to >= self.set.step

    def _words(self) -> list[Word]:
        last = min(self.now, self.speech_end + self.set.behind) if self.now - self.speech_end > 0.1 else self.now
        cut = self.sound[:max(0, int(last * RATE) - self.offset)]
        self.decoded_to = last
        base = self.offset / RATE
        before = " ".join(w.text for w in self.agreement.settled[-60:] if w.end <= base + 0.1)
        prompt = before[-self.set.prompt:].partition(" ")[2] if self.set.prompt else ""
        return [Word(base + w.start, base + w.end, w.text) for w in self.decode(cut, prompt)]

    def step(self, final: bool = False) -> dict:
        """Decode, or close the utterance. Returns what a client gets to see."""
        final = final or self.ended
        decoded = True
        if final:
            if self.decoded_to >= self.speech_end:  # the last decode has heard all of the speech
                new, decoded = self.agreement.finish(), False
            else:
                new = self.agreement.finish(self._words())
        else:
            new = self.agreement.add(self._words())
        event = {"type": "final" if final else "partial", "utterance": self.utterance,
                 "new": [[round(w.start, 3), round(w.end, 3), w.text] for w in new],
                 "tail": [w.text for w in self.agreement.tail], "speech_start": round(self.speech_start, 3),
                 "speech_end": round(self.speech_end, 3), "heard_to": round(self.now, 3), "decoded": decoded}
        if final:
            self.open = self.ended = False
        elif self.now - self.offset / RATE > self.set.longest and len(self.agreement.settled) > self.agreement.gone + 1:
            self._drop(self.agreement.settled[-1].start - 0.05)
            self.agreement.trimmed()
        return event


def join(pieces: Iterable[tuple[float, float, str]]) -> list[Word]:
    """Whole words from the pieces of the model. A piece without a space in front belongs to the word before it.

    So "$47" + ",950" + ".80" is one word, and an amount is settled as a whole or not at all.
    """
    words: list[Word] = []
    for start, end, text in pieces:
        if words and not text.startswith(" "):
            words[-1] = Word(words[-1].start, end, words[-1].text + text.rstrip())
        elif text.strip():
            words.append(Word(start, end, text.strip()))
    return words


def whisper(threads: int = 8, fallback: bool = False) -> Decoder:
    """tiny.en from the local files, greedy, with the time of every word.

    One pass by default. With `fallback`, a text that repeats itself or is very unlikely is decoded again at a higher
    temperature, by the same rule as in the whole-file runs. It stops endless loops ("dot dot dot ...").
    """
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    from speechaudio.settings import TEMPERATURES
    model = WhisperModel(download_model("tiny.en", local_files_only=True), device="cpu", compute_type="float32",
                         cpu_threads=threads)
    temperature = TEMPERATURES if fallback else 0.0

    def decode(sound: np.ndarray, prompt: str = "") -> list[Word]:
        parts, _ = model.transcribe(sound, language="en", beam_size=1, best_of=1, temperature=temperature,
                                    vad_filter=False, condition_on_previous_text=False, word_timestamps=True,
                                    initial_prompt=prompt or None)
        return join((w.start, w.end, w.word) for part in parts for w in part.words or [])

    return decode
