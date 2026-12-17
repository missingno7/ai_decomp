"""Strict reader for OMF objects and libraries (16 and 32 bit): Watcom, TASM and Phar Lap "Easy OMF-386" modules.

A record or field that the reader does not know is an error. Nothing is skipped in silence, because a caller that forgets to
look would accept less than it thinks. Comments and line numbers have no effect on code: comments and line numbers
are kept.

TASM 2.0 /op uses location 5 for a 32-bit offset. That dialect is recognized from evidence in the module, never from the
values. In every other module location 5 is a 16-bit offset.

Refused although valid: location 6, CodeView type data that patches itself, and iterated data in Easy OMF assembler modules.
For 16-bit Microsoft objects with CodeView or NEAR/FAR communal data see the registry entry omf-16bit-msc.

    python -m matchkit.formats.omf FILE.OBJ            JSON summary of each module
    python -m matchkit.formats.omf FILE.LIB --list     module names and public names

From mdk_recon@f365f89:tools/omf.py, which grew from kegg_recon, rayman_recon and cyberstorm_recon. Changed here: unknown
records, dangling indices, bytes outside a segment, bytes written twice and fixups without data are errors, and a segment
that is defined after a COMDAT keeps its number. There it got the number of its neighbour.
"""
from __future__ import annotations

import json
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

LOC_NAMES = {0: "lobyte", 1: "off16", 2: "base16", 3: "ptr16:16", 4: "hibyte", 5: "off16l",
             9: "off32", 11: "ptr16:32", 13: "off32l"}
LOC_SIZE = {0: 1, 1: 2, 2: 2, 3: 4, 4: 1, 5: 2, 9: 4, 11: 6, 13: 4}


@dataclass
class Segment:
    name: str
    cls: str
    align: int
    combine: int
    size: int
    use32: bool
    frame: object = None  # AT segment frame number (absolute segment), else None
    data: bytearray = field(default_factory=bytearray)
    covered: bytearray = field(default_factory=bytearray)


@dataclass
class Fixup:
    seg: int            # 1-based segment index
    off: int            # offset within segment of the fixed-up field
    loc: int            # location type
    self_rel: bool
    frame: tuple        # (method, datum)
    target: tuple       # (method, datum)  method 0=seg,1=grp,2=ext,(|4 = no disp)
    disp: int

    dialect: str = "intel"  # raw loc is retained; interpretation is module-scoped

    def kind(self):
        if self.loc == 5 and self.dialect == "borland-pharlap32":
            return "off32-pharlap"
        return LOC_NAMES.get(self.loc, f"loc{self.loc}")

    def size(self):
        if self.loc == 5 and self.dialect == "borland-pharlap32":
            return 4
        return LOC_SIZE.get(self.loc, 0)


class Module:
    def __init__(self):
        self.name = None
        self.lnames = [None]
        self.segments: list = [None]
        self.groups = [None]
        self.externs = [None]          # 1-based; entries are names
        self.publics = []              # (name, seg, off, local)
        self.comdefs = []
        self.lines = []                # (seg, off, line)
        self.fixups: list = []
        self.chunks: list = []         # (seg index, offset, length) per LEDATA/LIDATA, in record order
        self.comments = []
        self.dialect = "intel"
        self.easy = False
        self.records = 0
        self.comdat_index = {}
        self.defined = [None]          # segment number in the records -> position in segments, which also holds COMDATs
        self.weak = {}                 # weak extern index -> default extern index (WKEXT)

    def _detect_dialect(self, comments, fixup_records):
        # PROVEN by asm_id/fixup_probe: TASM 2.0 /op emits LOC=5 in
        # FIXUPP (9C), unlike its default LOC=1 in FIXUPP32 (9D).
        # Translator and extension comments alone occur in BOTH modes.
        # Do not infer this from field values, target addresses, or matching.
        translators = [b[2:] for b in comments if b[:2] == b"\x00\x00"]
        loc5 = [(f, typ) for f, typ in zip(self.fixups, fixup_records) if f.loc == 5]
        if not any(t.startswith(b"Turbo Assembler") for t in translators) or not loc5:
            return
        if (translators != [b"Turbo Assembler  Version 2.0"] or self.easy
                or b"\x40\xa1" not in comments
                or any(typ != 0x9C or not self.segments[f.seg].use32 for f, typ in loc5)):
            raise ValueError("unrecognized TASM 2.0 location-5 dialect (refusing width guess)")
        self.dialect = "borland-pharlap32"
        for f in self.fixups:
            f.dialect = self.dialect

    def target_name(self, f: Fixup):
        m, d = f.target
        m &= 3
        if m == 0:
            return "seg:" + self.segments[d].name
        if m == 1:
            return "grp:" + self.groups[d][0]
        if m == 2:
            return self.externs[d]
        return f"frame{d}"

    def summary(self):
        return {
            "name": self.name,
            "segments": [{"i": i, "name": s.name, "class": s.cls, "align": s.align, "size": s.size,
                          "use32": s.use32} for i, s in enumerate(self.segments) if s],
            "groups": [g for g in self.groups if g],
            "externs": [e for e in self.externs if e],
            "publics": [{"name": n, "seg": self.segments[s].name if s else None, "off": o,
                         **({"local": True} if loc else {})} for n, s, o, loc in self.publics],
            "comdefs": self.comdefs,
            "fixups": len(self.fixups),
            **({"dialect": self.dialect} if self.dialect != "intel" else {}),
        }


