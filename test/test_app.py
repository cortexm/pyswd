"""Unit tests for _app.py
"""

import unittest
import swd._app


class TestConvertNumeric(unittest.TestCase):
    """Tests for convert_numeric()"""

    def test_formats(self):
        """decimal, hex, octal, binary"""
        for num in ('42', '0x2a', '0X2A', '0o52', '0b101010'):
            with self.subTest(num=num):
                self.assertEqual(swd._app.convert_numeric(num), 42)

    def test_units(self):
        """K, M, G suffix (any case)"""
        self.assertEqual(swd._app.convert_numeric('32K'), 32 * 1024)
        self.assertEqual(swd._app.convert_numeric('4k'), 4096)
        self.assertEqual(swd._app.convert_numeric('1M'), 1024 * 1024)
        self.assertEqual(swd._app.convert_numeric('0x2K'), 2048)
        self.assertEqual(swd._app.convert_numeric('1G'), 1024 ** 3)

    def test_empty(self):
        """empty string is zero"""
        self.assertEqual(swd._app.convert_numeric(''), 0)

    def test_max_bits(self):
        """number must fit into max_bits"""
        self.assertEqual(swd._app.convert_numeric('0xff', 8), 0xff)
        self.assertEqual(
            swd._app.convert_numeric('0xffffffff'), 0xffffffff)
        with self.assertRaises(swd._app.PyswdException):
            swd._app.convert_numeric('0x100', 8)
        with self.assertRaises(swd._app.PyswdException):
            swd._app.convert_numeric('4G')

    def test_wrong_format(self):
        """wrong format raises PyswdException"""
        for num in ('0xZZ', 'abc', '1.5', 'K', '12X'):
            with self.subTest(num=num):
                with self.assertRaises(swd._app.PyswdException):
                    swd._app.convert_numeric(num)

    def test_negative(self):
        """negative number raises PyswdException"""
        with self.assertRaises(swd._app.PyswdException):
            swd._app.convert_numeric('-1')


class TestHexLines(unittest.TestCase):
    """Tests for hex_line8/16/32() and ascii_line()"""

    def test_hex_line8(self):
        """8 bit values, padded to full line"""
        self.assertEqual(swd._app.hex_line8(b'\x01\xab'), '01 ab'.ljust(47))
        self.assertEqual(len(swd._app.hex_line8(bytes(16))), 47)

    def test_hex_line16(self):
        """16 bit little endian values"""
        self.assertEqual(
            swd._app.hex_line16(b'\x34\x12\x78\x56'), '1234 5678'.ljust(39))

    def test_hex_line32(self):
        """32 bit little endian values"""
        self.assertEqual(
            swd._app.hex_line32(b'\x78\x56\x34\x12'), '12345678'.ljust(35))
        self.assertEqual(len(swd._app.hex_line32(bytes(16))), 35)

    def test_ascii_line(self):
        """printable characters, others as dot"""
        self.assertEqual(swd._app.ascii_line(b'Ab \x00\x7f\xff~'), 'Ab ...~')


class TestSplitLines(unittest.TestCase):
    """Tests for split_lines()"""

    def test_empty(self):
        """No chunks, no lines"""
        self.assertEqual(list(swd._app.split_lines([])), [])

    def test_aligned_chunks(self):
        """Chunks aligned to line size"""
        data = bytes(range(64))
        lines = list(swd._app.split_lines([data[:32], data[32:]], 16))
        self.assertEqual(lines, [
            data[0:16], data[16:32], data[32:48], data[48:64]])

    def test_unaligned_chunks(self):
        """Chunks not aligned to line size, last line is shorter"""
        data = bytes(range(40))
        lines = list(swd._app.split_lines([data[:7], data[7:30], data[30:]], 16))
        self.assertEqual(lines, [data[0:16], data[16:32], data[32:40]])

    def test_lazy(self):
        """Line is yielded as soon as enough data is available"""
        def data_chunks():
            yield bytes(range(20))
            raise AssertionError("next chunk requested too early")
        lines = swd._app.split_lines(data_chunks(), 16)
        self.assertEqual(next(lines), bytes(range(16)))
