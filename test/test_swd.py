"""Unit tests for stlink.py
"""

import unittest
import swd


def _data(size):
    """Test data as bytes, Swd.write_mem* passes bytes to driver"""
    return bytes(i % 256 for i in range(size))


def _fill_data(pattern, size):
    """Expected data written by Swd.fill_mem* for pattern and size"""
    return bytes((list(pattern) * (size // len(pattern) + 1))[:size])


def _check_bytes(data):
    """Check that data are bytes and return them

    Driver accepts only bytes (same as real ST-Link USB layer)
    and Swd.read_mem* returns bytes.
    """
    if not isinstance(data, bytes):
        raise TypeError(f"data are not type of bytes: {type(data)}")
    return data


class FncMock():
    """Function mock"""
    def __init__(self, default_return=None):
        self._return_data = []
        self._call_log = []
        self._return_data_default = default_return

    def set_return_data(self, return_data, default=None):
        """set expected return data"""
        self._return_data = return_data
        self._return_data_default = default

    def get_call_log(self):
        """get expected call log"""
        call_log = self._call_log
        self._call_log = []
        return call_log

    def fnc(self, **kwargs):
        """mock function"""
        self._call_log.append(kwargs)
        if self._return_data:
            ret = self._return_data[0]
            del self._return_data[0]
            return ret
        return self._return_data_default


class DrvMock():
    """Com Mock class for testing Stlink class"""

    _STLINK_MAXIMUM_8BIT_DATA = 64
    _STLINK_MAXIMUM_TRANSFER_SIZE = 1024

    def __init__(self):
        """MOCK CONSTRUCTOR"""
        self.read_mem8_mock = FncMock(b'')
        self.write_mem8_mock = FncMock()
        self.read_mem16_mock = FncMock(b'')
        self.write_mem16_mock = FncMock()
        self.read_mem32_mock = FncMock(b'')
        self.write_mem32_mock = FncMock()

    @property
    def maximum_8bit_data(self):
        return self._STLINK_MAXIMUM_8BIT_DATA

    @property
    def maximum_16bit_data(self):
        return self._STLINK_MAXIMUM_TRANSFER_SIZE

    @property
    def maximum_32bit_data(self):
        return self._STLINK_MAXIMUM_TRANSFER_SIZE

    def read_mem8(self, address, size, **kwargs):
        """Mock read_mem8"""
        return self.read_mem8_mock.fnc(
            address=address,
            size=size,
            **kwargs)

    def write_mem8(self, address, data, **kwargs):
        """Mock write_mem8"""
        _check_bytes(data)
        return self.write_mem8_mock.fnc(
            address=address,
            data=data,
            **kwargs)

    def read_mem16(self, address, size, **kwargs):
        """Mock read_mem16"""
        return self.read_mem16_mock.fnc(
            address=address,
            size=size,
            **kwargs)

    def write_mem16(self, address, data, **kwargs):
        """Mock write_mem16"""
        _check_bytes(data)
        return self.write_mem16_mock.fnc(
            address=address,
            data=data,
            **kwargs)

    def read_mem32(self, address, size, **kwargs):
        """Mock read_mem32"""
        return self.read_mem32_mock.fnc(
            address=address,
            size=size,
            **kwargs)

    def write_mem32(self, address, data, **kwargs):
        """Mock write_mem32"""
        _check_bytes(data)
        return self.write_mem32_mock.fnc(
            address=address,
            data=data,
            **kwargs)


class _TestSwd(unittest.TestCase):
    """Base class for testing Stlink class"""

    def setUp(self):
        self._drv = DrvMock()
        self._swd = swd.Swd(driver=self._drv)


class TestReadMem(_TestSwd):
    """Tests for Swd.read_mem class"""

    def test_4bytes(self):
        """Test reading memory"""
        data = _data(4)
        self._drv.read_mem32_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x00000000, 4))
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x00000000, 'size': 4},
        ])
        self.assertEqual(ret_data, data)

    def test_64bytes(self):
        """Test reading memory"""
        data = _data(64)
        self._drv.read_mem32_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0xf1000004, 64))
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0xf1000004, 'size': 64},
        ])
        self.assertEqual(ret_data, data)

    def test_1024bytes(self):
        """Test reading memory"""
        data = _data(1024)
        self._drv.read_mem32_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x02000008, 1024))
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x02000008, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)

    def test_1028bytes(self):
        """Test reading memory"""
        data = _data(1028)
        self._drv.read_mem32_mock.set_return_data([
            data[:1024],
            data[1024:],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0xf300000c, 1028))
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0xf300000c, 'size': 1024},
            {'address': 0xf300040c, 'size': 4},
        ])
        self.assertEqual(ret_data, data)

    def test_2048bytes(self):
        """Test reading memory"""
        data = _data(2048)
        self._drv.read_mem32_mock.set_return_data([
            data[:1024],
            data[1024:],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x04000010, 2048))
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x04000010, 'size': 1024},
            {'address': 0x04000410, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)


