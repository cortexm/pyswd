"""Integration tests for swd.Swd with real ST-Link and MCU
"""

import time
import unittest
import swd
import swd.stlink
import swd.stlink.com
import swd.stlink.usb
from . import _hw

setUpModule = _hw.require_hw
tearDownModule = _hw.reset_and_run
_TestHw = _hw.HwTestCase


class TestConnection(_TestHw):
    """Basic information about ST-Link and target"""

    def test_version(self):
        """ST-Link version"""
        version = self.dev.get_version()
        self.assertIn(version.major, (2, 3))
        self.assertTrue(version.str.startswith('ST-Link/V'), version.str)

    def test_target_voltage(self):
        """target voltage"""
        self.assertGreater(self.dev.get_target_voltage(), 1.6)
        self.assertLess(self.dev.get_target_voltage(), 3.7)

    def test_idcode(self):
        """SW-DP IDCODE"""
        idcode = self.dev.get_idcode()
        self.assertNotEqual(idcode, 0)
        # designer is ARM
        self.assertEqual(idcode & 0xfff, 0x477, hex(idcode))

    def test_cpuid(self):
        """CPUID register, implementer is ARM"""
        self.assertEqual(self.cpuid >> 24, 0x41, hex(self.cpuid))

    def test_vector_table(self):
        """FLASH begins with vector table, reset vector is thumb (odd)"""
        reset_vector = int.from_bytes(self.flash[4:8], 'little')
        self.assertEqual(reset_vector & 1, 1, hex(reset_vector))


class TestSwdFrequency(_TestHw):
    """SWD frequencies"""

    def test_all_frequencies(self):
        """connect and read with every supported frequency"""
        version = self.dev.get_version()
        self.release()
        if version.major != 2:
            self.skipTest("frequency table is for ST-Link/V2")
        for freq, _ in swd.stlink.com.StlinkCom.SWD_FREQ:
            with self.subTest(freq=freq):
                dev = swd.Swd(swd_frequency=freq, serial_no=_hw.SERIAL)
                self.assertEqual(dev.get_mem32(_hw.CPUID_REG), self.cpuid)
                self.assertEqual(
                    dev.read_mem(_hw.FLASH, 256), self.flash[:256])
                del dev

    def test_too_low(self):
        """too low frequency raises"""
        self.release()
        with self.assertRaises(swd.stlink.StlinkException):
            swd.Swd(swd_frequency=1000, serial_no=_hw.SERIAL)

    def test_default_after_slow(self):
        """default frequency is set also when ST-Link used slow one"""
        self.release()
        dev = swd.Swd(swd_frequency=5000, serial_no=_hw.SERIAL)
        del dev
        dev = swd.Swd(serial_no=_hw.SERIAL)
        start = time.monotonic()
        self.assertEqual(dev.read_mem(_hw.FLASH, 8192), self.flash)
        self.assertLess(time.monotonic() - start, 1)

    def test_slow_big_transfer(self):
        """big transfer at low frequency does not time out"""
        self.release()
        dev = swd.Swd(swd_frequency=15000, serial_no=_hw.SERIAL)
        self.assertEqual(dev.read_mem32(_hw.FLASH, 6144), self.flash[:6144])


class TestSerialNumber(_TestHw):
    """Selecting ST-Link by serial number"""

    def test_parts(self):
        """full serial number, its begin and end"""
        self.release()
        serial_no = _hw.serial_no()
        for part in (serial_no, serial_no[:6], serial_no[-6:]):
            with self.subTest(serial_no=part):
                dev = swd.Swd(serial_no=part)
                self.assertEqual(dev.get_mem32(_hw.CPUID_REG), self.cpuid)
                del dev

    def test_wrong(self):
        """not existing serial number"""
        with self.assertRaises(swd.stlink.usb.NoDeviceFoundException):
            swd.Swd(serial_no='NONEXISTENT')


