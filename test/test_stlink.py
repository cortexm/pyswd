"""Unit tests for stlink.py
"""

import unittest
import swd.stlink


def _data(size):
    """Test data as bytes"""
    return bytes(i % 256 for i in range(size))


class FncMock():
    """Function mock"""
    def __init__(self):
        self._return_data = []
        self._call_log = []

    def set_return_data(self, return_data):
        """set expected return data"""
        self._return_data = return_data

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
        return None


class ComMock():
    """Com Mock class for testing Stlink class"""
    STLINK_MAXIMUM_TRANSFER_SIZE = 1024

    def __init__(self):
        self.xfer_mock = FncMock()
        self.link_frequency = None

    @property
    def dev_name(self):
        """Mock device name"""
        return 'V2'

    def set_link_frequency(self, frequency):
        """Mock set_link_frequency"""
        self.link_frequency = frequency

    def xfer(self, command, data=None, rx_length=0, tout=200):
        """Mock xfer"""
        return self.xfer_mock.fnc(
            command=command,
            data=data,
            rx_length=rx_length,
            tout=tout)


class _TestStlink(unittest.TestCase):
    """Base class for testing Stlink class"""

    def setUp(self):
        self._usb = ComMock()
        self._usb.xfer_mock.set_return_data([
            bytes([0x28, 0xc7, 0x83, 0x04, 0x48, 0x37]),
            bytes([0x02, 0x00]),
            bytes([0x80, 0x00]),
            bytes([0x80, 0x00]),
            bytes([0x80, 0x00]),
        ])
        self._stlink = swd.stlink.Stlink(usb=self._usb)
        self._ctor_call_log = self._usb.xfer_mock.get_call_log()


class TestStlinkCtor(_TestStlink):
    """Tests for Stlink class"""

    def test_com_xfer_call(self):
        """test for creating Stlink object"""
        self.assertEqual(self._ctor_call_log, [
            {
                'command': bytes([0xf1, 0x80]),
                'data': None,
                'rx_length': 6,
                'tout': 200},
            {
                'command': bytes([0xf5]),
                'data': None,
                'rx_length': 2,
                'tout': 200},
            {
                'command': bytes([0xf2, 0x21]),
                'data': None,
                'rx_length': 0,
                'tout': 200},
            {
                'command': bytes([0xf2, 0x30, 0xa3]),
                'data': None,
                'rx_length': 2,
                'tout': 200},
        ])


class TestStlinkVersion(_TestStlink):
    """Tests for Stlink.get_version()"""

    def test_str(self):
        """test version string"""
        self.assertEqual(self._stlink.get_version().str, 'ST-Link/V2 V2J35S7')

    def test_major(self):
        """test version string"""
        self.assertEqual(self._stlink.get_version().major, 2)

    def test_jtag(self):
        """test version string"""
        self.assertEqual(self._stlink.get_version().jtag, 35)

    def test_swim(self):
        """test version string"""
        self.assertEqual(self._stlink.get_version().swim, 7)

    def test_mass(self):
        """test version string"""
        self.assertEqual(self._stlink.get_version().mass, None)


class TestStlinkGetTargetVoltage(_TestStlink):
    """Tests for Stlink.get_target_voltage()"""

    def test(self):
        """test getting arget voltage"""
        self._usb.xfer_mock.set_return_data([
            bytes([0xfa, 0x05, 0x00, 0x00, 0xfb, 0x07, 0x00, 0x00],)
        ])
        target_voltage = self._stlink.get_target_voltage()
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([0xf7]), 'data': None, 'rx_length': 8, 'tout': 200},
        ])
        self.assertEqual(target_voltage, 3.2)


class TestStlinkGetCoreid(_TestStlink):
    """Tests for Stlink.get_coreid()"""

    def test(self):
        """test getting ore id"""
        self._usb.xfer_mock.set_return_data([bytes([
            0x80, 0x00, 0x55, 0x55, 0x77, 0x14,
            0xb1, 0x0b, 0x00, 0x00, 0x00, 0x00])])
        idcode = self._stlink.get_idcode()
        self.assertEqual(
            self._usb.xfer_mock.get_call_log(),
            [{
                'command': bytes([0xf2, 0x31]),
                'data': None,
                'rx_length': 12,
                'tout': 200}])
        self.assertEqual(idcode, 0xbb11477)


