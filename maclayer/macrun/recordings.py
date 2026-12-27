"""Recordings of sound and pictures: what is in a file (MP4, QuickTime, and the sounds audio.py knows), and the pictures themselves.

What a file says about itself is read here. Its pictures are decoded by Windows' Media Foundation (win_video.py), or by an ffmpeg that is
installed. Where there is neither, a recording plays without pictures: its time passes, and programs hear about its end."""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import threading
from fractions import Fraction
from typing import BinaryIO, Iterator, List, NamedTuple, Optional, Tuple

Picture = Tuple[int, int, bytes]                           # width, height, RGBA


class Track(NamedTuple):
    number: int
    kind: str                                              # "vide", "soun", "text"...
    codec: str                                             # "avc1", "mp4a"...
    size: Tuple[float, float]                              # as it is stored
    turned: Tuple[float, ...]                              # the matrix a, b, c, d, tx, ty it is shown with
    scale: int
    length: int                                            # in 1/scale seconds
    rate: float                                            # pictures in a second
    data: int                                              # bytes


class Recording(NamedTuple):
    path: str
    scale: int
    length: int
    tracks: List[Track]

    @property
    def seconds(self) -> float:
        return self.length / self.scale if self.scale else 0.0

    def first(self, kind: str) -> Optional[Track]:
        return next((t for t in self.tracks if t.kind == kind), None)

    @property
    def size(self) -> Tuple[float, float]:
        """As it is shown: one made with the telephone upright has its sides exchanged."""
        t = self.first("vide")
        if t is None:
            return 0.0, 0.0
        (w, h), (a, b, c, d, _x, _y) = t.size, t.turned
        return abs(a * w + c * h), abs(b * w + d * h)


# ======================================================================= MP4 and QuickTime

def _boxes(f: BinaryIO, start: int, end: int) -> Iterator[Tuple[bytes, int, int]]:
    """(name, where its contents begin, where they end)"""
    at = start
    while at + 8 <= end:
        f.seek(at)
        head = f.read(16)
        if len(head) < 8:
            return
        size, name = struct.unpack(">I4s", head[:8])
        begin = at + 8
        if size == 1 and len(head) == 16:
            size, begin = struct.unpack(">Q", head[8:])[0], at + 16
        elif size == 0:
            size = end - at
        if size < begin - at:
            return
        yield name, begin, min(at + size, end)
        at += size


def _bytes(f: BinaryIO, start: int, end: int, most: int = 1 << 24) -> bytes:
    f.seek(start)
    return f.read(min(end - start, most))


def _clock(d: bytes) -> Tuple[int, int]:
    """(units in a second, length) of an mvhd or mdhd box"""
    scale, length = struct.unpack(">IQ", d[20:32]) if d[0] == 1 else struct.unpack(">II", d[12:20])
    return scale, 0 if length in (0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF) else length


