"""Writes small asset catalogs (Assets.car) for the tests: pictures of one colour, and colours."""

import struct

ELEMENT, PART, SCALE, IDENTIFIER = 1, 2, 12, 17
KEYS = (ELEMENT, PART, SCALE, IDENTIFIER)


def _rendition(width: int, height: int, kind: bytes, layout: int, payload: bytes, scale: int = 100) -> bytes:
    head = b"ISTC" + struct.pack("<5I", 1, 0, width, height, scale) + kind + struct.pack("<3I", 1, 0, layout)
    return head[:40].ljust(168, b"\0") + struct.pack("<4I", 0, 1, 0, len(payload)) + payload


def _picture(width: int, height: int, color) -> bytes:
    r, g, b = color
    pixels = bytes((b, g, r, 255)) * (width * height)
    return _rendition(width, height, b"BGRA", 12, b"MLEC" + struct.pack("<III", 0, 0, len(pixels)) + pixels)


def _color(color) -> bytes:
    return _rendition(0, 0, b"\0\0\0\0", 1009, b"RLOC" + struct.pack("<III4d", 1, 1, 4, *color, 1.0))


def catalog(pictures: dict, colors: dict) -> bytes:
    """pictures: name -> (width, height, (r, g, b) up to 255); colors: name -> (r, g, b) up to 1"""
    blocks, names = [b""], {}

    def block(data: bytes) -> int:
        blocks.append(data)
        return len(blocks) - 1

    def tree(name: str, pairs) -> None:
        leaf = struct.pack(">HHII", 1, len(pairs), 0, 0) + b"".join(struct.pack(">II", block(v), block(k)) for k, v in pairs)
        names[name] = block(b"tree" + struct.pack(">IIIIB", 1, block(leaf), 4096, len(pairs), 0))
    made = [(n, _picture(*p), 1) for n, p in pictures.items()] + [(n, _color(c), 218) for n, c in colors.items()]
    names["CARHEADER"] = block(b"RATC" + struct.pack("<4I", 800, 17, 0, len(made)) + bytes(416))
    names["KEYFORMAT"] = block(b"tmfk" + struct.pack(f"<2I{len(KEYS)}I", 0, len(KEYS), *KEYS))
    tree("FACETKEYS", [(n.encode(), struct.pack("<3H6H", 0, 0, 3, ELEMENT, 85, PART, part, IDENTIFIER, i))
                       for i, (n, _data, part) in enumerate(made, 1)])
    tree("RENDITIONS", [(struct.pack("<4H", 85, part, 1, i), data) for i, (_n, data, part) in enumerate(made, 1)])
    body, places = bytearray(512), []
    for b in blocks:
        places.append((len(body) if b else 0, len(b)))
        body += b
    table = struct.pack(">I", len(blocks)) + b"".join(struct.pack(">II", *p) for p in places) + struct.pack(">I", 0)
    said = struct.pack(">I", len(names)) + b"".join(struct.pack(">IB", i, len(n)) + n.encode() for n, i in names.items())
    head = b"BOMStore" + struct.pack(">6I", 1, len(blocks) - 1, len(body), len(table), len(body) + len(table), len(said))
    body[:len(head)] = head
    return bytes(body) + table + said
