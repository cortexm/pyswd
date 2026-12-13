"""ST-Link/V2 USB communication
"""

import sys as _sys
import logging as _logging
import usb as _usb


class StlinkUsbError(Exception):
    """StlinkUsb general errors"""


class StlinkUsbException(Exception):
    """StlinkUsb general exception"""


class NoDeviceFoundException(StlinkUsbException):
    """Exception raised when no STLink device is connected"""


class MoreDevicesException(StlinkUsbException):
    """Exception raised when more devices was detected"""

    def __init__(self, devices):
        super().__init__("More than one device found.")
        self._serial_numbers = [dev.serial_no for dev in devices]

    @property
    def serial_numbers(self):
        """return list of serial numbers"""
        return self._serial_numbers


class StlinkUsbBase:
    """ST link comm base class"""
    ID_VENDOR = None
    ID_PRODUCT = None
    PIPE_OUT = None
    PIPE_IN = None
    DEV_NAME = None

    def __init__(self, dev):
        self._dev = dev

    @classmethod
    def find_all(cls):
        """return all devices with this idVendor and idProduct"""
        devices = []
        try:
            usb_devices = _usb.core.find(
                idVendor=cls.ID_VENDOR,
                idProduct=cls.ID_PRODUCT,
                find_all=True)
            for device in usb_devices:
                devices.append(cls(device))
        except _usb.core.NoBackendError as err:
            raise StlinkUsbException("USB Error: %s" % err) from err
        return devices

    @property
    def serial_no(self):
        """Return device serial number"""
        try:
            serial_no = self._dev.serial_number
        except ValueError:
            return None
        try:
            if serial_no.isalnum():
                return serial_no
            return ''.join(['%02X' % ord(c) for c in serial_no])
        except NotImplementedError:
            return None

    def compare_serial_no(self, serial_no):
        """Compare device serial no with selected serial number"""
        if self.serial_no.startswith(serial_no):
            return True
        if self.serial_no.endswith(serial_no):
            return True
        return False

    def write(self, data, timeout=200):
        """Write data to USB pipe"""
        try:
            count = self._dev.write(self.PIPE_OUT, data, timeout)
        except _usb.USBError as err:
            self._dev = None
            raise StlinkUsbException("USB Error: %s" % err)
        if count != len(data):
            raise StlinkUsbException("Error Sending data")

    def read(self, size, timeout=200):
        """Read data from USB pipe"""
        try:
            data = self._dev.read(self.PIPE_IN, size, timeout).tobytes()
        except _usb.USBError as err:
            self._dev = None
            raise StlinkUsbException("USB Error: %s" % err)
        return data

    def drain(self, timeout=10, max_size=65536):
        """Read and discard data waiting in USB IN pipe

        Response of interrupted previous session can stay in the pipe,
        then every next response would be shifted.

        Arguments:
            timeout: waiting time for data in ms
            max_size: maximum number of bytes to discard

        Return:
            number of discarded bytes
        """
        size = 0
        while size < max_size:
            try:
                size += len(self._dev.read(self.PIPE_IN, 8192, timeout))
            except _usb.USBError:
                break
        return size

    def __del__(self):
        if self._dev is not None:
            self._dev.finalize()


class StlinkUsbV2(StlinkUsbBase):
    """ST-Link/V2 USB communication class"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x3748
    PIPE_OUT = 0x02
    PIPE_IN = 0x81
    DEV_NAME = "V2"


class StlinkUsbV21M(StlinkUsbBase):
    """ST-Link/V2-1 USB communication"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x374b
    PIPE_OUT = 0x01
    PIPE_IN = 0x81
    DEV_NAME = "V2-1"


class StlinkUsbV21(StlinkUsbBase):
    """ST-Link/V2-1 USB communication without mass storage"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x3752
    PIPE_OUT = 0x01
    PIPE_IN = 0x81
    DEV_NAME = "V2-1"


class StlinkUsbV3E(StlinkUsbBase):
    """ST-Link/V3 USB communication"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x374e
    PIPE_OUT = 0x01
    PIPE_IN = 0x81
    DEV_NAME = "V3E"


class StlinkUsbV3n(StlinkUsbBase):
    """ST-Link/V3 USB communication without mass storage"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x3753
    PIPE_OUT = 0x01
    PIPE_IN = 0x81
    DEV_NAME = "V3"


class StlinkUsbV3n1(StlinkUsbBase):
    """ST-Link/V3 USB communication without mass storage"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x3754
    PIPE_OUT = 0x01
    PIPE_IN = 0x81
    DEV_NAME = "V3"


class StlinkUsbV3(StlinkUsbBase):
    """ST-Link/V3 USB communication"""
    ID_VENDOR = 0x0483
    ID_PRODUCT = 0x374f
    PIPE_OUT = 0x01
    PIPE_IN = 0x81
    DEV_NAME = "V3"