class _R:
    def __init__(self, b, is32):
        self.b, self.p, self.is32 = b, 0, is32

    def u8(self):
        v = self.b[self.p]; self.p += 1; return v

    def u16(self):
        v = struct.unpack_from("<H", self.b, self.p)[0]; self.p += 2; return v

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.p)[0]; self.p += 4; return v

    def off(self):
        return self.u32() if self.is32 else self.u16()

    def idx(self):
        v = self.u8()
        if v & 0x80:
            v = ((v & 0x7F) << 8) | self.u8()
        return v

    def name(self):
        n = self.u8(); s = self.b[self.p:self.p + n].decode("latin-1"); self.p += n; return s

    def more(self):
        return self.p < len(self.b)


def _expand_lidata(r: _R):
    rep = r.off()
    blocks = r.u16()
    if blocks == 0:
        n = r.u8(); content = r.b[r.p:r.p + n]; r.p += n
        return bytes(content) * rep
    out = b"".join(_expand_lidata(r) for _ in range(blocks))
    return out * rep


def _segment(m, index):
    """Position in m.segments. COMDATs stand there too, but have no number in the records."""
    if not 0 < index < len(m.defined):
        raise ValueError(f"unknown segment {index}")
    return m.defined[index]


def _clen(r: _R):
    v = r.u8()
    if v <= 0x80:
        return v
    if v == 0x81:
        return r.u16()
    if v == 0x84:
        return r.u16() | (r.u8() << 16)
    if v == 0x88:
        return r.u32()
    raise ValueError(f"bad COMDEF length prefix {v:#x}")


def parse_module(data: bytes, pos: int = 0):
    """Parse one module starting at pos; returns (Module, end_pos). Everything malformed is a ValueError."""
    try:
        return _parse_module(data, pos)
    except (IndexError, TypeError, struct.error) as error:
        raise ValueError(f"malformed OMF module at {pos:#x}: {error}") from error


