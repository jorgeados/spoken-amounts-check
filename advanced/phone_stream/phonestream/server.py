"""A local WebSocket server for calls, in the style of the media streams of phone services.

Messages from the client: {"event": "start", "encoding": "mulaw" | "pcm16", "pace": "real" | "virtual", ...}, then one
binary message for each 20 ms of sound, then {"event": "stop"}. The server answers with partial and final text; `t` is the
second of the call at which the text left the transcriber.

Time. With the pace "real" the client sends each frame at its true moment, and `t` comes from the clock. With "virtual"
the client sends as fast as it can, and the server keeps the time: frame k arrives at (k+1) x 20 ms, every piece of work
moves the clock forward by its measured seconds, and work that starts at `t` hears only the frames that have arrived by
`t`. So a slow decode delays the text in both ways, and a recording does not have to be played for a minute.
"""

import asyncio
import json
import time
from dataclasses import fields

import numpy as np

from .config import FRAME_SECONDS
from .session import Decoder, Session, Settings, Upsampler, decode_mulaw


def reader(encoding: str):
    if encoding == "mulaw":
        up = Upsampler()
        return lambda data: up(decode_mulaw(data))
    if encoding == "pcm16":
        return lambda data: np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    raise ValueError(f"unknown encoding: {encoding}")


async def call(socket, decode: Decoder) -> None:
    start = json.loads(await socket.recv())
    options = {f.name: start[f.name] for f in fields(Settings) if f.name in start}
    session = Session(decode, Settings(**options))
    read = reader(start["encoding"])
    work = {"decodes": 0, "decode_seconds": 0.0, "voice_seconds": 0.0, "frames": 0}
    if start["pace"] == "virtual":
        await _virtual(socket, session, read, work)
    else:
        await _real(socket, session, read, work)
    await socket.send(json.dumps({"type": "done", **{k: round(v, 4) for k, v in work.items()}}))


def _step(session: Session, work: dict, final: bool = False) -> tuple[dict, float]:
    begin = time.perf_counter()
    event = session.step(final)
    seconds = time.perf_counter() - begin
    work["decodes"] += event["decoded"]
    work["decode_seconds"] += seconds
    return event, seconds


def _push(session: Session, read, data: bytes, work: dict) -> tuple[bool, float]:
    begin = time.perf_counter()
    ended = session.push(read(data))
    seconds = time.perf_counter() - begin
    work["voice_seconds"] += seconds
    work["frames"] += 1
    return ended, seconds


async def _virtual(socket, session: Session, read, work: dict) -> None:
    clock = 0.0
    async for data in socket:
        if isinstance(data, str):
            break
        ended, seconds = _push(session, read, data, work)
        clock = max(clock, work["frames"] * FRAME_SECONDS) + seconds
        waiting = (work["frames"] + 1) * FRAME_SECONDS <= clock  # the next frame is here already: hear it first
        if ended or (not waiting and session.due()):
            event, seconds = _step(session, work)
            clock += seconds
            await socket.send(json.dumps({**event, "t": round(clock, 4)}))
    if session.open:
        event, seconds = _step(session, work, final=True)
        await socket.send(json.dumps({**event, "t": round(clock + seconds, 4)}))


async def _real(socket, session: Session, read, work: dict) -> None:
    frames: asyncio.Queue = asyncio.Queue()
    began = float("inf")
    count = 0

    async def receive() -> None:
        nonlocal began, count
        async for data in socket:
            if isinstance(data, str):
                break
            count += 1
            # Frame n is complete n x 20 ms after the start. A frame can be late but never early, so the smallest value is
            # the best estimate of the start. With the first frame alone, one late first frame would hide a delay.
            began = min(began, time.perf_counter() - count * FRAME_SECONDS)
            frames.put_nowait(data)
        frames.put_nowait(None)

    receiver = asyncio.create_task(receive())
    more = True
    while more:
        data = await frames.get()
        ended = False
        while True:
            if data is None:
                more = False
                break
            ended, _ = _push(session, read, data, work)
            if ended or frames.empty():
                break
            data = frames.get_nowait()
        if session.open and (ended or not more or session.due()):
            event, _ = await asyncio.to_thread(_step, session, work, not more)
            await socket.send(json.dumps({**event, "t": round(time.perf_counter() - began, 4)}))
    await receiver


async def serve(decode: Decoder, port: int = 0):
    """Listens on this computer only. Port 0 takes a free port."""
    from websockets.asyncio.server import serve as listen
    return await listen(lambda socket: call(socket, decode), "127.0.0.1", port, max_queue=None)