class TestReadMemUnalignedSize(_TestSwd):
    """Tests for Swd.read_mem class with unaligned size"""

    def test_1byte(self):
        """Test reading memory"""
        data = _data(1)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0xf5000014, 1))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0xf5000014, 'size': 1},
        ])
        self.assertEqual(ret_data, data)

    def test_5byte(self):
        """Test reading memory"""
        data = _data(5)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x20000000, 5))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x20000000, 'size': 5},
        ])
        self.assertEqual(ret_data, data)

    def test_63bytes(self):
        """Test reading memory"""
        data = _data(63)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x06000018, 63))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x06000018, 'size': 63},
        ])
        self.assertEqual(ret_data, data)

    def test_65bytes(self):
        """Test reading memory"""
        data = _data(65)
        self._drv.read_mem8_mock.set_return_data([
            data[64:],
        ])
        self._drv.read_mem32_mock.set_return_data([
            data[:64],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0xf700001c, 65))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0xf700005c, 'size': 1},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0xf700001c, 'size': 64},
        ])
        self.assertEqual(ret_data, data)

    def test_1023bytes(self):
        """Test reading memory"""
        data = _data(1023)
        self._drv.read_mem8_mock.set_return_data([
            data[1020:],
        ])
        self._drv.read_mem32_mock.set_return_data([
            data[:1020],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x08000020, 1023))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x0800041c, 'size': 3},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x08000020, 'size': 1020},
        ])
        self.assertEqual(ret_data, data)

    def test_1025bytes(self):
        """Test reading memory"""
        data = _data(1025)
        self._drv.read_mem8_mock.set_return_data([
            data[1024:],
        ])
        self._drv.read_mem32_mock.set_return_data([
            data[:1024],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0xf9000024, 1025))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0xf9000424, 'size': 1},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0xf9000024, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)

    def test_1087bytes(self):
        """Test reading memory"""
        data = _data(1087)
        self._drv.read_mem8_mock.set_return_data([
            data[1024:],
        ], b'')
        self._drv.read_mem32_mock.set_return_data([
            data[:1024],
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0x0a000028, 1087))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x0a000428, 'size': 63},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x0a000028, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)


