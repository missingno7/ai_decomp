"""Code of one function with its references named, from a compiled object or from the original image.

Two pieces of code are compared with zeros in relocated fields, and the references apart. An object names symbols, an image
knows addresses. A project that has bound its symbols gives the compiler adapter {name: address}, and both sides say
('at', address). What has no bound name is compared by content.

    ('at', address)  ('symbol', name, distance)  ('inside', offset)  ('table', offsets)  ('constant', bytes)
    ('any', (reference, ...))      the original only: one of these
"""
import hashlib
import re
from dataclasses import dataclass, field

from .score import decode


@dataclass(frozen=True)
class Code:
    data: bytes                                                        # zeros in relocated fields
    refs: tuple = ()                                                   # ((offset, what it refers to), ...)
    unknown: tuple = field(default=(), compare=False)                  # offsets of references that could not be named

    @property
    def key(self):
        return hashlib.sha1(self.data+repr(self.refs).encode()).digest()[:12]


def same_reference(want, got):
    return got in want[1] if want[0] == 'any' else want == got


def wrong_references(want, got):
    """References that name something else. A reference that either side cannot name is not counted: confirm has to."""
    a, b = dict(want.refs), dict(got.refs)
    return sum(not same_reference(a[k], b[k]) for k in a.keys() & b.keys())


def literal(before, data, at):
    """The constant at `at` as far as the instruction uses it, or None. before: the two bytes in front of the address.

    What follows in the pool depends on the other functions, so it must not be compared."""
    if not 0 <= at < len(data) or len(before) < 2:
        return None
    width = {0xd8: 4, 0xd9: 4, 0xda: 4, 0xdb: 4, 0xdc: 8, 0xdd: 8, 0xde: 2, 0xdf: 2}.get(before[0])
    if width and before[1] & 0xc7 == 5:                                # x87 with a plain address
        return bytes(data[at:at+width]) if at+width <= len(data) else None
    end = data.find(0, at, at+4096)
    if end > at and all(c >= 32 or c in b'\t\n\r\x1b' for c in data[at:end]):
        return bytes(data[at:end+1])
    if end == at and (before[1] == 0x68 or 0xb8 <= before[1] <= 0xbf):  # push or mov of the address of ""
        return b'\0'
    return None


def is_filler(data):
    """Whole instructions that do nothing, as compilers put between functions."""
    for i in decode(data):
        a = i.operands.replace(' ', '').split(',')
        if not (i.name == 'nop' or i.name == 'mov' and len(a) == 2 and a[0] == a[1]
                or i.name == 'lea' and len(a) == 2 and a[1] in (f'[{a[0]}]', f'[{a[0]}+0]', f'[{a[0]}+{a[0]}*0]')):
            return not any(data)
    return True


def trim(data, size):
    """Cut filler behind the expected size."""
    while len(data) > size and not data[-1]:
        data = data[:-1]
    return data[:size] if size < len(data) <= size+15 and is_filler(data[size:]) else data


def leaving(data):
    """[(offset of the distance, its size, where it goes)] of the jumps that leave this code. Watcom lets a function end with the last
    instructions of a neighbour that ends alike, and no relocation says so."""
    out, at = [], 0
    for i in decode(bytes(data)):
        at += i.size
        if i.name[0] == 'j' and not i.operands:
            size = 1 if i.size == 2 else 4
            to = at+int.from_bytes(data[at-size:at], 'little', signed=True)
            if not 0 <= to < len(data):
                out.append((at-size, size, to))
    return out


def filler_after(data):
    """Bytes of filler behind the last return or jump."""
    at = end = 0
    for i in decode(data):
        at += i.size
        if i.name in ('ret', 'retf', 'iretd', 'jmp'):
            end = at
    return len(data)-end if end and end < len(data) and is_filler(data[end:]) else 0


def original(start, size, code, fixups, read):
    """The target of a search, from the original image.

    code: the bytes of the function. fixups: {address of a relocated 32-bit field: the address it refers to} for the image.
    read(address, count): bytes of the image, or b'' where nothing is stored. Calls and jumps that leave the function
    are references even where the image has no relocation for them."""
    data, refs, short = bytearray(code[:size]), {}, {}
    if len(data) != size:
        raise ValueError('the image is shorter than the function')
    at = 0
    for i in decode(bytes(data)):
        end = at+i.size
        if (data[at] in (0xe8, 0xe9) and i.size == 5 or data[at] == 0x0f and i.size == 6 and i.name[0] == 'j'):
            to = start+end+int.from_bytes(data[end-4:end], 'little', signed=True)
            if i.name == 'call' or not start <= to < start+size:
                refs[end-4] = ('at', to)
        elif i.size == 2 and i.name[0] == 'j' and not i.operands and not 0 <= end+int.from_bytes(data[end-1:end], 'little', signed=True) < size:
            short[end-1] = ('at', start+end+int.from_bytes(data[end-1:end], 'little', signed=True))
        at = end
    for k in range(size):
        to = fixups.get(start+k)
        if to is None:
            continue
        if k+4 > size:
            raise ValueError('a relocated field leaves the function')
        table = [] if to in fixups and to < start else None            # in front of the function, as Watcom has it
        while table is not None and to+4*len(table) < start and start <= fixups.get(to+4*len(table), -1) < start+size:
            table.append(fixups[to+4*len(table)]-start)
        if start <= to < start+size:
            refs[k] = ('inside', to-start)
        elif table:
            refs[k] = ('table', tuple(table))
        else:
            value = literal(bytes(data[max(0, k-2):k]), read(to, 4096), 0)
            refs[k] = ('any', (('at', to), ('constant', value))) if value else ('at', to)
    for k in refs:
        data[k:k+4] = bytes(4)
    for k in short:
        data[k] = 0
    return Code(bytes(data), tuple(sorted({**refs, **short}.items())))
