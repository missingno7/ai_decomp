"""A search target from an original image."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from matchkit.x86 import code as C
except ImportError:                                                    # capstone is not installed
    C = None


@unittest.skipUnless(C, 'needs capstone')
class Original(unittest.TestCase):
    """Code at 0x100: a table of two entries, then at 0x108 the function. Data at 0x1000."""
    START = 0x108

    def setUp(self):
        call = b'\xe8'+struct.pack('<i', 0x200-(self.START+5))
        body = call+b'\xff\x24\x85'+struct.pack('<I', 0x100)+b'\xb8'+struct.pack('<I', 0x1000)+b'\xa1'+struct.pack('<I', 0x1010)+b'\xc3'
        self.body = body
        self.image = {0x100: struct.pack('<II', 0x10d, 0x116)+body, 0x1000: b'text\0next\0'+bytes(6)+b'\x01\0\0\0'}
        self.fixups = {0x100: 0x10d, 0x104: 0x116, 0x108+8: 0x100, 0x108+13: 0x1000, 0x108+18: 0x1010}

    def read(self, at, n):
        return next((d[at-a:at-a+n] for a, d in self.image.items() if a <= at < a+len(d)), b'')

    def test_references(self):
        got = C.original(self.START, len(self.body), self.body, self.fixups, self.read)
        refs = dict(got.refs)
        self.assertEqual(refs[1], ('at', 0x200))
        self.assertEqual(refs[8], ('table', (5, 14)))
        self.assertEqual(refs[13], ('any', (('at', 0x1000), ('constant', b'text\0'))))
        self.assertEqual(refs[18], ('at', 0x1010))                     # a plain load of data that is no text
        self.assertEqual(sorted(refs), [1, 8, 13, 18])
        for k in refs:
            self.assertEqual(got.data[k:k+4], bytes(4))

    def test_constant_by_place_or_content(self):
        want = C.original(self.START, len(self.body), self.body, self.fixups, self.read)
        other = dict(want.refs)
        for ref, wrong in ((('constant', b'text\0'), 0), (('at', 0x1000), 0), (('constant', b'next\0'), 1), (('at', 0x1005), 1)):
            other[13] = ref
            self.assertEqual(C.wrong_references(want, C.Code(want.data, tuple(other.items()))), wrong)

    def test_jump_inside_is_no_reference(self):
        body = b'\xe9\0\0\0\0\xc3'
        self.assertEqual(C.original(0x500, 6, body, {}, self.read).refs, ())
        self.assertEqual(C.original(0x500, 6, b'\xe9\x10\0\0\0\xc3', {}, self.read).refs, ((1, ('at', 0x515)),))

    def test_refused(self):
        with self.assertRaises(ValueError):
            C.original(0x500, 9, b'\xc3', {}, self.read)
        with self.assertRaises(ValueError):
            C.original(0x500, 3, b'\xa1\0\0', {0x501: 0x1000}, self.read)


@unittest.skipUnless(C, 'needs capstone')
class Leaving(unittest.TestCase):
    def test_jumps_that_leave(self):
        self.assertEqual(C.leaving(bytes.fromhex('7402 90 90 c3')), [])
        self.assertEqual(C.leaving(bytes.fromhex('7410 c3')), [(1, 1, 18)])
        self.assertEqual(C.leaving(bytes.fromhex('90 e9f0ffffff')), [(2, 4, -10)])

    def test_they_are_references_in_the_original(self):
        code = C.original(0x100, 3, bytes.fromhex('eb10 c3'), {}, lambda at, n: b'')
        self.assertEqual((code.data, code.refs), (bytes.fromhex('eb00c3'), ((1, ('at', 0x112)),)))


if __name__ == '__main__':
    unittest.main()
