"""The strict OMF reader on hand-made modules, and the shared controls of the skill."""
import importlib.util
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from matchkit.formats import omf                                       # noqa: E402

spec = importlib.util.spec_from_file_location('omf_controls', ROOT/'skills/matching-decompilation/scripts/omf_controls.py')
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


def record(kind, body, checksum=True):
    raw = bytes([kind])+struct.pack('<H', len(body)+1)+body
    return raw+bytes([-sum(raw) & 255 if checksum else 0])


def text(s):
    return bytes([len(s)])+s.encode()


def module(*extra, size=8, data=b'\xe8\0\0\0\0\xc3'):
    return b''.join([record(0x80, text('t.c')), record(0x96, text('')+text('_TEXT')+text('CODE')),
                     record(0x99, b'\x29'+struct.pack('<I', size)+b'\x02\x03\x01'), record(0x8C, text('other_')+b'\0'),
                     record(0x91, b'\0\x01'+text('f_')+struct.pack('<I', 0)+b'\0'),
                     record(0xA1, b'\x01'+struct.pack('<I', 0)+data), *extra, record(0x8A, b'\0')])


CALL = record(0x9D, b'\xa4\x01\x56\x01')                               # 32-bit, self-relative, at 1, to external 1


class Reader(unittest.TestCase):
    def test_reads_a_module(self):
        m, end = omf.parse_module(module(CALL))
        self.assertEqual((m.name, [s.name for s in m.segments if s], m.publics), ('t.c', ['_TEXT'], [('f_', 1, 0, False)]))
        f, = m.fixups
        self.assertEqual((f.off, f.kind(), f.self_rel, m.target_name(f)), (1, 'off32', True, 'other_'))
        self.assertEqual(bytes(m.segments[1].covered), b'\1'*6+b'\0'*2)

    def test_refuses_what_it_does_not_know(self):
        good = module(CALL)
        for label, raw in (
                ('unknown record', module(record(0x7A, b'abc'))),
                ('data outside the segment', module(size=4)),
                ('data for a missing segment', module(record(0xA1, b'\x05'+bytes(4)+b'x'))),
                ('fixup to a missing external', module(record(0x9D, b'\xa4\x01\x56\x07'))),
                ('fixup to a missing segment', module(record(0x9D, b'\xa4\x01\x54\x07'))),
                ('unknown location', module(record(0x9D, b'\xb8\x01\x56\x01'))),
                ('wrong checksum', good[:5]+bytes([good[5] ^ 1])+good[6:]),
                ('no end record', good[:-5]),
                ('cut in a record', good[:-2]),
                ('cut in a header', good[:-3])):
            with self.subTest(label), self.assertRaises(ValueError):
                omf.parse_module(raw)

    def test_segment_defined_after_a_comdat(self):
        comdat = record(0xC3, b'\0\x11\0'+struct.pack('<I', 0)+b'\0\x04'+b'\x90\xc3')
        later = record(0x99, b'\x29'+struct.pack('<I', 2)+b'\x04\x03\x01')
        m, _ = omf.parse_module(module(record(0x96, text('late')), comdat, later, record(0xA1, b'\x02'+struct.pack('<I', 0)+b'ok')))
        self.assertEqual([(s.name, bytes(s.data)) for s in m.segments[2:]], [('late', b'\x90\xc3'), ('late', b'ok')])

    def test_fixup_before_any_data(self):
        raw = record(0x80, text('t'))+record(0x96, text('S'))+record(0x99, b'\x29'+struct.pack('<I', 4)+b'\1\1\1')+CALL+record(0x8A, b'\0')
        with self.assertRaises(ValueError):
            omf.parse_module(raw)

    def test_controls_of_the_skill(self):
        def runs(raw):
            try:
                m, _ = omf.parse_module(raw)
            except (ValueError, IndexError, struct.error):
                return None
            out = []
            for i, c in enumerate(m.segments[1].covered):
                if c:
                    if not i or not m.segments[1].covered[i-1]:
                        out.append((i, bytearray()))
                    out[-1][1].append(m.segments[1].data[i])
            return out
        failures = controls.check_reader(runs, allow_omitted=True)
        self.assertEqual(failures, [])


if __name__ == '__main__':
    unittest.main()
