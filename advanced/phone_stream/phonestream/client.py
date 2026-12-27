"""Sends recordings to the server in frames of 20 ms and keeps everything that comes back."""

import asyncio
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from speechaudio import data, settings, transcribe

from . import audio, server, session
from .config import FRAME_SECONDS, PHONE_RATE, RATE, RUNS, split

SILENCE = 1.5  # seconds of an open line behind the recording, so the server can find the end of the last utterance


def mulaw_payload(path: Path) -> bytes:
    """The samples of a mu-law WAV file, without the header."""
    raw = path.read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
    place = 12
    while raw[place:place + 4] != b"data":
        place += 8 + int.from_bytes(raw[place + 4:place + 8], "little") + (raw[place + 4] & 1)
    size = int.from_bytes(raw[place + 4:place + 8], "little")
    return raw[place + 8:place + 8 + size]


def frames(recording, condition: str, everyone) -> tuple[str, list[bytes]]:
    sound = audio.make(recording, condition, everyone, settings.AUDIO)
    if condition.startswith("phone"):
        raw = mulaw_payload(RUNS / "audio" / condition / f"{recording.id}.wav") + b"\xff" * int(SILENCE * PHONE_RATE)
        size, encoding, fill = int(PHONE_RATE * FRAME_SECONDS), "mulaw", b"\xff"
    else:
        samples = np.concatenate([sound, np.zeros(int(SILENCE * RATE), dtype=np.float32)])
        raw = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
        size, encoding, fill = int(RATE * FRAME_SECONDS) * 2, "pcm16", b"\0"
    raw += fill * (-len(raw) % size)
    return encoding, [raw[i:i + size] for i in range(0, len(raw), size)]


async def send(url: str, encoding: str, parts: list[bytes], start: dict) -> tuple[list[dict], dict]:
    from websockets.asyncio.client import connect
    events: list[dict] = []
    async with connect(url, max_queue=None) as socket:
        await socket.send(json.dumps({"event": "start", "encoding": encoding, **start}))
        began = time.perf_counter()

        async def out() -> None:
            for number, part in enumerate(parts, 1):
                if start["pace"] == "real":
                    await asyncio.sleep(max(0.0, began + number * FRAME_SECONDS - time.perf_counter()))
                await socket.send(part)
            await socket.send(json.dumps({"event": "stop"}))

        sender = asyncio.create_task(out())
        async for message in socket:
            event = json.loads(message)
            event["at_client"] = round(time.perf_counter() - began, 4)
            events.append(event)
            if event["type"] == "done":
                break
        await sender
    return events[:-1], events[-1]


def pick(recordings: list, limit: int | None) -> list:
    """The first recordings in the order of a hash, so the choice does not follow the content."""
    ordered = sorted(recordings, key=lambda r: int(audio.generator(r.id, "order").integers(2 ** 62)))
    return ordered[:limit]


async def _run(options) -> None:
    everyone = data.recordings()
    chosen = pick([r for r in everyone if split(r.speaker) == options.split
                   and (not options.only or r.id in options.only)], options.limit)
    log = RUNS / "stream" / f"{options.name}.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    done = transcribe.finished(log)
    decode = session.whisper(fallback=options.fallback)
    decode(np.zeros(RATE, dtype=np.float32))  # warm up
    listening = await server.serve(decode)
    url = f"ws://127.0.0.1:{listening.sockets[0].getsockname()[1]}"
    start = {"pace": options.pace, "step": options.step, "end_silence": options.end_silence, "early": not options.no_early,
             "prompt": options.prompt, "context": options.context, "fallback": options.fallback}
    for number, recording in enumerate(chosen, 1):
        if recording.id in done:
            continue
        encoding, parts = frames(recording, options.condition, everyone)
        begin = time.perf_counter()
        row = {"id": recording.id, "status": "ok", "model": "Systran/faster-whisper-tiny.en", "condition": options.condition,
               **start, "encoding": encoding, "audio_seconds": recording.seconds,
               "stream_seconds": round(len(parts) * FRAME_SECONDS, 2),
               "load_average": round(os.getloadavg()[0], 1), "at": datetime.now(UTC).isoformat(timespec="seconds")}
        try:
            events, work = await send(url, encoding, parts, start)
            words = [w[2] for e in events for w in e["new"]]
            row |= {"text": " ".join(words), "wall_seconds": round(time.perf_counter() - begin, 2), "work": work,
                    "events": events}
        except Exception as error:  # logged, and the run goes on
            row |= {"status": "error", "error": f"{type(error).__name__}: {error}"[:500]}
        with log.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(options.name, f"{number}/{len(chosen)}", recording.id, row["status"], row.get("wall_seconds"), flush=True)
    listening.close()


def run(options) -> None:
    asyncio.run(_run(options))
