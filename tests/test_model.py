import unittest
from acpm.model import (price_change, operating_change, break_even_saving,
    inflation_sensitivities, household_cost, fleet_metrics, freight_price_effect)


class ModelTests(unittest.TestCase):
    def test_price(self):
        self.assertAlmostEqual(price_change(11320,16000)*100,41.34275618)

    def test_operating(self):
        self.assertAlmostEqual(operating_change(11320,16000,.4)*100,16.53710247)
        self.assertAlmostEqual(operating_change(11320,16000,.4,.1)*100,10.883392226)

    def test_neutral(self):
        e = break_even_saving(11320,16000)
        self.assertAlmostEqual(e,.2925)
        self.assertAlmostEqual(operating_change(11320,16000,.4,e),0)

    def test_inflation(self):
        v = inflation_sensitivities(11320,16000,.0123,.22,.30)
        self.assertAlmostEqual(v['corfi_linear_pp'],.508515901)
        self.assertAlmostEqual(v['press_low_pp'],1.0296)
        self.assertAlmostEqual(v['press_high_pp'],1.404)

    def test_household(self):
        w = {'food': .30,'transport': .15,'other': .55}
        m = household_cost(2e6,w,{'food': .03,'transport': .05,'other': .005})
        a = household_cost(2e6,w,{'food': .05,'transport': .10,'other': .01})
        self.assertAlmostEqual(m['monthly_extra_cop'],38500)
        self.assertAlmostEqual(a['monthly_extra_cop'],71000)
        self.assertAlmostEqual(a['annualized_extra_cop'],852000)

    def test_zero(self):
        self.assertEqual(operating_change(100,100,.4),0)
        self.assertEqual(break_even_saving(100,80),0)
        self.assertEqual(freight_price_effect(.2,.1,0),0)

    def test_invalid(self):
        for args in [(0,1,.4), (1,0,.4), (1,2,1.1), (1,2,.4,-.1)]:
            with self.assertRaises(ValueError): operating_change(*args)
        with self.assertRaises(ValueError): household_cost(100,{'a': .8},{'a': .1})
        with self.assertRaises(ValueError): household_cost(100,{'a': 1},{'b': .1})
        with self.assertRaises(ValueError): price_change(float('nan'),1)

    def test_fleet(self):
        r = fleet_metrics(11320,16000,500,100000,.1,20e6)
        self.assertAlmostEqual(r['monthly_net_saving_vs_no_efficiency_cop'],800000)
        self.assertAlmostEqual(r['simple_payback_months'],25)
        self.assertAlmostEqual(r['gallons_per_1000_tonne_km_after'],4.5)
        self.assertIsNone(fleet_metrics(1,2,1,1,0,1)['simple_payback_months'])