class TestStlinkGetReg(_TestStlink):
    """Tests for Stlink.get_reg()"""

    def test(self):
        """test getting memory register"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x80, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x20]),
        ])
        coreid = self._stlink.get_reg(1)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x33, 0x01,
            ]), 'data': None, 'rx_length': 8, 'tout': 200},
        ])
        self.assertEqual(coreid, 0x20001000)


class TestStlinkSetReg(_TestStlink):
    """Tests for Stlink.set_reg()"""

    def test(self):
        """test setting memory register"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x80, 0x00]),
        ])
        self._stlink.set_reg(1, 0x12345678)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x34, 0x01, 0x78, 0x56, 0x34, 0x12,
            ]), 'data': None, 'rx_length': 2, 'tout': 200},
        ])


class TestStlinkGetMem32(_TestStlink):
    """Tests for Stlink.get_mem32()"""

    def test(self):
        """test getting memory register"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x80, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x20]),
        ])
        coreid = self._stlink.get_mem32(0x08000000)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x36, 0x00, 0x00, 0x00, 0x08,
            ]), 'data': None, 'rx_length': 8, 'tout': 200},
        ])
        self.assertEqual(coreid, 0x20001000)

    def test_unaligned_address(self):
        """test getting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.get_mem32(0x08000001)
        self.assertEqual(
            str(context.exception), 'Address is not aligned to 4 Bytes')


class TestStlinkSetMem32(_TestStlink):
    """Tests for Stlink.set_mem32()"""

    def test(self):
        """test setting memory register"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x80, 0x00]),
        ])
        self._stlink.set_mem32(0x20000000, 0x12345678)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x35, 0x00, 0x00, 0x00, 0x20, 0x78, 0x56, 0x34, 0x12,
            ]), 'data': None, 'rx_length': 2, 'tout': 200},
        ])

    def test_unaligned_address(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.set_mem32(0x20000001, 0x12345678)
        self.assertEqual(
            str(context.exception), 'Address is not aligned to 4 Bytes')


class TestStlinkAp(_TestStlink):
    """Tests for selecting AP with default_ap and ap argument"""

    def setUp(self):
        super().setUp()
        self._stlink.com.default_ap = 1

    def test_get_mem32_default_ap(self):
        """default AP 1 is used when ap argument is not given"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x78, 0x56, 0x34, 0x12]),
            bytes([0x80]) + bytes(11),
        ])
        value = self._stlink.get_mem32(0x08000000)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x07, 0x00, 0x00, 0x00, 0x08, 0x04, 0x00,
                0x01, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 4, 'tout': 200},
            {'command': bytes([
                0xf2, 0x3e,
            ]), 'data': None, 'rx_length': 12, 'tout': 200},
        ])
        self.assertEqual(value, 0x12345678)

    def test_get_mem32_ap0(self):
        """explicit ap=0 overrides default AP"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x80, 0x00, 0x00, 0x00, 0x78, 0x56, 0x34, 0x12]),
        ])
        value = self._stlink.get_mem32(0x08000000, ap=0)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x36, 0x00, 0x00, 0x00, 0x08,
            ]), 'data': None, 'rx_length': 8, 'tout': 200},
        ])
        self.assertEqual(value, 0x12345678)

    def test_set_mem32_ap0(self):
        """explicit ap=0 overrides default AP"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x80, 0x00]),
        ])
        self._stlink.set_mem32(0x20000000, 0x12345678, ap=0)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x35, 0x00, 0x00, 0x00, 0x20, 0x78, 0x56, 0x34, 0x12,
            ]), 'data': None, 'rx_length': 2, 'tout': 200},
        ])

    def test_read_mem8_ap0(self):
        """explicit ap=0 overrides default AP in memory command"""
        self._usb.xfer_mock.set_return_data([
            bytes([0x42]),
        ])
        self._stlink.read_mem8(
            0x08000000, 1, check_last_error_status=False, ap=0)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x0c, 0x00, 0x00, 0x00, 0x08, 0x01, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 1, 'tout': 200},
        ])


