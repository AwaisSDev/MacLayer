"""The pictures of a recording from Windows' Media Foundation, which decodes what Windows itself can play."""

from __future__ import annotations

import ctypes
import uuid
from ctypes import POINTER, byref, c_int64, c_ubyte, c_uint32, c_uint64, c_void_p
from typing import Iterator, Tuple

mfplat, mfreadwrite, ole32 = ctypes.WinDLL("mfplat"), ctypes.WinDLL("mfreadwrite"), ctypes.WinDLL("ole32")      # type: ignore[attr-defined]
VERSION = 0x00020070
ALL, VIDEO = 0xFFFFFFFE, 0xFFFFFFFC                       # MF_SOURCE_READER_ALL_STREAMS, ..._FIRST_VIDEO_STREAM


class Guid(ctypes.Structure):
    _fields_ = [("bytes", c_ubyte * 16)]

    def __init__(self, text: str = "00000000-0000-0000-0000-000000000000"):
        super().__init__((c_ubyte * 16)(*uuid.UUID(text).bytes_le))


class Variant(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint16), ("no", ctypes.c_uint16 * 3), ("value", c_int64), ("more", c_int64)]


PROCESSING = Guid("0F81DA2C-B537-4672-A8B2-A681B17307A3")            # MF_SOURCE_READER_ENABLE_ADVANCED_VIDEO_PROCESSING: other sizes, too
MAJOR, MINOR = Guid("48EBA18E-F8C9-4687-BF11-0A74C9F96A8F"), Guid("F7E34C9A-42E8-4714-B74B-CB29D72C35E5")
SIZE, STRIDE = Guid("1652C33D-D6B2-4012-B834-72030849A37D"), Guid("644B4E48-1E02-4516-B0EB-C01CA9D49AC6")
IS_VIDEO, RGB32 = Guid("73646976-0000-0010-8000-00AA00389B71"), Guid("00000016-0000-0010-8000-00AA00389B71")


class Object:
    """A COM object, by the places of its methods."""

    def __init__(self):
        self.at = c_void_p()

    def call(self, place: int, *args, types=()) -> int:
        table = ctypes.cast(self.at, POINTER(POINTER(c_void_p))).contents
        f = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *types)(table[place])                                     # type: ignore[attr-defined]
        return f(self.at, *args)

    def need(self, place: int, *args, types=()) -> None:
        _good(self.call(place, *args, types=types))

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        if self.at:
            self.call(2)                                  # Release
            self.at = c_void_p()

    # IMFAttributes, which media types are, too
    def set_guid(self, key: Guid, value: Guid) -> None:
        self.need(24, byref(key), byref(value), types=(c_void_p, c_void_p))

    def set_number(self, key: Guid, value: int, long: bool = False) -> None:
        self.need(22 if long else 21, byref(key), value, types=(c_void_p, c_uint64 if long else c_uint32))

    def number(self, key: Guid, long: bool = False):
        value = c_uint64() if long else c_uint32()
        return value.value if self.call(8 if long else 7, byref(key), byref(value), types=(c_void_p, c_void_p)) >= 0 else None


def _good(result: int) -> None:
    if result < 0:
        raise OSError(f"Media Foundation says {result & 0xFFFFFFFF:#010x}")


def _asked_for(width: int, height: int) -> Object:
    kind = Object()
    _good(mfplat.MFCreateMediaType(byref(kind.at)))
    kind.set_guid(MAJOR, IS_VIDEO)
    kind.set_guid(MINOR, RGB32)
    if width:
        kind.set_number(SIZE, width << 32 | height, True)
    return kind


def pictures(path: str, width: int, height: int, rate: float, start: float) -> Iterator[Tuple[float, bytes]]:
    """(when, RGBA) of each picture that is wanted. For a thread of its own."""
    from PIL import Image

    ole32.CoInitializeEx(None, 0)
    _good(mfplat.MFStartup(VERSION, 0))
    try:
        with Object() as how, Object() as reader:
            _good(mfplat.MFCreateAttributes(byref(how.at), 1))
            how.set_number(PROCESSING, 1)
            _good(mfreadwrite.MFCreateSourceReaderFromURL(ctypes.c_wchar_p(path), how.at, byref(reader.at)))
            reader.need(4, ALL, 0, types=(c_uint32, ctypes.c_int))                       # SetStreamSelection
            reader.need(4, VIDEO, 1, types=(c_uint32, ctypes.c_int))
            with _asked_for(width, height) as small, _asked_for(0, 0) as whole:
                if reader.call(7, VIDEO, None, small.at, types=(c_uint32, c_void_p, c_void_p)) < 0:              # SetCurrentMediaType
                    reader.need(7, VIDEO, None, whole.at, types=(c_uint32, c_void_p, c_void_p))
            if start > 0:
                there = Variant(20, value=int(start * 1e7))
                reader.need(8, byref(Guid()), byref(there), types=(c_void_p, c_void_p))                          # SetCurrentPosition
            w = h = stride = 0
            wanted, last = start, None                    # (the picture of a moment is the last one that has begun by then)
            while True:
                flags, when = c_uint32(), c_int64()
                with Object() as sample:
                    reader.need(9, VIDEO, 0, None, byref(flags), byref(when), byref(sample.at),                  # ReadSample
                                types=(c_uint32, c_uint32, c_void_p, c_void_p, c_void_p, c_void_p))
                    if flags.value & 1:
                        raise OSError("it is damaged")
                    if flags.value & 0x20 or not w:                                      # what comes now has another size
                        with Object() as now:
                            reader.need(6, VIDEO, byref(now.at), types=(c_uint32, c_void_p))                     # GetCurrentMediaType
                            packed = now.number(SIZE, True) or 0
                            w, h = packed >> 32, packed & 0xFFFFFFFF
                            stride = now.number(STRIDE) or w * 4
                            stride -= 1 << 32 if stride >> 31 else 0
                    if flags.value & 2:                                                  # the end
                        if last is not None:
                            yield wanted, last
                        return
                    if not sample.at:
                        continue
                    t = when.value / 1e7
                    while last is not None and t > wanted + 0.0005:
                        yield wanted, last
                        wanted += 1 / rate
                    with Object() as buffer:
                        sample.need(41, byref(buffer.at), types=(c_void_p,))             # ConvertToContiguousBuffer
                        data, size = c_void_p(), c_uint32()
                        buffer.need(3, byref(data), None, byref(size), types=(c_void_p, c_void_p, c_void_p))     # Lock
                        try:
                            raw = ctypes.string_at(data.value, min(size.value, abs(stride) * h))
                        finally:
                            buffer.call(4)
                    if len(raw) < abs(stride) * h or not h:
                        continue
                    image = Image.frombytes("RGB", (w, h), raw, "raw", "BGRX", abs(stride), -1 if stride < 0 else 1)
                    if (w, h) != (width, height):
                        image = image.resize((width, height))
                    last = image.convert("RGBA").tobytes()
    finally:
        mfplat.MFShutdown()
        ole32.CoUninitialize()
