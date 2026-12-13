"""Integration tests for pyswd command line tool with real ST-Link and MCU
"""

import time
import unittest
import swd.cortexm
from . import _hw

setUpModule = _hw.require_hw
tearDownModule = _hw.reset_and_run

RAM = _hw.RAM


class _TestCli(_hw.HwTestCase):
    """Base class, reads reference values and releases ST-Link for CLI"""

    def setUp(self):
        super().setUp()
        self.release()
        self.cpuid_line = f"{_hw.CPUID_REG:08x}: {self.cpuid:08x}"

    def cli_ok(self, *args):
        """Run CLI, check exit code and return stdout lines"""
        code, out, err = _hw.cli(*args)
        self.assertEqual(code, 0, err)
        self.assertNotIn('Traceback', err)
        return out.strip().split('\n')


class TestOptions(_TestCli):
    """Command line options"""

    def test_version(self):
        """-V"""
        code, out, _ = _hw.cli('-V')
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith('pyswd '), out)

    def test_help(self):
        """--help"""
        code, out, _ = _hw.cli('--help')
        self.assertEqual(code, 0)
        self.assertIn('dump8', out)
        self.assertIn('reset:hw', out)

    def test_info(self):
        """-ii prints ST-Link version"""
        code, out, err = _hw.cli('-ii', f'dump32:{_hw.CPUID_REG}')
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), self.cpuid_line)
        self.assertIn('ST-Link/V', err)

    def test_quiet(self):
        """-q prints nothing to stderr"""
        code, out, err = _hw.cli('-q', f'dump32:{_hw.CPUID_REG}')
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), self.cpuid_line)
        self.assertEqual(err, '')

    def test_frequency(self):
        """-f"""
        self.assertEqual(
            self.cli_ok('-f', '100000', f'dump32:{_hw.CPUID_REG}'),
            [self.cpuid_line])

    def test_serial(self):
        """-s with end of serial number"""
        self.assertEqual(
            self.cli_ok(
                '-s', _hw.serial_no()[-6:], f'dump32:{_hw.CPUID_REG}'),
            [self.cpuid_line])

    def test_serial_wrong(self):
        """-s with not existing serial number"""
        code, _, err = _hw.cli(
            '-s', 'NONEXISTENT', f'dump32:{_hw.CPUID_REG}')
        self.assertEqual(code, 1)
        self.assertIn('not connected', err)


class TestMemory(_TestCli):
    """Memory actions"""

    def test_set_dump_single(self):
        """set and dump single values"""
        self.assertEqual(self.cli_ok(
            f'set32:{RAM}:0x11223344', f'dump32:{RAM}',
            f'set16:{RAM + 4}:0x5566', f'dump16:{RAM + 4}',
            f'set8:{RAM + 6}:0x77', f'dump8:{RAM + 6}',
            f'set:{RAM + 8}:0xdeadbeef', f'dump:{RAM + 8}'), [
                f'{RAM:08x}: 11223344', f'{RAM + 4:08x}: 5566',
                f'{RAM + 6:08x}: 77', f'{RAM + 8:08x}: deadbeef'])

    def test_set_dump_multi(self):
        """set and dump more values"""
        lines = self.cli_ok(
            f'set8:{RAM + 0x10}:1:2:3:4:5', f'dump8:{RAM + 0x10}:5',
            f'set:{RAM + 0x20}:0xa:0xb:0xc', f'dump:{RAM + 0x20}:3',
            f'set32:{RAM + 0x31}:0x01020304:0x05060708',
            f'dump8:{RAM + 0x31}:8',
            f'set16:{RAM + 0x40}:0x1122:0x3344', f'dump16:{RAM + 0x40}:4')
        self.assertTrue(
            lines[0].startswith(f'{RAM + 0x10:08x}  01 02 03 04 05 '))
        self.assertTrue(lines[1].startswith(f'{RAM + 0x20:08x}  0a 0b 0c '))
        self.assertTrue(lines[2].startswith(
            f'{RAM + 0x31:08x}  04 03 02 01 08 07 06 05 '))
        self.assertTrue(lines[3].startswith(f'{RAM + 0x40:08x}  1122 3344 '))

    def test_fill8(self):
        """fill8 and dump with repeated lines"""
        lines = self.cli_ok(
            f'fill8:{RAM + 0x100}:64:0xaa:0x55', f'dump8:{RAM + 0x100}:64')
        self.assertTrue(
            lines[0].startswith(f'{RAM + 0x100:08x}  aa 55 aa 55'))
        self.assertEqual(lines[1], '*')

    def test_dump32_flash(self):
        """dump32 of FLASH"""
        expected = ' '.join(
            f"{int.from_bytes(self.flash[i:i + 4], 'little'):08x}"
            for i in range(0, 16, 4))
        lines = self.cli_ok(f'dump32:{_hw.FLASH}:32')
        self.assertTrue(lines[0].startswith(f'{_hw.FLASH:08x}  {expected}'))

    def test_dump_flash(self):
        """dump of FLASH"""
        lines = self.cli_ok(f'dump:{_hw.FLASH}:32')
        self.assertTrue(lines[0].startswith(
            f'{_hw.FLASH:08x}  {self.flash[:16].hex(" ")}'))

    def test_dump_big(self):
        """dump 4 KB, -v prints all lines, -vv also end address"""
        lines = self.cli_ok('-v', f'dump8:{_hw.FLASH}:4K')
        self.assertEqual(len(lines), 256)
        lines = self.cli_ok('-vv', f'dump8:{_hw.FLASH}:4K')
        self.assertEqual(lines[-1], f'{_hw.FLASH + 4096:08x}')


