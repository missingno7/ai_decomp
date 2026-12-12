"""Portable controls for 16-bit OMF framing and initialized coverage.

Run directly for JSON lines or use check_reader() from a project's test adapter.
These synthetic data modules require no toolchain or oracle. They do not test
fixups, symbols, library dictionaries or whole-object acceptance.
"""
import argparse
import json
import struct


def _record(kind, body):
    raw = struct.pack("<BH", kind, len(body) + 1) + body
    return raw + bytes([-sum(raw) % 256])


def cases(*, allow_omitted=False):
    """Yield name, module bytes, and initialized runs (offset, bytes) or None for rejection."""
    header = _record(0x80, b"\x04DEMO")
    names = _record(0x96, b"\x05_DATA\x04DATA")
    segment = _record(0x98, bytes.fromhex("28 04 00 01 02 00"))  # USE16, four bytes
    end = _record(0x8A, b"\0")
    prefix = header + names + segment

    def data(offset, value):
        return _record(0xA0, struct.pack("<BH", 1, offset) + value)

    payload = b"A\0\0B"
    runs = [(0, payload)]
    full = prefix + data(0, payload) + end
    yield "explicit-zero", full, runs
    yield "adjacent", prefix + data(0, payload[:2]) + data(2, payload[2:]) + end, runs
    yield "hole", prefix + data(0, b"A") + data(3, b"B") + end, [(0, b"A"), (3, b"B")]
    yield "overlap", prefix + data(0, payload) + data(3, b"C") + end, None
    yield "past-segment", prefix + data(3, b"BC") + end, None
    yield "truncated", full[:-1], None

    # A legitimate zero sum and an unchecked record with the same checksum byte.
    zero = bytes.fromhex("A0 05 00 01 00 00 5A 00")
    yield "computed-zero", prefix + zero + end, [(0, b"Z")]
    unchecked = data(0, payload)[:-1] + b"\0"
    yield "omitted", prefix + unchecked + end, runs if allow_omitted else None
    yield "bad-nonzero", prefix + unchecked[:-1] + b"\x01" + end, None


def check_reader(read_runs, *, allow_omitted=False):
    """Return failures. Adapt the local reader to return maximal initialized runs
    in segment 1, in order, or None on a documented format rejection. Let crashes
    propagate. Choose checksum policy from independent producer evidence.
    """
    failures = []
    for name, raw, expected in cases(allow_omitted=allow_omitted):
        actual = read_runs(raw)
        if actual != expected:
            failures.append(f"{name}: expected {expected!r}, got {actual!r}")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-omitted", action="store_true", help="permit omitted zero checksums")
    args = parser.parse_args()
    for name, raw, runs in cases(allow_omitted=args.allow_omitted):
        print(json.dumps({"case": name, "omf_hex": raw.hex(),
                          "runs": None if runs is None else [[i, data.hex()] for i, data in runs]}))