class TestReadMemUnalignedAddress(_TestSwd):
    """Tests for Swd.read_mem class with unaligned address"""

    def test_1byte1(self):
        """Test reading memory"""
        data = _data(1)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000001, 1))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000001, 'size': 1},
        ])
        self.assertEqual(ret_data, data)

    def test_1byte2(self):
        """Test reading memory"""
        data = _data(1)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000002, 1))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000002, 'size': 1},
        ])
        self.assertEqual(ret_data, data)

    def test_1byte3(self):
        """Test reading memory"""
        data = _data(1)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000003, 1))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000003, 'size': 1},
        ])
        self.assertEqual(ret_data, data)

    def test_2bytes1(self):
        """Test reading memory"""
        data = _data(2)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000001, 2))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000001, 'size': 2},
        ])
        self.assertEqual(ret_data, data)

    def test_2bytes2(self):
        """Test reading memory"""
        data = _data(2)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000002, 2))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000002, 'size': 2},
        ])
        self.assertEqual(ret_data, data)

    def test_2bytes3(self):
        """Test reading memory"""
        data = _data(2)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0x10000003, 2))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000003, 'size': 2},
        ])
        self.assertEqual(ret_data, data)

    def test_3bytes1(self):
        """Test reading memory"""
        data = _data(3)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000001, 3))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000001, 'size': 3},
        ])
        self.assertEqual(ret_data, data)

    def test_3bytes2(self):
        """Test reading memory"""
        data = _data(3)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0x10000002, 3))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000002, 'size': 3},
        ])
        self.assertEqual(ret_data, data)

    def test_3bytes3(self):
        """Test reading memory"""
        data = _data(3)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0x10000003, 3))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000003, 'size': 3},
        ])
        self.assertEqual(ret_data, data)

    def test_4bytes1(self):
        """Test reading memory"""
        data = _data(4)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000001, 4))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000001, 'size': 4},
        ])
        self.assertEqual(ret_data, data)

    def test_4bytes2(self):
        """Test reading memory"""
        data = _data(4)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000002, 4))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000002, 'size': 4},
        ])
        self.assertEqual(ret_data, data)

    def test_4bytes3(self):
        """Test reading memory"""
        data = _data(4)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x10000003, 4))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x10000003, 'size': 4},
        ])
        self.assertEqual(ret_data, data)

    def test_64bytes(self):
        """Test reading memory"""
        data = _data(64)
        self._drv.read_mem8_mock.set_return_data([
            data,
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0xe1000005, 64))
        self.assertEqual([
            {'address': 0xe1000005, 'size': 64},
        ], self._drv.read_mem8_mock.get_call_log())
        self.assertEqual(ret_data, data)

    def test_67bytes(self):
        """Test reading memory"""
        data = _data(67)
        self._drv.read_mem8_mock.set_return_data([
            data[:63],
        ])
        self._drv.read_mem32_mock.set_return_data([
            data[63:],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x12000009, 67))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x12000009, 'size': 63},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x12000048, 'size': 4},
        ])
        self.assertEqual(ret_data, data)

    def test_126bytes(self):
        """Test reading memory"""
        data = _data(126)
        self._drv.read_mem8_mock.set_return_data([
            data[:63],
            data[63:],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0xe300000d, 126))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0xe300000d, 'size': 63},
            {'address': 0xe300004c, 'size': 63},
        ])
        self.assertEqual(ret_data, data)

    def test_1024bytes(self):
        """Test reading memory"""
        data = _data(1023)
        self._drv.read_mem8_mock.set_return_data([
            data[:63],
        ])
        self._drv.read_mem32_mock.set_return_data([
            data[63:],
        ])
        ret_data = _check_bytes(self._swd.read_mem(0x14000011, 1023))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x14000011, 'size': 63},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x14000050, 'size': 960},
        ])
        self.assertEqual(ret_data, data)

    def test_1087bytes(self):
        """Test reading memory"""
        data = _data(1087)
        self._drv.read_mem8_mock.set_return_data([
            data[:63],
        ], b'')
        self._drv.read_mem32_mock.set_return_data([
            data[63:],
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0xe5000015, 1087))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0xe5000015, 'size': 63},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0xe5000054, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)

    def test_1150bytes(self):
        """Test reading memory"""
        data = _data(1150)
        self._drv.read_mem8_mock.set_return_data([
            data[:63],
            data[1087:],
        ], b'')
        self._drv.read_mem32_mock.set_return_data([
            data[63:1087],
        ], b'')
        ret_data = _check_bytes(self._swd.read_mem(0x16000019, 1150))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x16000019, 'size': 63},
            {'address': 0x16000458, 'size': 63},
        ])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x16000058, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)


