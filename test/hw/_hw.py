"""Configuration and helpers for integration tests with real HW

Tests need ST-Link with connected Cortex-M MCU (default values are for
STM32). Tests write only into RAM and core registers, never into FLASH
or option bytes. Firmware in MCU is stopped during tests, after the tests
MCU is reset and firmware runs again.

Run all tests (unit tests and integration tests):
    PYSWD_HW_TEST=1 python -m unittest discover -v

Run only integration tests:
    PYSWD_HW_TEST=1 python -m unittest discover -s test/hw -t . -v

Environment variables:
    PYSWD_HW_TEST       1 to enable integration tests
    PYSWD_HW_SERIAL     ST-Link serial number (needed with more ST-Links)
    PYSWD_HW_NRST       0 when NRST pin is not connected to ST-Link,
                        default is 1 (Nucleo, Discovery boards)
    PYSWD_HW_FLASH      address of FLASH with vector table
                        (default 0x08000000)
    PYSWD_HW_RAM        address of RAM used for write tests
                        (default 0x20000000)
    PYSWD_HW_RAM_SIZE   size of RAM used for write tests (default 4K),
                        bigger RAM tests longer and unaligned transfers
    PYSWD_HW_INVALID    address where reading fails (default 0xA0000000),
                        empty to skip the test
    PYSWD_HW_AP         second access port test in format AP:ADDRESS,
                        value at ADDRESS through AP must be same as value
                        at PYSWD_HW_AP_ADDR0 through AP0 (default: skip)
    PYSWD_HW_AP_ADDR0   address for comparison with PYSWD_HW_AP
    PYSWD_HW_INIT       registers written after connection in format
                        ADDRESS:VALUE[,ADDRESS:VALUE..], e.g. DBGMCU_CR to
                        keep debug working while firmware sleeps

Example for STM32H743 (DBGMCU IDCODE is visible through AP0 and AP2,
DBGMCU_CR enables debug in sleep/stop/standby and debug clocks):
    PYSWD_HW_TEST=1 PYSWD_HW_RAM_SIZE=64K \\
    PYSWD_HW_AP=2:0xE00E1000 PYSWD_HW_AP_ADDR0=0x5C001000 \\
    PYSWD_HW_INIT=0x5C001004:0x00600007 \\
    python -m unittest discover -s test/hw -t . -v
"""

import os
import subprocess
import sys
import unittest
import swd
import swd.cortexm
import swd.stlink.usb

CPUID_REG = 0xE000ED00


def _number(value):
    """Convert number with optional K or M suffix"""
    value = value.strip()
    multiplier = 1
    if value[-1:] in ('K', 'k'):
        multiplier = 1024
        value = value[:-1]
    elif value[-1:] in ('M', 'm'):
        multiplier = 1024 * 1024
        value = value[:-1]
    return int(value, 0) * multiplier


def _env(name, default=None):
    return os.environ.get(name, default)


ENABLED = _env('PYSWD_HW_TEST') == '1'
SERIAL = _env('PYSWD_HW_SERIAL', '')
NRST = _env('PYSWD_HW_NRST', '1') == '1'
FLASH = _number(_env('PYSWD_HW_FLASH', '0x08000000'))
RAM = _number(_env('PYSWD_HW_RAM', '0x20000000'))
RAM_SIZE = _number(_env('PYSWD_HW_RAM_SIZE', '4K'))
INVALID = _env('PYSWD_HW_INVALID', '0xA0000000')
INVALID = _number(INVALID) if INVALID else None
AP = None
if _env('PYSWD_HW_AP'):
    _ap, _addr = _env('PYSWD_HW_AP').split(':')
    AP = (_number(_ap), _number(_addr), _number(_env('PYSWD_HW_AP_ADDR0')))
INIT = [
    tuple(_number(i) for i in reg.split(':'))
    for reg in _env('PYSWD_HW_INIT', '').split(',') if reg.strip()]


def require_hw():
    """Use as setUpModule, skip module without enabled HW tests"""
    if not ENABLED:
        raise unittest.SkipTest("set PYSWD_HW_TEST=1 to run HW tests")


def connect(**kwargs):
    """Connect to target and halt core on reset vector

    With NRST the core is halted before firmware starts, so firmware
    can not sleep or disable SWD pins.

    Return:
        tuple (Swd, CortexM)
    """
    kwargs.setdefault('serial_no', SERIAL)
    dev = swd.Swd(connect_under_reset=NRST, **kwargs)
    cortexm = swd.CortexM(dev)
    if NRST:
        cortexm.hw_reset_halt()
    else:
        cortexm.reset_halt()
    for address, value in INIT:
        dev.set_mem32(address, value)
    return dev, cortexm


def reset_and_run():
    """Use as tearDownModule, reset target, firmware runs again"""
    if not ENABLED:
        return
    dev = swd.Swd(serial_no=SERIAL)
    swd.CortexM(dev).reset()


class HwTestCase(unittest.TestCase):
    """Base class for HW tests, connects to target halted on reset vector

    Attributes:
        dev: Swd instance
        cortexm: CortexM instance
        cpuid: value of CPUID register
        flash: first 8 KB of FLASH
        reset_vector: address of reset handler (without thumb bit)
    """

    def setUp(self):
        self.dev, self.cortexm = connect()
        self.cpuid = self.dev.get_mem32(CPUID_REG)
        self.flash = self.dev.read_mem32(FLASH, 8192)
        self.reset_vector = int.from_bytes(self.flash[4:8], 'little') & ~1

    def tearDown(self):
        self.release()

    def release(self):
        """Close connection, ST-Link can be used by new Swd instance"""
        self.dev = self.cortexm = None


def serial_no():
    """Serial number of used ST-Link"""
    devices = swd.stlink.usb.StlinkUsb._find_all_devices()
    if SERIAL:
        devices = swd.stlink.usb.StlinkUsb._filter_devices(devices, SERIAL)
    return devices[0].serial_no


def cli(*args, timeout=120, connect_under_reset=True):
    """Run pyswd command line tool with selected ST-Link

    Arguments:
        args: command line arguments
        timeout: timeout in seconds
        connect_under_reset: use -R (when NRST is enabled)

    Return:
        tuple (returncode, stdout, stderr)
    """
    opts = []
    if SERIAL:
        opts += ['-s', SERIAL]
    if NRST and connect_under_reset:
        opts.append('-R')
    res = subprocess.run(
        [sys.executable, '-c', 'import swd._app; swd._app.main()',
         *opts, *args],
        capture_output=True, text=True, timeout=timeout, check=False)
    return res.returncode, res.stdout, res.stderr
