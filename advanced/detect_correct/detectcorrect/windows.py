"""Cut a recording into windows of less than 30 seconds, at the quietest place, without looking at any text."""

import numpy as np

RATE = 16000
LONGEST, SHORTEST, FRAME = 29.0, 18.0, 0.2  # seconds


def cuts(sound: np.ndarray) -> list[tuple[int, int]]:
    result, start = [], 0
    frame = int(FRAME * RATE)
    while len(sound) - start > LONGEST * RATE:
        low, high = start + int(SHORTEST * RATE), start + int(LONGEST * RATE)
        power = np.convolve(np.square(sound[low:high], dtype=np.float64), np.ones(frame), mode="valid")
        cut = low + int(power.argmin()) + frame // 2
        result.append((start, cut))
        start = cut
    return [*result, (start, len(sound))]