class TestIterMem(_TestSwd):
    """Tests for Swd.iter_mem"""

    def test_chunks(self):
        """Every driver transfer is one bytes chunk"""
        data = _data(1150)
        self._drv.read_mem8_mock.set_return_data([
            data[:63],
            data[1087:],
        ], b'')
        self._drv.read_mem32_mock.set_return_data([
            data[63:1087],
        ], b'')
        chunks = list(self._swd.iter_mem(0x16000019, 1150))
        self.assertEqual(chunks, [data[:63], data[63:1087], data[1087:]])

    def test_lazy(self):
        """Memory is read when next chunk is requested"""
        data = _data(2048)
        self._drv.read_mem32_mock.set_return_data([
            data[:1024],
            data[1024:],
        ])
        chunks = self._swd.iter_mem(0x20000000, 2048)
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [])
        self.assertEqual(next(chunks), data[:1024])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x20000000, 'size': 1024},
        ])


class TestReadMemAccess(_TestSwd):
    """Tests for Swd.read_mem8, Swd.read_mem16 and Swd.read_mem32"""

    def test_read_mem8(self):
        """Test reading memory with 8 bit access"""
        data = _data(100)
        self._drv.read_mem8_mock.set_return_data([
            data[:64],
            data[64:],
        ])
        ret_data = _check_bytes(self._swd.read_mem8(0x20000001, 100))
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x20000001, 'size': 64},
            {'address': 0x20000041, 'size': 36},
        ])
        self.assertEqual(ret_data, data)

    def test_read_mem16(self):
        """Test reading memory with 16 bit access"""
        data = _data(1030)
        self._drv.read_mem16_mock.set_return_data([
            data[:1024],
            data[1024:],
        ])
        ret_data = _check_bytes(self._swd.read_mem16(0x20000002, 1030))
        self.assertEqual(self._drv.read_mem16_mock.get_call_log(), [
            {'address': 0x20000002, 'size': 1024},
            {'address': 0x20000402, 'size': 6},
        ])
        self.assertEqual(ret_data, data)

    def test_read_mem32(self):
        """Test reading memory with 32 bit access"""
        data = _data(2048)
        self._drv.read_mem32_mock.set_return_data([
            data[:1024],
            data[1024:],
        ])
        ret_data = _check_bytes(self._swd.read_mem32(0x20000004, 2048))
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x20000004, 'size': 1024},
            {'address': 0x20000404, 'size': 1024},
        ])
        self.assertEqual(ret_data, data)


class TestApArgument(_TestSwd):
    """Tests for passing ap argument to driver"""

    def test_read(self):
        """Read functions pass ap to driver"""
        self._drv.read_mem8_mock.set_return_data([b'\x01'])
        self._drv.read_mem16_mock.set_return_data([b'\x01\x02'])
        self._drv.read_mem32_mock.set_return_data([b'\x01\x02\x03\x04'])
        self._swd.read_mem8(0x20000001, 1, ap=1)
        self._swd.read_mem16(0x20000002, 2, ap=1)
        self._swd.read_mem32(0x20000004, 4, ap=1)
        self.assertEqual(self._drv.read_mem8_mock.get_call_log(), [
            {'address': 0x20000001, 'size': 1, 'ap': 1}])
        self.assertEqual(self._drv.read_mem16_mock.get_call_log(), [
            {'address': 0x20000002, 'size': 2, 'ap': 1}])
        self.assertEqual(self._drv.read_mem32_mock.get_call_log(), [
            {'address': 0x20000004, 'size': 4, 'ap': 1}])

    def test_write(self):
        """Write functions pass ap to driver"""
        self._swd.write_mem8(0x20000001, b'\x01', ap=1)
        self._swd.write_mem16(0x20000002, b'\x01\x02', ap=1)
        self._swd.write_mem32(0x20000004, b'\x01\x02\x03\x04', ap=1)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x20000001, 'data': b'\x01', 'ap': 1}])
        self.assertEqual(self._drv.write_mem16_mock.get_call_log(), [
            {'address': 0x20000002, 'data': b'\x01\x02', 'ap': 1}])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x20000004, 'data': b'\x01\x02\x03\x04', 'ap': 1}])

    def test_fill(self):
        """Fill functions pass ap to driver"""
        self._swd.fill_mem(0x20000001, b'\x05', 7, ap=1)
        self._swd.fill_mem16(0x20000010, b'\x06', 2, ap=1)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x20000001, 'data': b'\x05' * 7, 'ap': 1}])
        self.assertEqual(self._drv.write_mem16_mock.get_call_log(), [
            {'address': 0x20000010, 'data': b'\x06' * 2, 'ap': 1}])