class StlinkUsb:
    """ST-Link communication class"""
    STLINK_MAXIMUM_TRANSFER_SIZE = 6144
    _STLINK_CMD_SIZE = 16

    # Transfer timeout is computed from transfer size and SWD frequency.
    # Minimal timeout of one transfer in ms, this is reserve for USB latency
    # on busy bus (USB hubs, more devices), not a limit for target operation
    TIMEOUT_MIN_MS = 1000
    # USB transfer time per byte in ms (full speed USB with big reserve)
    USB_MS_PER_BYTE = 1 / 500
    # SWD bits for one command itself (connect sequences, retries, ...)
    LINK_BITS_PER_COMMAND = 4096
    # SWD bits per transferred byte, one SWD transaction has about 50 bits
    # and transfers 4 bytes in 32 bit access (8 bit transfers are short,
    # they are covered by LINK_BITS_PER_COMMAND), with reserve for retries
    LINK_BITS_PER_BYTE = 32
    # lowest SWD frequency, used when current frequency is not known
    LINK_FREQUENCY_MIN = 5000

    @classmethod
    def transfer_timeout(cls, size, link_frequency=None):
        """Compute timeout for one transfer

        Arguments:
            size: number of bytes transferred (sent and received data)
            link_frequency: SWD frequency in Hz, None if not known

        Return:
            timeout in ms
        """
        if not link_frequency:
            link_frequency = cls.LINK_FREQUENCY_MIN
        link_bits = cls.LINK_BITS_PER_COMMAND + size * cls.LINK_BITS_PER_BYTE
        timeout = cls.TIMEOUT_MIN_MS + size * cls.USB_MS_PER_BYTE
        timeout += link_bits * 1000 / link_frequency
        return int(timeout) + 1
    _COM_CLASSES = [
        StlinkUsbV2,
        StlinkUsbV21M,
        StlinkUsbV21,
        StlinkUsbV3E,
        StlinkUsbV3,
        StlinkUsbV3n,
        StlinkUsbV3n1,
    ]

    @classmethod
    def _find_all_devices(cls):
        devices = []
        for com_cls in cls._COM_CLASSES:
            devices.extend(com_cls.find_all())
        return devices

    @staticmethod
    def _filter_devices(devices, serial_no):
        filtered_devices = []
        for dev in devices:
            serial = dev.serial_no
            if serial and (serial.startswith(serial_no) or serial.endswith(serial_no)):
                filtered_devices.append(dev)
            else:
                del dev
        return filtered_devices

    def print_debug(self, msg, level=0):
        """Print info string"""
        if self._debug >= level:
            _sys.stderr.write(f"D: {msg}\n")

    def print_debug_data(self, msg, data, level=0):
        """Print info string with hexadecimal representation of data"""
        if self._debug >= level:
            if data is None:
                _sys.stderr.write(f"{msg}\n")
            else:
                _sys.stderr.write(
                    f"{msg}: {' '.join([f'{i:02x}' for i in data])}\n")

    def __init__(self, serial_no='', debug=0):
        self._dev = None
        self._debug = debug
        self._link_frequency = None
        devices = StlinkUsb._find_all_devices()
        if serial_no:
            devices = StlinkUsb._filter_devices(devices, serial_no)
        if not devices:
            raise NoDeviceFoundException()
        if len(devices) > 1:
            raise MoreDevicesException(devices)
        self._dev = devices[0]
        drained = self._dev.drain()
        if drained:
            self.print_debug(
                f"discarded {drained} bytes from previous session", level=1)

    @property
    def dev_name(self):
        """property with device name"""
        return self._dev.DEV_NAME

    def set_link_frequency(self, frequency):
        """Set current SWD frequency, it is used to compute timeouts

        Arguments:
            frequency: SWD frequency in Hz
        """
        self._link_frequency = frequency

    def xfer(self, command, data=None, rx_length=0, timeout=None):
        """Transfer command between ST-Link

        Arguments:
            command: bytes with command (max 16 bytes)
            data: bytes which will be sent after command
            rx_length: number of expected data to receive after command
                and data transfer
            timeout: maximum waiting time in ms, None to compute it
                from transfer size and SWD frequency

        Return:
            received data

        Raises:
            StlinkUsbException
        """
        if not isinstance(command, bytes):
            raise StlinkUsbError("command is not type of bytes")
        self.print_debug_data("command", command, level=3)
        if len(command) > self._STLINK_CMD_SIZE:
            raise StlinkUsbError(
                "Error too many Bytes in command (maximum is %d Bytes)"
                % self._STLINK_CMD_SIZE)
        if data and not isinstance(data, bytes):
            raise StlinkUsbError("data are not type of bytes")
        if timeout is None:
            timeout = self.transfer_timeout(
                len(data or b'') + rx_length, self._link_frequency)
        # pad to _STLINK_CMD_SIZE
        command += b'\x00' * (self._STLINK_CMD_SIZE - len(command))
        self.print_debug_data("USB:WR", command, level=4)
        self._dev.write(command, timeout)
        if data:
            self.print_debug_data("USB:WR", data, level=4)
            self._dev.write(data, timeout)
        if rx_length:
            # minimum read length is 2 bytes
            data = self._dev.read(max(2, rx_length), timeout)
            self.print_debug_data("USB:RD", data, level=4)
            if len(data) != rx_length:
                data = data[:rx_length]
            return data
        return None