class TestStlinkReadMem8(_TestStlink):
    """Tests for Stlink.read_mem8()"""

    def test_1byte(self):
        """test reading emory with 8 bit access"""
        data = _data(1)
        self._usb.xfer_mock.set_return_data([
            data,
        ])
        ret_data = self._stlink.read_mem8(0x08000000, 1, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x0c, 0x00, 0x00, 0x00, 0x08, 0x01, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 1, 'tout': 200},
        ])
        self.assertEqual(ret_data, data)

    def test_64bytes(self):
        """test reading memory with 8 bit access"""
        data = _data(64)
        self._usb.xfer_mock.set_return_data([
            data,
        ])
        ret_data = self._stlink.read_mem8(0x08000000, 64, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x0c, 0x00, 0x00, 0x00, 0x08, 0x40, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 64, 'tout': 200},
        ])
        self.assertEqual(ret_data, data)

    def test_over_size(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem8(0x20000000, 65)
        self.assertEqual(
            str(context.exception),
            'Too many Bytes to read (maximum is 64 Bytes)')


class TestStlinkWriteMem8(_TestStlink):
    """Tests for Stlink.write_mem8()"""

    def test_1byte(self):
        """test writing memory with 8 bit access"""
        data = _data(1)
        self._usb.xfer_mock.set_return_data([
            None,
            None,
        ])
        self._stlink.write_mem8(0x20001000, data, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x0d, 0x00, 0x10, 0x00, 0x20, 0x01, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': data, 'rx_length': 0, 'tout': 200},
        ])

    def test_64bytes(self):
        """test writing memory with 8 bit access"""
        data = _data(64)
        self._usb.xfer_mock.set_return_data([
            None,
            None,
        ])
        self._stlink.write_mem8(0x20001000, data, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x0d, 0x00, 0x10, 0x00, 0x20, 0x40, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': data, 'rx_length': 0, 'tout': 200},
        ])

    def test_bytes_like(self):
        """test writing list and bytearray, driver sends bytes"""
        for data in ([1, 2, 3], bytearray([1, 2, 3])):
            self._stlink.write_mem8(
                0x20001000, data, check_last_error_status=False)
            self.assertEqual(self._usb.xfer_mock.get_call_log(), [
                {'command': bytes([
                    0xf2, 0x0d, 0x00, 0x10, 0x00, 0x20, 0x03, 0x00,
                    0x00, 0x00, 0x00, 0x00,
                ]), 'data': b'\x01\x02\x03', 'rx_length': 0, 'tout': 200},
            ])

    def test_over_size(self):
        """test setting memory register with unaligned address"""
        data = list(range(65))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem8(0x20000000, data)
        self.assertEqual(
            str(context.exception),
            'Too many Bytes to write (maximum is 64 Bytes)')


