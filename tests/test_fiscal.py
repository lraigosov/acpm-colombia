import unittest
from acpm.fiscal import fepc_obligation


class FiscalTests(unittest.TestCase):
    def test_gross_obligation_reduction(self):
        result = fepc_obligation(10000, 12000, 15000, 100, 90)
        self.assertEqual(result['baseline_gross_obligation_cop'], 500000)
        self.assertEqual(result['target_gross_obligation_cop'], 270000)
        self.assertEqual(result['gross_obligation_reduction_cop'], 230000)
        self.assertIsNone(result['net_fiscal_saving_cop'])

    def test_target_above_parity(self):
        result = fepc_obligation(10000, 16000, 15000, 100, 100)
        self.assertEqual(result['target_gap_cop_gallon'], 0)
        self.assertEqual(result['gross_obligation_reduction_cop'], 500000)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            fepc_obligation(0, 12000, 15000, 100, 100)
        with self.assertRaises(ValueError):
            fepc_obligation(10000, 12000, 15000, -1, 100)