class TestWriteMem(_TestSwd):
    """Tests for Swd.write_mem class"""

    def test_4bytes(self):
        """Test writing memory"""
        data = _data(4)
        self._swd.write_mem(0x20000000, data)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x20000000, 'data': data},
        ])

    def test_64bytes(self):
        """Test writing memory"""
        data = _data(64)
        self._swd.write_mem(0xd1000004, data)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xd1000004, 'data': data},
        ])

    def test_1024bytes(self):
        """Test writing memory"""
        data = _data(1024)
        self._swd.write_mem(0x22000008, data)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x22000008, 'data': data},
        ])

    def test_1028bytes(self):
        """Test writing memory"""
        data = _data(1028)
        self._swd.write_mem(0xd300000c, data)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xd300000c, 'data': data[:1024]},
            {'address': 0xd300040c, 'data': data[1024:]},
        ])

    def test_2048bytes(self):
        """Test writing memory"""
        data = _data(2048)
        self._swd.write_mem(0x24000010, data)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x24000010, 'data': data[:1024]},
            {'address': 0x24000410, 'data': data[1024:]},
        ])


class TestWriteMemUnalignedSize(_TestSwd):
    """Tests for Swd.write_mem class with unaligned size"""

    def test_1byte(self):
        """Test writing memory"""
        data = _data(1)
        self._swd.write_mem(0x30000000, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x30000000, 'data': data},
        ])

    def test_63bytes(self):
        """Test writing memory"""
        data = _data(63)
        self._swd.write_mem(0xc1000004, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0xc1000004, 'data': data},
        ])

    def test_65bytes(self):
        """Test writing memory"""
        data = _data(65)
        self._swd.write_mem(0x32000008, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x32000048, 'data': data[64:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x32000008, 'data': data[:64]},
        ])

    def test_1023bytes(self):
        """Test writing memory"""
        data = _data(1023)
        self._swd.write_mem(0xc300000c, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0xc3000408, 'data': data[1020:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xc300000c, 'data': data[:1020]},
        ])

    def test_1025bytes(self):
        """Test writing memory"""
        data = _data(1025)
        self._swd.write_mem(0x34000010, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x34000410, 'data': data[1024:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x34000010, 'data': data[:1024]},
        ])

    def test_1087bytes(self):
        """Test writing memory"""
        data = _data(1087)
        self._swd.write_mem(0xc5000014, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0xc5000414, 'data': data[1024:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xc5000014, 'data': data[:1024]},
        ])


class TestWriteMemUnalignedAddress(_TestSwd):
    """Tests for Swd.write_mem class with unaligned address"""

    def test_4bytes(self):
        """Test writing memory"""
        data = _data(4)
        self._swd.write_mem(0x40000001, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x40000001, 'data': data},
        ])

    def test_64bytes(self):
        """Test writing memory"""
        data = _data(64)
        self._swd.write_mem(0xb1000005, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0xb1000005, 'data': data[:63]},
            {'address': 0xb1000044, 'data': data[63:]},
        ])

    def test_67bytes(self):
        """Test writing memory"""
        data = _data(67)
        self._swd.write_mem(0x42000009, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x42000009, 'data': data[:63]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x42000048, 'data': data[63:]},
        ])

    def test_126bytes(self):
        """Test writing memory"""
        data = _data(126)
        self._swd.write_mem(0xb300000d, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0xb300000d, 'data': data[:63]},
            {'address': 0xb300004c, 'data': data[63:]},
        ])

    def test_1024bytes(self):
        """Test writing memory"""
        data = _data(1023)
        self._swd.write_mem(0x44000011, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x44000011, 'data': data[:63]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x44000050, 'data': data[63:]},
        ])

    def test_1087bytes(self):
        """Test writing memory"""
        data = _data(1087)
        self._swd.write_mem(0xb5000015, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0xb5000015, 'data': data[:63]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xb5000054, 'data': data[63:]},
        ])

    def test_1150bytes(self):
        """Test writing memory"""
        data = _data(1150)
        self._swd.write_mem(0x46000019, data)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x46000019, 'data': data[:63]},
            {'address': 0x46000458, 'data': data[1087:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x46000058, 'data': data[63:1087]},
        ])