class TestStlinkReadMem16(_TestStlink):
    """Tests for Stlink.read_mem16()"""

    def test_4bytes(self):
        """test reading emory with 16 bit access"""
        data = _data(4)
        self._usb.xfer_mock.set_return_data([
            data,
        ])
        ret_data = self._stlink.read_mem16(0x08000000, 4, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x47, 0x00, 0x00, 0x00, 0x08, 0x04, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 4, 'tout': 200},
        ])
        self.assertEqual(ret_data, data)

    def test_1024bytes(self):
        """test reading memory with 16 bit access"""
        data = _data(4)
        self._usb.xfer_mock.set_return_data([
            data,
        ])
        ret_data = self._stlink.read_mem16(0x08000000, 1024, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x47, 0x00, 0x00, 0x00, 0x08, 0x00, 0x04,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 1024, 'tout': 200},
        ])
        self.assertEqual(ret_data, data)

    def test_over_size(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem16(0x20000000, 1028, check_last_error_status=False)
        self.assertEqual(
            str(context.exception),
            'Too many Bytes to read (maximum is 1024 Bytes)')

    def test_unaligned_address(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem16(0x20000001, 12)
        self.assertEqual(
            str(context.exception),
            'Address is not aligned to 2 Bytes')

    def test_unaligned_size(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem16(0x20000000, 13)
        self.assertEqual(
            str(context.exception),
            'Size is not aligned to 2 Bytes')


class TestStlinkWriteMem16(_TestStlink):
    """Tests for Stlink.write_mem16()"""

    def test_4bytes(self):
        """test writing memory with 16 bit access"""
        data = _data(4)
        self._stlink.write_mem16(0x20001000, data, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x48, 0x00, 0x10, 0x00, 0x20, 0x04, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': data, 'rx_length': 0, 'tout': 200},
        ])

    def test_1024bytes(self):
        """test writing memory with 16 bit access"""
        data = _data(1024)
        self._stlink.write_mem16(0x20001000, data, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x48, 0x00, 0x10, 0x00, 0x20, 0x00, 0x04,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': data, 'rx_length': 0, 'tout': 200},
        ])

    def test_over_size(self):
        """test setting memory register with unaligned address"""
        data = list(range(1028))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem16(0x20000000, data)
        self.assertEqual(
            str(context.exception),
            'Too many Bytes to write (maximum is 1024 Bytes)')

    def test_unaligned_address(self):
        """test setting memory register with unaligned address"""
        data = list(range(12))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem16(0x20000001, data)
        self.assertEqual(
            str(context.exception),
            'Address is not aligned to 2 Bytes')

    def test_unaligned_size(self):
        """test setting memory register with unaligned address"""
        data = list(range(13))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem16(0x20000000, data)
        self.assertEqual(
            str(context.exception),
            'Size is not aligned to 2 Bytes')


class TestStlinkReadMem32(_TestStlink):
    """Tests for Stlink.read_mem32()"""

    def test_4bytes(self):
        """test reading emory with 32 bit access"""
        data = _data(4)
        self._usb.xfer_mock.set_return_data([
            data,
        ])
        ret_data = self._stlink.read_mem32(0x08000000, 4, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x07, 0x00, 0x00, 0x00, 0x08, 0x04, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 4, 'tout': 200},
        ])
        self.assertEqual(ret_data, data)

    def test_1024bytes(self):
        """test reading memory with 32 bit access"""
        data = _data(4)
        self._usb.xfer_mock.set_return_data([
            data,
        ])
        ret_data = self._stlink.read_mem32(0x08000000, 1024, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x07, 0x00, 0x00, 0x00, 0x08, 0x00, 0x04,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': None, 'rx_length': 1024, 'tout': 200},
        ])
        self.assertEqual(ret_data, data)

    def test_over_size(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem32(0x20000000, 1028)
        self.assertEqual(
            str(context.exception),
            'Too many Bytes to read (maximum is 1024 Bytes)')

    def test_unaligned_address(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem32(0x20000001, 12)
        self.assertEqual(
            str(context.exception),
            'Address is not aligned to 4 Bytes')

    def test_unaligned_size(self):
        """test setting memory register with unaligned address"""
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.read_mem32(0x20000000, 13)
        self.assertEqual(
            str(context.exception),
            'Size is not aligned to 4 Bytes')


class TestStlinkWriteMem32(_TestStlink):
    """Tests for Stlink.write_mem32()"""

    def test_4bytes(self):
        """test writing memory with 32 bit access"""
        data = _data(4)
        self._stlink.write_mem32(0x20001000, data, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x08, 0x00, 0x10, 0x00, 0x20, 0x04, 0x00,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': data, 'rx_length': 0, 'tout': 200},
        ])

    def test_1024bytes(self):
        """test writing memory with 32 bit access"""
        data = _data(1024)
        self._stlink.write_mem32(0x20001000, data, check_last_error_status=False)
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [
            {'command': bytes([
                0xf2, 0x08, 0x00, 0x10, 0x00, 0x20, 0x00, 0x04,
                0x00, 0x00, 0x00, 0x00,
            ]), 'data': data, 'rx_length': 0, 'tout': 200},
        ])

    def test_over_size(self):
        """test setting memory register with unaligned address"""
        data = list(range(1028))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem32(0x20000000, data)
        self.assertEqual(
            str(context.exception),
            'Too many Bytes to write (maximum is 1024 Bytes)')

    def test_unaligned_address(self):
        """test setting memory register with unaligned address"""
        data = list(range(12))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem32(0x20000001, data)
        self.assertEqual(
            str(context.exception),
            'Address is not aligned to 4 Bytes')

    def test_unaligned_size(self):
        """test setting memory register with unaligned address"""
        data = list(range(13))
        with self.assertRaises(swd.stlink.StlinkException) as context:
            self._stlink.write_mem32(0x20000000, data)
        self.assertEqual(
            str(context.exception),
            'Size is not aligned to 4 Bytes')


