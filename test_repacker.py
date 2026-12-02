"""Synthetic PFS0 fixtures only; no real game content required."""
import struct
import tempfile
import unittest
from pathlib import Path
from repacker import pack, plan, warnings, Cancelled


class RepackerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a = self.root / "example.nca"
        self.b = self.root / "example.cnmt.nca"
        self.a.write_bytes(b"synthetic payload" * 300)
        self.b.write_bytes(b"synthetic metadata")
        self.out = self.root / "example.nsp"

    def test_round_trip(self):
        before = {p.name: p.read_bytes() for p in (self.a, self.b)}
        pack([self.a, self.b], self.out)
        raw = self.out.read_bytes()
        magic, count, names_size, reserved = struct.unpack_from("<4sIII", raw)
        self.assertEqual((magic, count, reserved), (b"PFS0", 2, 0))
        name_start = 16 + 24 * count
        data_start = name_start + names_size
        recovered = {}
        for i in range(count):
            offset, size, name_offset, reserved = struct.unpack_from(
                "<QQII", raw, 16 + i * 24)
            start = name_start + name_offset
            end = raw.index(b"\0", start, data_start)
            recovered[raw[start:end].decode()] = raw[
                data_start + offset:data_start + offset + size]
            self.assertEqual(reserved, 0)
        self.assertEqual(recovered, before)
        self.assertEqual({p.name: p.read_bytes() for p in (self.a, self.b)}, before)

    def test_single_archive(self):
        _, records, _ = plan([self.a])
        self.assertIn("metadata", warnings(records))
        pack([self.a], self.out)
        self.assertTrue(self.out.exists())

    def test_refuse_overwrite(self):
        self.out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            pack([self.a], self.out)
        self.assertEqual(self.out.read_bytes(), b"existing")

    def test_cancel_before_write(self):
        with self.assertRaises(Cancelled):
            pack([self.a], self.out, cancelled=lambda: True)
        self.assertFalse(self.out.exists())

    def test_cancel_during_pack(self):
        cancelled = [False]
        def progress(*_):
            cancelled[0] = True
        with self.assertRaises(Cancelled):
            pack([self.a], self.out, progress, lambda: cancelled[0])
        self.assertFalse(self.out.exists())
        self.assertEqual(list(self.root.glob("*.partial")), [])

    def test_duplicate_names(self):
        with self.assertRaises(ValueError):
            plan([self.a, self.a])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            plan([])
        bad = self.root / "empty.nca"
        bad.touch()
        with self.assertRaises(ValueError):
            plan([bad])
        with self.assertRaises(ValueError):
            plan([self.root / "not-an-archive.txt"])

    def test_existing_ticket(self):
        ticket = self.root / "example.tik"
        ticket.write_bytes(b"synthetic ticket")
        _, records, _ = plan([self.a, ticket])
        self.assertEqual(len(records), 2)


if __name__ == "__main__":
    unittest.main()
