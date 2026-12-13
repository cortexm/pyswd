"""Unit tests for _app.py
"""

import unittest
import swd._app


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
