"""Unit tests for cortexm.py
"""

import unittest
import swd.cortexm

CortexM = swd.cortexm.CortexM


class SwdMock:
    """Swd mock with simulated debug registers"""

    def __init__(self, default_ap=0, regrdy=True, halted=True):
        self.default_ap = default_ap
        self.regrdy = regrdy
        self.halted = halted
        self.log = []
        self.core_regs = {i: 0x1000 + i for i in range(19)}
        self.mem = {}

    def get_mem32(self, address):
        """read memory, DHCSR is simulated"""
        self.log.append(('get_mem32', address))
        if address == CortexM.DHCSR_REG:
            # upper half of DHCSR are status bits on read (key on write)
            value = CortexM.DHCSR_DEBUGEN_BIT
            if self.regrdy:
                value |= CortexM.DHCSR_STATUS_REGRDY_BIT
            if self.halted:
                value |= CortexM.DHCSR_STATUS_HALT_BIT
            return value
        return self.mem.get(address, 0)

    def set_mem32(self, address, value):
        """write memory, DCRSR transfers simulated core registers"""
        self.log.append(('set_mem32', address, value))
        self.mem[address] = value
        if address == CortexM.DCRSR_REG:
            reg = value & 0x7f
            if value & CortexM.DCRSR_REGWnR_BIT:
                self.core_regs[reg] = self.mem[CortexM.DCRDR_REG]
            else:
                self.mem[CortexM.DCRDR_REG] = self.core_regs[reg]

    def get_reg(self, reg):
        """read core register with ST-Link command"""
        self.log.append(('get_reg', reg))
        return self.core_regs[reg]

    def set_reg(self, reg, value):
        """write core register with ST-Link command"""
        self.log.append(('set_reg', reg, value))
        self.core_regs[reg] = value

    def get_reg_all(self):
        """ST-Link returns more registers than CortexM.REGISTERS"""
        self.log.append(('get_reg_all',))
        return [self.core_regs[i] for i in range(19)] + [0, 0]

    def assert_nrst(self):
        """mock"""
        self.log.append(('assert_nrst',))

    def release_nrst(self):
        """mock"""
        self.log.append(('release_nrst',))


class TestRegisterNames(unittest.TestCase):
    """Register names and indexes"""

    def test_names(self):
        """register names are mapped to DCRSR REGSEL numbers"""
        self.assertEqual(CortexM._get_reg_index('R0'), 0)
        self.assertEqual(CortexM._get_reg_index('SP'), 13)
        self.assertEqual(CortexM._get_reg_index('PC'), 15)
        self.assertEqual(CortexM._get_reg_index('PSR'), 16)
        self.assertEqual(CortexM._get_reg_index('PSP'), 18)

    def test_lower_case(self):
        """lower case name"""
        self.assertEqual(CortexM._get_reg_index('pc'), 15)

    def test_index(self):
        """index is used as is"""
        self.assertEqual(CortexM._get_reg_index(20), 20)

    def test_unknown(self):
        """unknown register raises"""
        with self.assertRaises(swd.cortexm.CortexMException):
            CortexM._get_reg_index('R13')


class TestRegistersAp0(unittest.TestCase):
    """Core registers on AP0 use ST-Link commands"""

    def setUp(self):
        self.swd = SwdMock()
        self.cortexm = CortexM(self.swd)

    def test_get_reg(self):
        """get_reg"""
        self.assertEqual(self.cortexm.get_reg('PC'), 0x100f)
        self.assertEqual(self.swd.log, [('get_reg', 15)])

    def test_set_reg(self):
        """set_reg"""
        self.cortexm.set_reg('R5', 0x1234)
        self.assertEqual(self.swd.log, [('set_reg', 5, 0x1234)])

    def test_get_reg_all(self):
        """get_reg_all returns only known registers"""
        regs = self.cortexm.get_reg_all()
        self.assertEqual(list(regs), CortexM.REGISTERS)
        self.assertEqual(regs['PSP'], 0x1012)
        self.assertEqual(self.swd.log, [('get_reg_all',)])


