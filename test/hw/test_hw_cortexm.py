"""Integration tests for swd.CortexM with real ST-Link and MCU
"""

import time
import unittest
import swd
import swd.cortexm
from . import _hw

setUpModule = _hw.require_hw
tearDownModule = _hw.reset_and_run


class TestRegisters(_hw.HwTestCase):
    """Core registers"""

    def test_get_reg_all(self):
        """all registers by name"""
        regs = self.cortexm.get_reg_all()
        self.assertEqual(list(regs), swd.cortexm.CortexM.REGISTERS)
        self.assertEqual(regs['PC'], self.reset_vector)

    def test_get_reg(self):
        """register by name (any case) and by index"""
        pc_value = self.cortexm.get_reg('PC')
        self.assertEqual(pc_value, self.reset_vector)
        self.assertEqual(self.cortexm.get_reg('pc'), pc_value)
        self.assertEqual(self.cortexm.get_reg(15), pc_value)

    def test_set_reg(self):
        """set register"""
        self.cortexm.set_reg('R1', 0x12345678)
        self.assertEqual(self.cortexm.get_reg('R1'), 0x12345678)

    def test_unknown_register(self):
        """unknown register raises"""
        with self.assertRaises(swd.cortexm.CortexMException):
            self.cortexm.get_reg('XX')


class TestControl(_hw.HwTestCase):
    """Halt, run, step and reset"""

    def test_halted_on_reset_vector(self):
        """connect() halts core on reset vector"""
        self.assertTrue(self.cortexm.is_halted())
        self.assertEqual(self.cortexm.get_reg('PC'), self.reset_vector)

    def test_step(self):
        """step changes PC, core stays halted"""
        pcs = []
        for _ in range(5):
            self.cortexm.step()
            pcs.append(self.cortexm.get_reg('PC'))
        self.assertTrue(self.cortexm.is_halted())
        self.assertGreater(len(set(pcs)), 1)

    def test_run_halt(self):
        """run and halt"""
        self.cortexm.run()
        time.sleep(0.1)
        self.assertFalse(self.cortexm.is_halted())
        self.cortexm.halt()
        self.assertTrue(self.cortexm.is_halted())

    def test_nodebug(self):
        """run without debug"""
        self.cortexm.nodebug()
        time.sleep(0.1)
        self.assertFalse(self.cortexm.is_halted())

    def test_reset_halt(self):
        """software reset with halt"""
        self.cortexm.step()
        self.cortexm.reset_halt()
        time.sleep(0.1)
        self.assertTrue(self.cortexm.is_halted())
        self.assertEqual(self.cortexm.get_reg('PC'), self.reset_vector)

    def test_reset(self):
        """software reset, core runs"""
        self.cortexm.reset()
        time.sleep(0.1)
        self.assertFalse(self.cortexm.is_halted())


@unittest.skipUnless(_hw.NRST, "NRST is disabled (PYSWD_HW_NRST=0)")
class TestNrst(_hw.HwTestCase):
    """Reset with NRST pin"""

    def test_hw_reset_halt(self):
        """hardware reset with halt"""
        self.cortexm.step()
        self.cortexm.hw_reset_halt()
        self.assertTrue(self.cortexm.is_halted())
        self.assertEqual(self.cortexm.get_reg('PC'), self.reset_vector)

    def test_hw_reset(self):
        """hardware reset, core runs"""
        self.cortexm.hw_reset()
        time.sleep(0.1)
        self.assertFalse(self.cortexm.is_halted())

    def test_hw_reset_registers(self):
        """NRST really resets core: SP and PC are loaded from vector table"""
        self.cortexm.set_reg('SP', _hw.RAM + 0x100)
        self.cortexm.set_reg('PC', _hw.RAM)
        self.cortexm.hw_reset_halt()
        self.assertEqual(self.cortexm.get_reg('PC'), self.reset_vector)
        self.assertEqual(
            self.cortexm.get_reg('SP'),
            int.from_bytes(self.flash[0:4], 'little'))

    def test_connect_under_reset_sleeping(self):
        """connect under reset works after firmware is running

        Firmware can sleep or disable SWD pins, then normal connection
        does not work, connection under reset must always work.
        """
        self.cortexm.reset()
        self.release()
        time.sleep(0.5)
        dev = swd.Swd(serial_no=_hw.SERIAL, connect_under_reset=True)
        cortexm = swd.CortexM(dev)
        cortexm.hw_reset_halt()
        self.assertEqual(dev.get_mem32(_hw.CPUID_REG), self.cpuid)
        self.assertEqual(cortexm.get_reg('PC'), self.reset_vector)

    def test_pulse_nrst(self):
        """NRST pulse resets MCU, core runs"""
        self.dev.set_mem32(
            swd.cortexm.CortexM.DEMCR_REG,
            swd.cortexm.CortexM.DEMCR_RUN_AFTER_RESET)
        self.dev.pulse_nrst()
        time.sleep(0.1)
        self.assertFalse(self.cortexm.is_halted())
