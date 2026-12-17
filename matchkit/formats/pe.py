"""Reader of 32-bit PE images, for taking the original code of a function. Addresses include the preferred base."""
import struct

import capstone


class Image:
    """relocated: addresses of the fields in the relocation table, or None when the image has been stripped of it.
    imports: {address of the slot: (library, name)}, the name is '#17' for an import by number."""

    def __init__(self, data):
        if data[:2] != b'MZ':
            raise ValueError('not an executable file')
        pe = struct.unpack_from('<I', data, 60)[0]
        if data[pe:pe+4] != b'PE\0\0':
            raise ValueError('not a PE image')
        machine, count, _, _, _, size, self.flags = struct.unpack_from('<HHIIIHH', data, pe+4)
        if machine != 0x14c or struct.unpack_from('<H', data, pe+24)[0] != 0x10b:
            raise ValueError('not a 32-bit x86 image')
        self.base, self.size = struct.unpack_from('<I', data, pe+52)[0], struct.unpack_from('<I', data, pe+80)[0]
        number = struct.unpack_from('<I', data, pe+116)[0]
        folders = [struct.unpack_from('<II', data, pe+120+8*i) if i < number else (0, 0) for i in range(16)]
        self.sections = []                                             # (name, address, size in memory, stored bytes, flags)
        for k in range(count):
            name, virtual, at, stored, raw, _, _, _, flags = struct.unpack_from('<8sIIIIIIII', data, pe+24+size+40*k)
            self.sections.append((name.rstrip(b'\0').decode('latin1'), self.base+at, virtual or stored, data[raw:raw+stored], flags))
        self.relocated = self._relocations(*folders[5]) if folders[5][1] and not self.flags & 1 else None
        self.imports = self._imports(folders[1][0]) if folders[1][1] else {}

    def read(self, address, count):
        """The bytes that are stored there, at most `count`. b'' where the image stores nothing."""
        for _, at, size, data, _ in self.sections:
            if at <= address < at+size:
                return data[address-at:min(address-at+count, size)]
        return b''

    def flags_at(self, address):
        return next((f for _, at, size, _, f in self.sections if at <= address < at+size), 0)

    def word(self, address):
        data = self.read(address, 4)
        if len(data) != 4:
            raise ValueError(f'nothing is stored at {address:#x}')
        return int.from_bytes(data, 'little')

    def _relocations(self, rva, size):
        out, at, end = set(), self.base+rva, self.base+rva+size
        while at < end:
            page, length = self.word(at), self.word(at+4)
            if length < 8:
                break
            for (entry,) in struct.iter_unpack('<H', self.read(at+8, length-8)):
                if entry >> 12 == 3:
                    out.add(self.base+page+(entry & 0xfff))
                elif entry >> 12:
                    raise ValueError(f'a relocation of kind {entry >> 12}')
            at += length
        return out

    def _imports(self, rva):
        def text(a):
            return self.read(a, 512).split(b'\0', 1)[0].decode('latin1')
        out, at = {}, self.base+rva
        while self.word(at+12):
            names, slots, library = self.word(at), self.word(at+16), text(self.base+self.word(at+12))
            k = 0
            while entry := self.word(self.base+(names or slots)+4*k):
                out[self.base+slots+4*k] = library, f'#{entry & 0xffff}' if entry >> 31 else text(self.base+entry+2)
                k += 1
            at += 20
        return out

    def fixups(self, start, size):
        """{address of a 32-bit field: the address it holds} of one function, with the entries of its switch tables.

        A stripped image does not say which fields are addresses. There every displacement and immediate operand that
        points into the image counts as one, a mask or factor only when it points to data. A plain number of that size would be taken for an address, so look at such
        a function when its references disagree."""
        if self.relocated is not None:
            return {a: self.word(a) for a in range(start, start+size) if a in self.relocated}
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        md.detail = True
        code, out, at, tables = self.read(start, size), {}, 0, set()
        while at < size:
            if start+at in tables:
                at += 4
                continue
            i = next(md.disasm(code[at:at+16], start+at, 1), None)
            if i is None:
                at += 1
                continue
            for offset, width in ((i.disp_offset, i.disp_size), (i.imm_offset, i.imm_size)):
                if not offset or width != 4 or i.mnemonic == 'call' and i.bytes[0] == 0xe8 or i.mnemonic[0] == 'j' and i.bytes[0] != 0xff:
                    continue
                to = int.from_bytes(i.bytes[offset:offset+4], 'little')
                number = offset == i.imm_offset and i.mnemonic in ('and', 'or', 'xor', 'test', 'imul')
                if not self.sections[0][1] <= to < self.base+self.size or number and self.flags_at(to) & 0x20:
                    continue
                out[start+at+offset] = to
                while i.mnemonic == 'jmp' and start <= to <= start+size-4 and start <= self.word(to) < start+size:
                    out[to] = self.word(to)
                    tables.add(to)
                    to += 4
            at += i.size
        return out