class TestReadMem(_TestHw):
    """Reading memory"""

    def test_read_mem32(self):
        """read_mem32 returns bytes"""
        data = self.dev.read_mem32(_hw.FLASH, 8192)
        self.assertIsInstance(data, bytes)
        self.assertEqual(data, self.flash)

    def test_read_mem(self):
        """read_mem"""
        self.assertEqual(self.dev.read_mem(_hw.FLASH, 8192), self.flash)

    def test_read_mem8(self):
        """read_mem8"""
        self.assertEqual(self.dev.read_mem8(_hw.FLASH, 300), self.flash[:300])

    def test_read_mem16(self):
        """read_mem16"""
        self.assertEqual(
            self.dev.read_mem16(_hw.FLASH, 2050), self.flash[:2050])

    def test_iter_mem(self):
        """iter_mem returns chunks"""
        chunks = list(self.dev.iter_mem(_hw.FLASH + 3, 8000))
        self.assertGreater(len(chunks), 1)
        self.assertEqual(b''.join(chunks), self.flash[3:8003])

    def test_unaligned(self):
        """unaligned address and size"""
        for addr in range(4):
            for size in (1, 2, 3, 5, 63, 64, 65, 1023, 1025, 6150):
                with self.subTest(addr=addr, size=size):
                    self.assertEqual(
                        self.dev.read_mem(_hw.FLASH + addr, size),
                        self.flash[addr:addr + size])

    def test_get_mem32(self):
        """get_mem32"""
        self.assertEqual(
            self.dev.get_mem32(_hw.FLASH),
            int.from_bytes(self.flash[:4], 'little'))

    @unittest.skipIf(_hw.INVALID is None, "PYSWD_HW_INVALID is empty")
    def test_invalid_address(self):
        """read from invalid address raises"""
        with self.assertRaises(swd.stlink.StlinkException):
            self.dev.read_mem32(_hw.INVALID, 4)


class TestWriteMem(_TestHw):
    """Writing memory (RAM)"""

    def setUp(self):
        super().setUp()
        self.pattern = bytes((i * 7 + 3) % 256 for i in range(_hw.RAM_SIZE))

    def test_unaligned(self):
        """unaligned address and size"""
        ram = _hw.RAM
        sizes = (1, 3, 4, 63, 64, 65, 1023, 1025, 6996)
        for addr in range(4):
            for size in sizes:
                if addr + size > _hw.RAM_SIZE:
                    continue
                with self.subTest(addr=addr, size=size):
                    self.dev.fill_mem32(ram, [0], _hw.RAM_SIZE)
                    self.dev.write_mem(ram + addr, self.pattern[:size])
                    expected = (
                        bytes(addr) + self.pattern[:size]
                        + bytes(_hw.RAM_SIZE - addr - size))
                    self.assertEqual(
                        self.dev.read_mem(ram, _hw.RAM_SIZE), expected)

    def test_list(self):
        """write_mem with list"""
        self.dev.write_mem(_hw.RAM, [1, 2, 3, 4, 5])
        self.assertEqual(self.dev.read_mem(_hw.RAM, 5), bytes([1, 2, 3, 4, 5]))

    def test_generator(self):
        """write_mem with generator"""
        self.dev.write_mem(_hw.RAM, (i for i in range(10, 20)))
        self.assertEqual(self.dev.read_mem(_hw.RAM, 10), bytes(range(10, 20)))

    def test_write_mem8(self):
        """write_mem8"""
        self.dev.write_mem8(_hw.RAM + 1, self.pattern[:100])
        self.assertEqual(
            self.dev.read_mem8(_hw.RAM + 1, 100), self.pattern[:100])

    def test_write_mem16(self):
        """write_mem16 with bytearray"""
        size = min(2000, _hw.RAM_SIZE)
        self.dev.write_mem16(_hw.RAM, bytearray(self.pattern[:size]))
        self.assertEqual(
            self.dev.read_mem16(_hw.RAM, size), self.pattern[:size])

    def test_write_mem32(self):
        """write_mem32 with memoryview"""
        size = min(4096, _hw.RAM_SIZE)
        self.dev.write_mem32(_hw.RAM, memoryview(self.pattern[:size]))
        self.assertEqual(
            self.dev.read_mem32(_hw.RAM, size), self.pattern[:size])

    def test_fill_mem(self):
        """fill_mem with list"""
        self.dev.fill_mem(_hw.RAM + 1, [5, 6, 7], 200)
        self.assertEqual(
            self.dev.read_mem(_hw.RAM + 1, 200),
            (bytes([5, 6, 7]) * 67)[:200])

    def test_fill_mem8(self):
        """fill_mem8"""
        self.dev.fill_mem8(_hw.RAM, [9], 100)
        self.assertEqual(self.dev.read_mem8(_hw.RAM, 100), bytes([9]) * 100)

    def test_fill_mem16(self):
        """fill_mem16"""
        self.dev.fill_mem16(_hw.RAM, b'\x01\x02', 2050)
        self.assertEqual(
            self.dev.read_mem16(_hw.RAM, 2050), b'\x01\x02' * 1025)

    def test_fill_mem32(self):
        """fill_mem32 with pattern not aligned to size"""
        self.dev.fill_mem32(_hw.RAM, b'\xaa\xbb\xcc', 3000)
        self.assertEqual(
            self.dev.read_mem32(_hw.RAM, 3000), b'\xaa\xbb\xcc' * 1000)

    def test_set_mem32(self):
        """set_mem32"""
        self.dev.set_mem32(_hw.RAM, 0x12345678)
        self.assertEqual(
            self.dev.read_mem(_hw.RAM, 4), bytes([0x78, 0x56, 0x34, 0x12]))