class TestStlinkNrst(_TestStlink):
    """Tests for driving NRST pin"""

    def _check_nrst(self, fnc, level):
        self._usb.xfer_mock.set_return_data([bytes([0x80, 0x00])])
        fnc()
        self.assertEqual(self._usb.xfer_mock.get_call_log(), [{
            'command': bytes([0xf2, 0x3c, level]),
            'data': None, 'rx_length': 2, 'tout': 200}])

    def test_assert(self):
        """test assert_nrst()"""
        self._check_nrst(self._stlink.assert_nrst, 0x00)

    def test_release(self):
        """test release_nrst()"""
        self._check_nrst(self._stlink.release_nrst, 0x01)

    def test_pulse(self):
        """test pulse_nrst()"""
        self._check_nrst(self._stlink.pulse_nrst, 0x02)

    def test_error(self):
        """test error status"""
        self._usb.xfer_mock.set_return_data([bytes([0x08, 0x00])])
        with self.assertRaises(swd.stlink.StlinkException):
            self._stlink.assert_nrst()


class TestStlinkConnectUnderReset(unittest.TestCase):
    """Tests for Stlink(connect_under_reset=True)"""

    def test_nrst_before_enter(self):
        """NRST is asserted before entering SWD debug mode"""
        usb = ComMock()
        usb.xfer_mock.set_return_data([
            bytes([0x28, 0xc7, 0x83, 0x04, 0x48, 0x37]),
            bytes([0x02, 0x00]),
            None,
            bytes([0x80, 0x00]),
            bytes([0x80, 0x00]),
        ])
        swd.stlink.Stlink(usb=usb, connect_under_reset=True)
        commands = [c['command'] for c in usb.xfer_mock.get_call_log()]
        self.assertEqual(commands[-2:], [
            bytes([0xf2, 0x3c, 0x00]),
            bytes([0xf2, 0x30, 0xa3]),
        ])


class TestStlinkSwdFreq(_TestStlink):
    """Tests for set_swd_freq() on ST-Link/V2"""

    def _set_freq(self, frequency):
        self._usb.xfer_mock.set_return_data([bytes([0x80, 0x00])])
        self._stlink.set_swd_freq(frequency)
        return self._usb.xfer_mock.get_call_log()

    def test_exact(self):
        """exact frequency from table"""
        self.assertEqual(self._set_freq(4000000)[0]['command'], bytes([
            0xf2, 0x43, 0x00, 0x00]))
        self.assertEqual(self._usb.link_frequency, 4000000)

    def test_lower(self):
        """frequency is rounded down"""
        self.assertEqual(self._set_freq(20000)[0]['command'], bytes([
            0xf2, 0x43, 0x09, 0x01]))
        self.assertEqual(self._usb.link_frequency, 15000)

    def test_too_low(self):
        """too low frequency raises, link frequency is not changed"""
        with self.assertRaises(swd.stlink.StlinkException):
            self._stlink.set_swd_freq(1000)
        self.assertIsNone(self._usb.link_frequency)
