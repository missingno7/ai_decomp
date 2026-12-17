"""The COFF and PE readers on small files made here, and what they must refuse."""
import struct
import unittest

from matchkit.formats import coff, pe

BASE = 0x400000


def object_file(code=b'\xe8\0\0\0\0\xc3', relocs=((1, 1, 20),), symbols=(('_f', 0, 1, 0x20, 2), ('_a_rather_long_name', 0, 0, 0x20, 2)), machine=0x14c):
    at = 20+40
    rel = at+len(code)
    table = rel+10*len(relocs)
    strings, rows = b'', b''
    for name, value, section, kind, storage in symbols:
        if len(name) <= 8:
            raw = name.encode().ljust(8, b'\0')
        else:
            raw = struct.pack('<II', 0, 4+len(strings))
            strings += name.encode()+b'\0'
        rows += raw+struct.pack('<IhHBB', value, section, kind, storage, 0)
    head = struct.pack('<HHIIIHH', machine, 1, 0, table, len(symbols), 0, 0)
    section = struct.pack('<8sIIIIIIHHI', b'.text', 0, 0, len(code), at, rel, 0, len(relocs), 0, 0x60000020)
    return head+section+code+b''.join(struct.pack('<IIH', *r) for r in relocs)+rows+struct.pack('<I', 4+len(strings))+strings


class Coff(unittest.TestCase):
    def test_names_and_relocations(self):
        o = coff.Object(object_file())
        self.assertEqual([s.name for s in o.symbols.values()], ['_f', '_a_rather_long_name'])
        self.assertEqual(o.sections[1].relocs, ((1, 1, coff.REL32),))
        self.assertTrue(o.symbols[0].function)

    def test_refused(self):
        for bad in (object_file(machine=0x8664), object_file(relocs=((1, 7, 20),)), object_file(relocs=((99, 1, 20),)), object_file()[:70],
                    object_file(symbols=(('_f', 0, 3, 0x20, 2), ('_g', 0, 0, 0x20, 2)))):
            with self.assertRaises(ValueError):
                coff.Object(bad)


def image(code, data=b'', relocs=None):
    """.text at 0x1000, .data at 0x2000 with an import table for one library, .reloc at 0x3000"""
    names = bytearray(0x200)
    struct.pack_into('<IIIII', names, 0, 0x2040, 0, 0, 0x2080, 0x2050)  # names, time, chain, library, slots
    struct.pack_into('<III', names, 0x40, 0x2090, 0x80000007, 0)
    struct.pack_into('<III', names, 0x50, 0x2090, 0x80000007, 0)
    names[0x80:0x8a] = b'lib32.dll\0'
    names[0x90:0x9a] = b'\0\0Function'
    parts = [(b'.text', code, 0x60000020), (b'.data', bytes(names)+data, 0xc0000040)]
    table = b''
    if relocs is not None:
        table = struct.pack('<II', 0x1000, 8+2*(len(relocs)+len(relocs) % 2))+b''.join(struct.pack('<H', 3 << 12 | r) for r in relocs)
        table += b'\0\0' if len(relocs) % 2 else b''
        parts.append((b'.reloc', table, 0x42000040))
    out = bytearray(0x400)
    out[:2] = b'MZ'
    struct.pack_into('<I', out, 60, 0x80)
    struct.pack_into('<4sHHIIIHH', out, 0x80, b'PE\0\0', 0x14c, len(parts), 0, 0, 0, 224, 0x102 | (relocs is None))
    struct.pack_into('<H', out, 0x98, 0x10b)
    struct.pack_into('<I', out, 0x98+28, BASE)
    struct.pack_into('<I', out, 0x98+56, 0x4000)
    struct.pack_into('<I', out, 0x98+92, 16)
    struct.pack_into('<IIII', out, 0x98+96, 0, 0, 0x2000, 40)
    if relocs is not None:
        struct.pack_into('<II', out, 0x98+96+40, 0x3000, len(table))
    for k, (name, body, flags) in enumerate(parts):
        struct.pack_into('<8sIIIIIIHHI', out, 0x98+224+40*k, name, len(body), 0x1000*(k+1), len(body), len(out), 0, 0, 0, 0, flags)
        out += body
    return bytes(out)


CODE = (b'\xa1'+struct.pack('<I', BASE+0x2100)                         # mov eax, [data]
        + b'\x25'+struct.pack('<I', BASE+0x1000)                       # and eax, 0x401000: a mask, though .text is there
        + b'\xff\x24\x85'+struct.pack('<I', BASE+0x1014)               # jmp [eax*4+table]
        + b'\x90\xc3\0'+struct.pack('<II', BASE+0x1011, BASE+0x1012))


class Pe(unittest.TestCase):
    def test_imports_and_reading(self):
        i = pe.Image(image(CODE))
        self.assertEqual(i.imports, {BASE+0x2050: ('lib32.dll', 'Function'), BASE+0x2054: ('lib32.dll', '#7')})
        self.assertEqual(i.read(BASE+0x1000, 5), CODE[:5])
        self.assertEqual(i.read(BASE+0x9000, 5), b'')

    def test_fields_of_a_stripped_image(self):
        i = pe.Image(image(CODE))
        self.assertIsNone(i.relocated)
        self.assertEqual(i.fixups(BASE+0x1000, len(CODE)), {
            BASE+0x1001: BASE+0x2100, BASE+0x100d: BASE+0x1014, BASE+0x1014: BASE+0x1011, BASE+0x1018: BASE+0x1012})

    def test_the_relocation_table_decides_where_there_is_one(self):
        i = pe.Image(image(CODE, relocs=(1, 6, 0xd)))
        self.assertEqual(set(i.fixups(BASE+0x1000, len(CODE))), {BASE+0x1001, BASE+0x1006, BASE+0x100d})

    def test_refused(self):
        good = image(CODE)
        for bad in (b'ZM'+good[2:], good[:0x84]+b'\x64\x86'+good[0x86:]):
            with self.assertRaises(ValueError):
                pe.Image(bad)


if __name__ == '__main__':
    unittest.main()