class TestFillMem(_TestSwd):
    """Tests for Swd.fill_mem class"""
    _PATTERN = [0x42, ]

    def test_4bytes(self):
        """Test filling memory"""
        size = 4
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x50000000, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x50000000, 'data': data},
        ])

    def test_64bytes(self):
        """Test filling memory"""
        size = 64
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0xa1000004, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xa1000004, 'data': data},
        ])

    def test_1024bytes(self):
        """Test filling memory"""
        size = 1024
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x52000008, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x52000008, 'data': data},
        ])

    def test_1028bytes(self):
        """Test filling memory"""
        size = 1028
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0xa300000c, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0xa300000c, 'data': data[:1024]},
            {'address': 0xa300040c, 'data': data[1024:]},
        ])

    def test_2048bytes(self):
        """Test filling memory"""
        size = 2048
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x54000010, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x54000010, 'data': data[:1024]},
            {'address': 0x54000410, 'data': data[1024:]},
        ])


class TestFillMemUnalignedSize(_TestSwd):
    """Tests for Swd.fill_mem class with unaligned size"""
    _PATTERN = [0x42, 0xc8, 0x1f]

    def test_1byte(self):
        """Test filling memory"""
        size = 1
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x60000000, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x60000000, 'data': data},
        ])

    def test_63bytes(self):
        """Test filling memory"""
        size = 63
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x91000004, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x91000004, 'data': data},
        ])

    def test_65bytes(self):
        """Test filling memory"""
        size = 65
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x62000008, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x62000048, 'data': data[64:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x62000008, 'data': data[:64]},
        ])

    def test_1023bytes(self):
        """Test filling memory"""
        size = 1023
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x9300000c, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x93000408, 'data': data[1020:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x9300000c, 'data': data[:1020]},
        ])

    def test_1025bytes(self):
        """Test filling memory"""
        size = 1025
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x64000010, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x64000410, 'data': data[1024:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x64000010, 'data': data[:1024]},
        ])

    def test_1087bytes(self):
        """Test filling memory"""
        size = 1087
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x95000014, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x95000414, 'data': data[1024:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x95000014, 'data': data[:1024]},
        ])


class TestFillMemUnalignedAddress(_TestSwd):
    """Tests for Swd.fill_mem class with unaligned address"""
    _PATTERN = [0x12, 0xbe, 0xef]

    def test_4bytes(self):
        """Test filling memory"""
        size = 4
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x70000001, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x70000001, 'data': data},
        ])

    def test_64bytes(self):
        """Test filling memory"""
        size = 64
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x81000005, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x81000005, 'data': data},
        ])

    def test_67bytes(self):
        """Test filling memory"""
        size = 67
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x72000009, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x72000009, 'data': data[:63]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x72000048, 'data': data[63:]},
        ])

    def test_126bytes(self):
        """Test filling memory"""
        size = 126
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x8300000d, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x8300000d, 'data': data[:63]},
            {'address': 0x8300004c, 'data': data[63:]},
        ])

    def test_1024bytes(self):
        """Test filling memory"""
        size = 1023
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x74000011, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x74000011, 'data': data[:63]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x74000050, 'data': data[63:]},
        ])

    def test_1087bytes(self):
        """Test filling memory"""
        size = 1087
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x85000015, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x85000015, 'data': data[:63]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x85000054, 'data': data[63:]},
        ])

    def test_1150bytes(self):
        """Test filling memory"""
        size = 1150
        data = _fill_data(self._PATTERN, size)
        self._swd.fill_mem(0x76000019, self._PATTERN, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), [
            {'address': 0x76000019, 'data': data[:63]},
            {'address': 0x76000458, 'data': data[1087:]},
        ])
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), [
            {'address': 0x76000058, 'data': data[63:1087]},
        ])