class TestCore(_TestCli):
    """Core actions"""

    def test_reg_all(self):
        """reg:all"""
        lines = self.cli_ok('reg:all')
        self.assertEqual(
            [line.split(':')[0] for line in lines],
            swd.cortexm.CortexM.REGISTERS)

    def test_reg_set_get(self):
        """set and get register"""
        lines = self.cli_ok('reg:R2:0x1234', 'reg:R2')
        self.assertEqual(lines, ['R2: 00001234'])

    def test_reset_halt(self):
        """reset:halt"""
        self.assertEqual(
            self.cli_ok('step', 'reset:halt', 'reg:PC'),
            [f'PC: {self.reset_vector:08x}'])

    @unittest.skipUnless(_hw.NRST, "NRST is disabled (PYSWD_HW_NRST=0)")
    def test_reset_hw_halt(self):
        """reset:hw:halt"""
        self.assertEqual(
            self.cli_ok('step', 'reset:hw:halt', 'reg:PC'),
            [f'PC: {self.reset_vector:08x}'])

    @unittest.skipUnless(_hw.NRST, "NRST is disabled (PYSWD_HW_NRST=0)")
    def test_reset_hw(self):
        """reset:hw"""
        code, _, err = _hw.cli('reset:hw')
        self.assertEqual(code, 0, err)
        self.assertIn('Core is running', err)

    def test_step(self):
        """step and step:n"""
        lines = self.cli_ok('step', 'reg:PC', 'step:3', 'reg:PC')
        self.assertEqual(len(set(lines)), 2, lines)

    def test_run(self):
        """run"""
        code, _, err = _hw.cli('run')
        self.assertEqual(code, 0, err)
        self.assertIn('Core is running', err)

    def test_halt(self):
        """halt running core (without connection under reset)"""
        code, _, err = _hw.cli('run')
        self.assertEqual(code, 0, err)
        code, _, err = _hw.cli('halt', connect_under_reset=False)
        self.assertEqual(code, 0, err)
        self.assertIn('Core stay halted', err)

    def test_connect_under_reset(self):
        """-R halts core on reset vector"""
        code, _, err = _hw.cli('run')
        self.assertEqual(code, 0, err)
        self.assertEqual(
            self.cli_ok('reg:PC'), [f'PC: {self.reset_vector:08x}'])

    def test_run_nodebug(self):
        """run:nodebug"""
        code, _, err = _hw.cli('run:nodebug')
        self.assertEqual(code, 0, err)
        self.assertIn('Core is running', err)

    def test_reset(self):
        """reset"""
        code, _, err = _hw.cli('reset')
        self.assertEqual(code, 0, err)

    def test_sleep(self):
        """sleep"""
        start = time.monotonic()
        self.cli_ok('sleep:0.5')
        self.assertGreaterEqual(time.monotonic() - start, 0.5)


class TestErrors(_TestCli):
    """Wrong actions print error without traceback"""

    def test_errors(self):
        """wrong actions and parameters"""
        for args, msg in (
                (['nonsense'], "not implemented"),
                (['dump32'], "no parameters"),
                (['dump32:0xZZ'], "wrong format"),
                ([f'dump32:{RAM}:6'], "aligned"),
                ([f'set8:{RAM}:0x100'], "too big"),
                (['dump32:1:2:3'], "too many"),
                (['run:bad'], "Wrong parameter"),
                (['reset:bad'], "Wrong parameter"),
                (['reg:XX'], "register")):
            with self.subTest(args=args):
                code, _, err = _hw.cli(*args)
                self.assertEqual(code, 1, err)
                self.assertIn(msg, err)
                self.assertNotIn('Traceback', err)