class TestAccessPort(_TestHw):
    """Access ports"""

    def test_explicit_ap0(self):
        """explicit ap=0 is same as default"""
        self.assertEqual(
            self.dev.get_mem32(_hw.CPUID_REG, ap=0), self.cpuid)
        self.assertEqual(
            self.dev.read_mem(_hw.FLASH, 64, ap=0), self.flash[:64])

    @unittest.skipIf(_hw.AP is None, "PYSWD_HW_AP is not set")
    def test_second_ap(self):
        """read through second AP, explicit and default"""
        ap, addr, addr0 = _hw.AP
        value = self.dev.get_mem32(addr0)
        self.dev.open_ap(ap)
        try:
            self.assertEqual(self.dev.get_mem32(addr, ap=ap), value)
            self.assertEqual(
                self.dev.read_mem(addr, 4, ap=ap), value.to_bytes(4, 'little'))
            self.dev.default_ap = ap
            self.assertEqual(self.dev.get_mem32(addr), value)
            # explicit ap=0 is not overridden by default_ap
            self.assertEqual(
                self.dev.get_mem32(_hw.CPUID_REG, ap=0), self.cpuid)
            self.dev.set_mem32(_hw.RAM, 0xcafe0001, ap=0)
            self.assertEqual(self.dev.get_mem32(_hw.RAM, ap=0), 0xcafe0001)
        finally:
            self.dev.default_ap = 0
            self.dev.close_ap(ap)
        self.assertEqual(self.dev.get_mem32(_hw.CPUID_REG), self.cpuid)


class TestCoreRegisters(_TestHw):
    """Core registers through ST-Link commands"""

    def test_get_reg_all(self):
        """get_reg_all and get_reg"""
        regs = self.dev.get_reg_all()
        self.assertGreaterEqual(len(regs), 16)
        self.assertEqual(self.dev.get_reg(15), regs[15])

    def test_set_reg(self):
        """set_reg"""
        self.dev.set_reg(0, 0xdeadbeef)
        self.assertEqual(self.dev.get_reg(0), 0xdeadbeef)