class TestFillMem8(_TestSwd):
    """Tests for Swd.fill_mem8 class"""
    _MAXIMUM_8BIT_DATA = 64

    def _test_fill_mem8(self, address, pattern, size):
        data = _fill_data(pattern, size)
        expected = []
        index = 0
        while index < size:
            chunk_size = min(size, self._MAXIMUM_8BIT_DATA)
            expected.append({
                'address': address + index,
                'data': data[index:index + self._MAXIMUM_8BIT_DATA]})
            index += chunk_size
        self._swd.fill_mem8(address, pattern, size)
        self.assertEqual(self._drv.write_mem8_mock.get_call_log(), expected)

    def test_1byte(self):
        """Test filling memory"""
        self._test_fill_mem8(0x50000000, [0x42, ], 1)

    def test_64bytes(self):
        """Test filling memory"""
        self._test_fill_mem8(0x50000004, [0x42, 0x43, ], 64)

    def test_65bytes(self):
        """Test filling memory"""
        self._test_fill_mem8(0x52000008, [0x42, 0x43, 0x44, ], 65)

    def test_128bytes(self):
        """Test filling memory"""
        self._test_fill_mem8(0xa300000c, [0x42, 0x43, 0x44, 0x45, ], 128)


class TestFillMem16(_TestSwd):
    """Tests for Swd.fill_mem16 class"""
    _MAXIMUM_16BIT_DATA = 1024

    def _test_fill_mem16(self, address, pattern, size):
        data = _fill_data(pattern, size)
        expected = []
        index = 0
        while index < size:
            chunk_size = min(size, self._MAXIMUM_16BIT_DATA)
            expected.append({
                'address': address + index,
                'data': data[index:index + self._MAXIMUM_16BIT_DATA]})
            index += chunk_size
        self._swd.fill_mem16(address, pattern, size)
        self.assertEqual(self._drv.write_mem16_mock.get_call_log(), expected)

    def test_2bytes(self):
        """Test filling memory"""
        self._test_fill_mem16(0x50000000, [0x42, ], 2)

    def test_1024bytes(self):
        """Test filling memory"""
        self._test_fill_mem16(0x50000004, [0x42, 0x43, ], 1024)

    def test_1026bytes(self):
        """Test filling memory"""
        self._test_fill_mem16(0x52000008, [0x42, 0x43, 0x44, ], 1026)

    def test_2048bytes(self):
        """Test filling memory"""
        self._test_fill_mem16(0xa300000c, [0x42, 0x43, 0x44, 0x45, ], 2048)


class TestFillMem32(_TestSwd):
    """Tests for Swd.fill_mem32 class"""
    _MAXIMUM_32BIT_DATA = 1024

    def _test_fill_mem32(self, address, pattern, size):
        data = _fill_data(pattern, size)
        expected = []
        index = 0
        while index < size:
            chunk_size = min(size, self._MAXIMUM_32BIT_DATA)
            expected.append({
                'address': address + index,
                'data': data[index:index + self._MAXIMUM_32BIT_DATA]})
            index += chunk_size
        self._swd.fill_mem32(address, pattern, size)
        self.assertEqual(self._drv.write_mem32_mock.get_call_log(), expected)

    def test_4bytes(self):
        """Test filling memory"""
        self._test_fill_mem32(0x50000000, [0x42, ], 4)

    def test_1024bytes(self):
        """Test filling memory"""
        self._test_fill_mem32(0x50000004, [0x42, 0x43, ], 1024)

    def test_1028bytes(self):
        """Test filling memory"""
        self._test_fill_mem32(0x52000008, [0x42, 0x43, 0x44, ], 1028)

    def test_2048bytes(self):
        """Test filling memory"""
        self._test_fill_mem32(0xa300000c, [0x42, 0x43, 0x44, 0x45, ], 2048)