def _track(f: BinaryIO, start: int, end: int) -> Optional[Track]:
    number, size, turned = 0, (0.0, 0.0), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    kind, codec, scale, length, pictures, data = "", "", 0, 0, 0, 0

    def inside(start: int, end: int) -> None:
        nonlocal number, size, turned, kind, codec, scale, length, pictures, data
        for name, a, b in _boxes(f, start, end):
            if name in (b"mdia", b"minf", b"stbl"):
                inside(a, b)
            elif name == b"tkhd":
                d = _bytes(f, a, b)
                more = 12 if d[0] == 1 else 0
                number = struct.unpack(">I", d[20 if more else 12:][:4])[0]
                m = struct.unpack(">9i", d[40 + more:76 + more])
                turned = tuple(v / 65536 for v in (m[0], m[1], m[3], m[4], m[6], m[7]))
                w, h = struct.unpack(">II", d[76 + more:84 + more])
                size = w / 65536, h / 65536
            elif name == b"mdhd":
                scale, length = _clock(_bytes(f, a, b))
            elif name == b"hdlr" and not kind:             # (QuickTime has another, about where the data is)
                kind = _bytes(f, a, b)[8:12].decode("latin-1")
            elif name == b"stsd":
                codec = _bytes(f, a, b, 16)[12:16].decode("latin-1")
            elif name == b"stts":
                d = _bytes(f, a, b)
                n = min(struct.unpack(">I", d[4:8])[0], (len(d) - 8) // 8)
                pictures = sum(struct.unpack(f">{2 * n}I", d[8:8 + 8 * n])[::2])
            elif name == b"stsz":
                d = _bytes(f, a, b)
                each, n = struct.unpack(">II", d[4:12])
                data = each * n if each else sum(struct.unpack(f">{min(n, (len(d) - 12) // 4)}I", d[12:12 + 4 * min(n, (len(d) - 12) // 4)]))
    inside(start, end)
    if not scale or not kind:
        return None
    seconds = length / scale
    return Track(number, kind, codec, size, turned, scale, length, pictures / seconds if kind == "vide" and seconds else 0.0, data)


def read_recording(path: str) -> Optional[Recording]:
    """What is in a file; None: nothing that can be played."""
    try:
        with open(path, "rb") as f:
            end = os.fstat(f.fileno()).st_size
            if f.read(12)[4:8] in (b"ftyp", b"moov", b"wide", b"mdat", b"free", b"skip", b"pnot"):
                scale, length, tracks = 0, 0, []
                for name, a, b in _boxes(f, 0, end):
                    if name != b"moov":
                        continue
                    for part, c, d in _boxes(f, a, b):
                        if part == b"mvhd":
                            scale, length = _clock(_bytes(f, c, d))
                        elif part == b"trak":
                            t = _track(f, c, d)
                            if t is not None:
                                tracks.append(t)
                longest = max((Fraction(t.length, t.scale) for t in tracks), default=Fraction(0))
                if scale and not length:
                    length = round(longest * scale)
                return Recording(path, scale, length, tracks) if scale and any(t.kind in ("vide", "soun") for t in tracks) else None
            if end > 1 << 28:
                return None
            f.seek(0)
            data = f.read()
    except (OSError, struct.error, IndexError):
        return None
    from .audio import read_sound

    try:
        sound = read_sound(data)
    except ValueError:
        return None
    rate = max(1, round(sound.rate))
    length = round(sound.seconds * rate)
    return Recording(path, rate, length, [Track(1, "soun", sound.extension, (0.0, 0.0), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), rate, length, 0.0, len(data))])


# ======================================================================= pictures

def _windows():
    if os.name != "nt":
        return None
    try:
        from . import win_video
    except (ImportError, OSError):                         # (some editions of Windows come without Media Foundation)
        return None
    return win_video


_decoder: list = []


def decoder():
    """A function (path, width, height, pictures in a second, from when) that yields (when, RGBA) of each; or None."""
    if not _decoder:
        windows, ffmpeg = _windows(), shutil.which("ffmpeg")
        asked = os.environ.get("MACLAYER_VIDEO", "")       # ("ffmpeg", "windows" or "none")
        found = None
        if windows is not None and asked in ("", "windows"):
            found = windows.pictures
        elif ffmpeg and asked in ("", "ffmpeg"):
            found = _with_ffmpeg(ffmpeg)
        elif asked != "none":
            sys.stderr.write("[maclayer] Videos are played without pictures here: there is neither Windows' Media Foundation nor ffmpeg.\n")
        _decoder.append(found)
    return _decoder[0]


def _with_ffmpeg(program: str):
    def pictures(path: str, width: int, height: int, rate: float, start: float) -> Iterator[Tuple[float, bytes]]:
        p = subprocess.Popen([program, "-v", "error", "-nostdin", "-ss", f"{start:.4f}", "-i", path, "-an", "-sn", "-vf",
                              f"fps={rate:.4f}:start_time=0,scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "rgba", "pipe:1"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             creationflags=0x08000000 if os.name == "nt" else 0)            # (without a console)
        size, n = width * height * 4, 0
        try:
            while True:
                data = p.stdout.read(size)
                if len(data) < size:
                    return
                yield start + n / rate, data
                n += 1
        finally:
            p.stdout.close()
            p.kill()
            p.wait()
    return pictures


class Pictures:
    """A recording's pictures, decoded a little ahead by a thread."""

    AHEAD = 6

    def __init__(self, recording: Recording, widest: int = 1280, most: float = 15.0):
        w, h = recording.size
        k = min(1.0, widest / max(w, h, 1.0))
        self.path, self.size = recording.path, (max(2, round(w * k / 2) * 2), max(2, round(h * k / 2) * 2))
        track = recording.first("vide")
        self.rate = min(most, track.rate) if track is not None and track.rate > 0 else most
        self.lock = threading.Condition()
        self.ready: List[Tuple[float, bytes]] = []
        self.turn, self.over, self.begun = 0, True, -1.0

    def _begin(self, start: float) -> None:
        """(with the lock)"""
        self.turn += 1
        self.ready, self.over, self.begun = [], False, start
        threading.Thread(target=self._decode, args=(self.turn, start), daemon=True).start()

    def _decode(self, turn: int, start: float) -> None:
        decode = decoder()
        source = decode(self.path, *self.size, self.rate, start) if decode is not None else iter(())
        try:
            for when, data in source:
                with self.lock:
                    while turn == self.turn and len(self.ready) >= self.AHEAD:
                        self.lock.wait()
                    if turn != self.turn:
                        return
                    self.ready.append((when, data))
                    self.lock.notify_all()
        except OSError as e:
            sys.stderr.write(f"[maclayer] {os.path.basename(self.path)} cannot be decoded: {e}\n")
        finally:
            if hasattr(source, "close"):
                source.close()
            with self.lock:
                if turn == self.turn:
                    self.over = True
                self.lock.notify_all()

    def at(self, when: float, patience: float = 0.3) -> Optional[Picture]:
        """The picture of a moment. patience: how long to wait for it; what there is until then is shown meanwhile."""
        if decoder() is None:
            return None
        with self.lock:
            first = self.ready[0][0] if self.ready else self.begun
            if self.begun < 0 or when < first - 0.001 or when > (self.ready[-1][0] if self.ready else self.begun) + 3.0 and not self.over:
                self._begin(max(0.0, when))

            def there() -> bool:
                while len(self.ready) > 1 and self.ready[1][0] <= when + 0.0005:
                    self.ready.pop(0)
                    self.lock.notify_all()
                return self.over or len(self.ready) > 1
            self.lock.wait_for(there, patience)
            return (*self.size, self.ready[0][1]) if self.ready else None

    def close(self) -> None:
        with self.lock:
            self.turn += 1
            self.ready, self.begun, self.over = [], -1.0, True
            self.lock.notify_all()


def still(recording: Recording, when: float, widest: int = 0) -> Optional[Picture]:
    """One picture out of a recording."""
    w, h = recording.size
    if not w or not h:
        return None
    pictures = Pictures(recording, widest or round(max(w, h)), 1000.0)
    try:
        return pictures.at(max(0.0, min(when, recording.seconds)), 10.0)
    finally:
        pictures.close()