def _parse_module(data, pos):
    m = Module()
    dialect_comments, fixup_records = [], []
    last = None  # (seg_index, offset) of last LEDATA/LIDATA
    threads = {("T", i): None for i in range(4)}
    threads.update({("F", i): None for i in range(4)})
    while pos < len(data):
        if pos + 3 > len(data):
            raise ValueError("truncated OMF record")
        typ = data[pos]
        ln = struct.unpack_from("<H", data, pos + 1)[0]
        if not ln or pos + 3 + ln > len(data):
            raise ValueError("truncated OMF record")
        if data[pos + ln + 2] and sum(data[pos:pos + 3 + ln]) & 255:
            raise ValueError(f"bad OMF checksum at {pos:#x}")
        body = data[pos + 3:pos + 3 + ln - 1]
        pos += 3 + ln
        m.records += 1
        r = _R(body, bool(typ & 1) or m.easy)
        if typ in (0x80, 0x82):
            m.name = r.name()
        elif typ == 0x88:
            dialect_comments.append(body)
            m.comments.append(body[:2].hex() + ":" + body[2:].decode("latin-1", "replace"))
            if body[1:2] == b"\xaa":
                m.easy = True
            if body[1:2] in (b"\xa8", b"\xa9"):   # WKEXT/LZEXT: weak/lazy extern -> default
                rr = _R(body[2:], False)
                while rr.more():
                    w = rr.idx()
                    m.weak[w] = rr.idx()
        elif typ in (0x96, 0xCA):
            while r.more():
                m.lnames.append(r.name())
        elif typ in (0x98, 0x99):
            acbp = r.u8()
            align, comb, big, use32 = acbp >> 5, (acbp >> 2) & 7, (acbp >> 1) & 1, acbp & 1
            at_frame = None
            if align == 0:
                at_frame = r.u16(); r.u8()
            size = r.off()
            if big:
                size = 0x100000000 if r.is32 else 0x10000
            nm, cl = r.idx(), r.idx(); r.idx()
            if m.easy:
                use32 = 1
            alloc = size if size < (1 << 24) else 0
            m.segments.append(Segment(m.lnames[nm], m.lnames[cl], align, comb, size, bool(use32), at_frame,
                                      bytearray(alloc), bytearray(alloc)))
            m.defined.append(len(m.segments) - 1)
        elif typ == 0x9A:
            nm = m.lnames[r.idx()]
            members = []
            while r.more():
                r.u8(); members.append(m.segments[_segment(m, r.idx())].name)
            m.groups.append((nm, members))
        elif typ in (0x8C, 0xB4, 0xB5):
            while r.more():
                m.externs.append(r.name()); r.idx()
        elif typ in (0xB0, 0xB8):
            while r.more():
                n = r.name(); r.idx(); dt = r.u8()
                if dt == 0x61:
                    cnt = _clen(r); sz = _clen(r) * cnt
                else:
                    sz = _clen(r)
                m.externs.append(n); m.comdefs.append({"name": n, "type": dt, "size": sz})
        elif typ in (0x90, 0x91, 0xB6, 0xB7):
            gi, si = r.idx(), r.idx()
            if si == 0:
                r.u16()
            else:
                si = _segment(m, si)
            while r.more():
                n = r.name(); o = r.off(); r.idx()
                m.publics.append((n, si, o, typ in (0xB6, 0xB7)))
        elif typ == 0xBC:  # CEXTDEF: externs named through LNAMES
            while r.more():
                m.externs.append(m.lnames[r.idx()]); r.idx()
        elif typ in (0xC2, 0xC3):  # COMDAT: each COMDAT becomes its own pseudo-segment
            flags, attrs, align = r.u8(), r.u8(), r.u8()
            off = r.off(); r.idx()  # enumerated data offset, type index
            base_si = 0
            if attrs & 0x0F == 0:
                r.idx(); base_si = r.idx()
                if base_si == 0:
                    r.u16()
                else:
                    base_si = _segment(m, base_si)
            nm = m.lnames[r.idx()]
            chunk = body[r.p:]
            if flags & 1 and nm in m.comdat_index:  # continuation
                si = m.comdat_index[nm]
            else:
                if base_si:
                    cls = m.segments[base_si].cls
                else:
                    cls = {1: "CODE", 3: "CODE", 2: "FAR_DATA", 4: "DATA"}.get(attrs & 0x0F, "?")
                seg = Segment(nm, cls, align, 0, 0, True, None, bytearray(), bytearray())
                seg.comdat = {"flags": flags, "attrs": attrs, "base": m.segments[base_si].name if base_si else None,
                              "local": bool(flags & 4)}
                m.segments.append(seg)
                si = len(m.segments) - 1
                m.comdat_index[nm] = si
                m.publics.append((nm, si, 0, bool(flags & 4)))
            seg = m.segments[si]
            need = off + len(chunk)
            if len(seg.data) < need:
                seg.data.extend(b"\0" * (need - len(seg.data)))
                seg.covered.extend(b"\0" * (need - len(seg.covered)))
                seg.size = need
            if any(seg.covered[off:need]):
                raise ValueError(f"data written twice in {nm}")
            seg.data[off:need] = chunk
            seg.covered[off:need] = b"\x01" * len(chunk)
            m.chunks.append((si, off, len(chunk)))
            last = (si, off)
        elif typ in (0xA0, 0xA1):
            si = r.idx(); off = r.off(); chunk = body[r.p:]
            si = _segment(m, si)
            seg = m.segments[si]
            if off + len(chunk) > len(seg.data):
                raise ValueError(f"data outside segment {seg.name}")
            if any(seg.covered[off:off + len(chunk)]):
                raise ValueError(f"data written twice in segment {seg.name}")
            seg.data[off:off + len(chunk)] = chunk
            seg.covered[off:off + len(chunk)] = b"\x01" * len(chunk)
            m.chunks.append((si, off, len(chunk)))
            last = (si, off)
        elif typ in (0xA2, 0xA3):
            si = r.idx(); off = r.off()
            chunk = b""
            while r.more():
                chunk += _expand_lidata(r)
            si = _segment(m, si)
            seg = m.segments[si]
            if off + len(chunk) > len(seg.data):
                raise ValueError(f"data outside segment {seg.name}")
            if any(seg.covered[off:off + len(chunk)]):
                raise ValueError(f"data written twice in segment {seg.name}")
            seg.data[off:off + len(chunk)] = chunk
            seg.covered[off:off + len(chunk)] = b"\x01" * len(chunk)
            m.chunks.append((si, off, len(chunk)))
            last = (si, off)
        elif typ in (0x9C, 0x9D):
            while r.more():
                b0 = r.u8()
                if not b0 & 0x80:  # THREAD subrecord
                    meth = (b0 >> 2) & 7; num = b0 & 3
                    if b0 & 0x40:
                        threads[("F", num)] = (meth, r.idx() if meth < 3 else None)
                    else:
                        threads[("T", num)] = (meth, r.idx())
                    continue
                b1 = r.u8()
                self_rel = not (b0 & 0x40)
                loc = (b0 >> 2) & 0xF
                doff = ((b0 & 3) << 8) | b1
                fd = r.u8()
                if fd & 0x80:
                    frame = threads[("F", (fd >> 4) & 3)]
                else:
                    fm = (fd >> 4) & 7
                    frame = (fm, r.idx() if fm < 3 else None)
                if fd & 0x08:
                    t = threads[("T", fd & 3)]
                    target = ((t[0] & 3) | (fd & 4), t[1])
                else:
                    target = (fd & 7, r.idx())
                if frame[0] == 0:
                    frame = (0, _segment(m, frame[1]))
                disp = 0 if target[0] & 4 else r.off()
                if last is None:
                    raise ValueError("fixup without a data record")
                if target[0] & 3 == 0:
                    target = (target[0], _segment(m, target[1]))
                elif target[0] & 3 == 2 and not 0 < target[1] < len(m.externs):
                    raise ValueError(f"fixup to unknown external {target[1]}")
                if loc not in LOC_SIZE:
                    raise ValueError(f"unknown fixup location {loc}")
                si, base = last
                m.fixups.append(Fixup(si, base + doff, loc, self_rel, frame, target, disp))
                fixup_records.append(typ)
        elif typ in (0x8A, 0x8B):
            m._detect_dialect(dialect_comments, fixup_records)
            return m, pos
        elif typ in (0x94, 0x95):      # line numbers: no effect on code
            r.idx()
            si = _segment(m, r.idx())
            while r.more():
                line = r.u16()
                m.lines.append((si, r.off(), line))
        elif typ in (0xC4, 0xC5):
            pass  # line numbers of COMDATs
        else:
            raise ValueError(f"unknown OMF record {typ:#04x} at {pos - 3 - ln:#x}")
    raise ValueError("no MODEND")


def parse_object(data: bytes):
    mods, pos = [], 0
    while pos < len(data) and data[pos] != 0x00:
        m, pos = parse_module(data, pos)
        mods.append(m)
    return mods


def parse_library(data: bytes):
    """Return list of (file_offset, Module) for a Microsoft/Watcom .LIB."""
    if data[0] != 0xF0:
        raise ValueError("not a LIB")
    page = struct.unpack_from("<H", data, 1)[0] + 3
    dict_off = struct.unpack_from("<I", data, 3)[0]
    out, pos = [], page
    while pos < dict_off and data[pos] != 0xF1:
        start = pos
        m, pos = parse_module(data, pos)
        out.append((start, m))
        pos = (pos + page - 1) // page * page
    return out


def load(path):
    data = Path(path).read_bytes()
    if data[0] == 0xF0:
        return [m for _, m in parse_library(data)]
    return parse_object(data)


def main(argv):
    mods = load(argv[1])
    if "--list" in argv:
        for m in mods:
            print(m.name, " ".join(n for n, *_ in m.publics))
        return
    json.dump([m.summary() for m in mods], sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main(sys.argv)
