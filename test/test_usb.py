"""Unit tests for stlink/usb.py
"""

import array
import unittest
import usb.core
import swd.stlink.usb as stlink_usb


class PyusbDevMock:
    """Mock of pyusb device"""

    def __init__(self, responses=()):
        self.responses = list(responses)
        self.calls = []

    def write(self, pipe, data, timeout):
        """mock write"""
        self.calls.append(('write', pipe, bytes(data), timeout))
        return len(data)

    def read(self, pipe, size, timeout):
        """mock read, raises timeout when no response is waiting"""
        self.calls.append(('read', pipe, size, timeout))
        if not self.responses:
            raise usb.core.USBError("Operation timed out")
        return array.array('B', self.responses.pop(0))

    def finalize(self):
        """mock finalize"""


def _stlink_usb(pyusb_dev, link_frequency=None):
    """StlinkUsb instance without searching for real USB devices"""
    instance = object.__new__(stlink_usb.StlinkUsb)
    instance._dev = stlink_usb.StlinkUsbV21(pyusb_dev)
    instance._debug = 0
    instance._link_frequency = link_frequency
    return instance


class TestTransferTimeout(unittest.TestCase):
    """Tests for StlinkUsb.transfer_timeout()"""

    def test_minimum(self):
        """short command on fast link has reserve for busy USB"""
        timeout = stlink_usb.StlinkUsb.transfer_timeout(2, 4000000)
        self.assertGreaterEqual(timeout, 1000)
        self.assertLess(timeout, 1100)

    def test_big_transfer_fast_link(self):
        """maximum transfer on fast link"""
        timeout = stlink_usb.StlinkUsb.transfer_timeout(6144, 4000000)
        self.assertLess(timeout, 1200)

    def test_big_transfer_slow_link(self):
        """6 KB at 5 kHz takes about 15 s, timeout must be longer"""
        timeout = stlink_usb.StlinkUsb.transfer_timeout(6144, 5000)
        self.assertGreater(timeout, 30000)

    def test_enter_debug_slow_link(self):
        """command without data at 5 kHz (enter debug mode)"""
        timeout = stlink_usb.StlinkUsb.transfer_timeout(2, 5000)
        self.assertGreater(timeout, 1500)

    def test_unknown_frequency(self):
        """unknown frequency is handled as the slowest one"""
        self.assertEqual(
            stlink_usb.StlinkUsb.transfer_timeout(100),
            stlink_usb.StlinkUsb.transfer_timeout(100, 5000))

    def test_grows_with_size(self):
        """bigger transfer has longer timeout"""
        self.assertLess(
            stlink_usb.StlinkUsb.transfer_timeout(64, 100000),
            stlink_usb.StlinkUsb.transfer_timeout(6144, 100000))


class TestXferTimeout(unittest.TestCase):
    """Tests for timeouts used by StlinkUsb.xfer()"""

    def test_read_uses_timeout(self):
        """read of response uses computed timeout (was fixed 200 ms)"""
        dev = PyusbDevMock([bytes(6144)])
        _stlink_usb(dev, 5000).xfer(b'\xf2\x07', rx_length=6144)
        expected = stlink_usb.StlinkUsb.transfer_timeout(6144, 5000)
        self.assertEqual(
            [call[-1] for call in dev.calls], [expected, expected])

    def test_write_data_uses_timeout(self):
        """sending of data uses timeout computed from data size"""
        dev = PyusbDevMock()
        _stlink_usb(dev, 4000000).xfer(b'\xf2\x08', data=bytes(1024))
        expected = stlink_usb.StlinkUsb.transfer_timeout(1024, 4000000)
        self.assertEqual(
            [call[-1] for call in dev.calls], [expected, expected])

    def test_link_frequency(self):
        """set_link_frequency() changes computed timeout"""
        dev = PyusbDevMock([bytes(2), bytes(2)])
        instance = _stlink_usb(dev)
        instance.xfer(b'\xf2\x3c', rx_length=2)
        instance.set_link_frequency(4000000)
        instance.xfer(b'\xf2\x3c', rx_length=2)
        self.assertGreater(dev.calls[1][-1], dev.calls[3][-1])

    def test_explicit_timeout(self):
        """explicit timeout is used as is"""
        dev = PyusbDevMock([bytes(2)])
        _stlink_usb(dev).xfer(b'\xf1\x80', rx_length=2, timeout=123)
        self.assertEqual([call[-1] for call in dev.calls], [123, 123])

    def test_wrong_data_type(self):
        """data must be bytes, nothing is sent"""
        dev = PyusbDevMock()
        with self.assertRaises(stlink_usb.StlinkUsbError):
            _stlink_usb(dev).xfer(b'\xf2\x08', data=[1, 2, 3, 4])
        self.assertEqual(dev.calls, [])


class SerialDevMock(PyusbDevMock):
    """Mock of pyusb device with serial number"""

    def __init__(self, serial_number):
        super().__init__()
        self.serial_number = serial_number


class TestSerialNumber(unittest.TestCase):
    """Tests for serial number of device and selecting device"""

    def test_alnum(self):
        """alphanumeric serial number (V2-1, V3)"""
        dev = stlink_usb.StlinkUsbV21(
            SerialDevMock('0672FF485754727567091516'))
        self.assertEqual(dev.serial_no, '0672FF485754727567091516')

    def test_binary(self):
        """binary serial number (old V2) is converted to hex"""
        dev = stlink_usb.StlinkUsbV2(SerialDevMock('\x55\xff\x6b\x06'))
        self.assertEqual(dev.serial_no, '55FF6B06')

    def test_filter(self):
        """device is selected by begin or end of serial number"""
        devices = [
            stlink_usb.StlinkUsbV21(SerialDevMock('AAAA1111')),
            stlink_usb.StlinkUsbV21(SerialDevMock('BBBB2222')),
        ]
        for part, expected in (
                ('AAAA1111', 'AAAA1111'), ('AAAA', 'AAAA1111'),
                ('2222', 'BBBB2222')):
            with self.subTest(part=part):
                found = stlink_usb.StlinkUsb._filter_devices(devices, part)
                self.assertEqual(
                    [dev.serial_no for dev in found], [expected])
        self.assertEqual(
            stlink_usb.StlinkUsb._filter_devices(devices, 'A111'), [])

    def test_more_devices(self):
        """exception lists serial numbers of all found devices"""
        devices = [
            stlink_usb.StlinkUsbV21(SerialDevMock('AAAA1111')),
            stlink_usb.StlinkUsbV21(SerialDevMock('BBBB2222')),
        ]
        err = stlink_usb.MoreDevicesException(devices)
        self.assertEqual(err.serial_numbers, ['AAAA1111', 'BBBB2222'])


class TestDrain(unittest.TestCase):
    """Tests for StlinkUsbBase.drain()"""

    def test_empty(self):
        """nothing is waiting"""
        dev = PyusbDevMock()
        self.assertEqual(stlink_usb.StlinkUsbV21(dev).drain(), 0)

    def test_pending(self):
        """pending responses are discarded"""
        dev = PyusbDevMock([b'\x80\x00', bytes(6144)])
        self.assertEqual(stlink_usb.StlinkUsbV21(dev).drain(), 6146)
        self.assertEqual(dev.responses, [])

    def test_max_size(self):
        """device which still sends data does not block forever"""
        dev = PyusbDevMock([bytes(6144)] * 100)
        self.assertLess(
            stlink_usb.StlinkUsbV21(dev).drain(max_size=10000), 20000)
