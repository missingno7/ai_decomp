"""Strict reader of 32-bit x86 COFF objects, as Visual C++ 4 to 6 and Intel C for Windows write them.

What it does not understand raises ValueError. No relocation is ever left out silently."""
import struct
from dataclasses import dataclass

DIR32, DIR32NB, SECTION, SECREL, REL32 = 6, 7, 10, 11, 20
CODE, BSS, COMDAT = 0x20, 0x80, 0x1000
EXTERNAL, STATIC, WEAK = 2, 3, 105


@dataclass(frozen=True)
class Symbol:
    name: str
    value: int
    section: int                                                       # from 1. 0: defined elsewhere (or common: value is the size)
    function: bool
    storage: int


@dataclass(frozen=True)
class Section:
    name: str
    data: bytes                                                        # zeros for uninitialized data
    flags: int
    relocs: tuple                                                      # ((offset, number of the symbol, kind), ...)


class Object:
    """sections: numbered from 1, the first entry is None. symbols: {number: Symbol}, without the auxiliary records."""

    def __init__(self, data):
        if len(data) < 20:
            raise ValueError('too short for a COFF object')
        machine, count, _, at, number, optional, _ = struct.unpack_from('<HHIIIHH', data)
        if machine != 0x14c:
            raise ValueError(f'machine {machine:#x}, expected 32-bit x86')
        strings = at+number*18
        if at and len(data) < strings+4:
            raise ValueError('the symbol table leaves the file')

        def text(offset):
            end = data.find(b'\0', strings+offset)
            if offset < 4 or end < 0:
                raise ValueError('a name outside of the string table')
            return data[strings+offset:end].decode('latin1')

        self.sections = [None]
        for k in range(count):
            name, _, _, size, raw, rel, _, n, _, flags = struct.unpack_from('<8sIIIIIIHHI', data, 20+optional+k*40)
            name = name.rstrip(b'\0').decode('latin1')
            if flags & 0x01000000:
                raise ValueError('a section with more than 65535 relocations')
            body = data[raw:raw+size] if raw else bytes(size)
            if len(body) != size or rel+10*n > len(data):
                raise ValueError(f'section {k+1} leaves the file')
            relocs = tuple(struct.unpack_from('<IIH', data, rel+10*i) for i in range(n))
            self.sections.append(Section(text(int(name[1:])) if name[:1] == '/' else name, body, flags, relocs))
        self.symbols, i = {}, 0
        while i < number:
            raw, value, section, kind, storage, more = struct.unpack_from('<8sIhHBB', data, at+18*i)
            name = text(int.from_bytes(raw[4:], 'little')) if raw[:4] == bytes(4) else raw.rstrip(b'\0').decode('latin1')
            if section > count:
                raise ValueError(f'{name} is in section {section} of {count}')
            self.symbols[i] = Symbol(name, value, section, kind == 0x20, storage)
            i += 1+more
        for s in self.sections[1:]:
            for offset, index, _ in s.relocs:
                if index not in self.symbols:
                    raise ValueError(f'a relocation in {s.name} refers to symbol {index}, which does not exist')
                if offset >= len(s.data):
                    raise ValueError(f'a relocation outside of {s.name}')