class TestRegistersOtherAp(unittest.TestCase):
    """Core registers on other AP use DCRSR/DCRDR"""

    def setUp(self):
        self.swd = SwdMock(default_ap=1)
        self.cortexm = CortexM(self.swd)

    def test_get_reg(self):
        """read: write DCRSR, wait for REGRDY, read DCRDR"""
        self.assertEqual(self.cortexm.get_reg('LR'), 0x100e)
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DCRSR_REG, 14),
            ('get_mem32', CortexM.DHCSR_REG),
            ('get_mem32', CortexM.DCRDR_REG)])

    def test_set_reg(self):
        """write: write DCRDR, write DCRSR with WnR, wait for REGRDY"""
        self.cortexm.set_reg('R3', 0xcafe)
        self.assertEqual(self.swd.core_regs[3], 0xcafe)
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DCRDR_REG, 0xcafe),
            ('set_mem32', CortexM.DCRSR_REG, 3 | CortexM.DCRSR_REGWnR_BIT),
            ('get_mem32', CortexM.DHCSR_REG)])

    def test_get_reg_all(self):
        """get_reg_all reads all registers one by one"""
        regs = self.cortexm.get_reg_all()
        self.assertEqual(list(regs), CortexM.REGISTERS)
        self.assertEqual(
            list(regs.values()), [0x1000 + i for i in range(19)])

    def test_regrdy_timeout(self):
        """REGRDY is not set (core is running), no endless loop"""
        self.swd.regrdy = False
        with self.assertRaises(swd.cortexm.CortexMException):
            self.cortexm.get_reg('R0')


class TestControl(unittest.TestCase):
    """Halt, run, step and reset sequences"""

    def setUp(self):
        self.swd = SwdMock()
        self.cortexm = CortexM(self.swd)

    def test_halt(self):
        """halt"""
        self.cortexm.halt()
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DHCSR_REG, 0xa05f0003)])

    def test_step(self):
        """step"""
        self.cortexm.step()
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DHCSR_REG, 0xa05f0005)])

    def test_run(self):
        """run keeps debug enabled"""
        self.cortexm.run()
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DHCSR_REG, 0xa05f0001)])

    def test_nodebug(self):
        """nodebug disables debug"""
        self.cortexm.nodebug()
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DHCSR_REG, 0xa05f0000)])

    def test_is_halted(self):
        """is_halted reads S_HALT"""
        self.assertTrue(self.cortexm.is_halted())
        self.swd.halted = False
        self.assertFalse(self.cortexm.is_halted())

    def test_reset(self):
        """reset: no vector catch, SYSRESETREQ"""
        self.cortexm.reset()
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DEMCR_REG, 0),
            ('set_mem32', CortexM.AIRCR_REG, 0x05fa0004)])

    def test_reset_halt(self):
        """reset_halt: halt, vector catch, SYSRESETREQ"""
        self.cortexm.reset_halt()
        self.assertEqual(self.swd.log, [
            ('set_mem32', CortexM.DHCSR_REG, 0xa05f0003),
            ('set_mem32', CortexM.DEMCR_REG, 1),
            ('set_mem32', CortexM.AIRCR_REG, 0x05fa0004)])


class TestHwReset(unittest.TestCase):
    """Reset with NRST pin"""

    def setUp(self):
        self.swd = SwdMock()
        self.cortexm = CortexM(self.swd)

    def test_hw_reset(self):
        """vector catch is cleared while NRST is asserted"""
        self.cortexm.hw_reset()
        self.assertEqual(self.swd.log, [
            ('assert_nrst',),
            ('set_mem32', CortexM.DEMCR_REG, 0),
            ('release_nrst',)])

    def test_hw_reset_halt(self):
        """halt and vector catch are set while NRST is asserted"""
        self.cortexm.hw_reset_halt()
        self.assertEqual(self.swd.log, [
            ('assert_nrst',),
            ('set_mem32', CortexM.DHCSR_REG, 0xa05f0003),
            ('set_mem32', CortexM.DEMCR_REG, 1),
            ('release_nrst',),
            ('get_mem32', CortexM.DHCSR_REG)])

    def test_hw_reset_halt_timeout(self):
        """core not halted after reset raises"""
        self.swd.halted = False
        with self.assertRaises(swd.cortexm.CortexMException):
            self.cortexm.hw_reset_halt(timeout=0.05)
