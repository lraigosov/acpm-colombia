import tempfile
import unittest
import json
import csv
from pathlib import Path
from acpm.__main__ import run, ROOT


class PipelineTests(unittest.TestCase):
    def test_pipeline_reproducible(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            a = run(ROOT/'config/base.json',ROOT/'data',p/'a')
            b = run(ROOT/'config/base.json',ROOT/'data',p/'b')
            self.assertEqual(a,b)
            self.assertAlmostEqual(a['creg_simple_average_cop'],11320,delta=1)
            for f in (p/'a').iterdir():
                self.assertEqual(f.read_bytes(),(p/'b'/f.name).read_bytes())

    def test_alternative_scenario(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            config = json.loads((ROOT/'config/base.json').read_text(encoding='utf-8'))
            config['diesel']['target_cop_gallon'] = config['diesel']['base_cop_gallon']
            config['diesel']['fuel_share'] = .25
            path = p/'alternative.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            result = run(path, ROOT/'data', p/'out')
            self.assertEqual(result['price_change_pct'], 0)
            self.assertEqual(result['operating_change_pct'], 0)
            self.assertEqual(result['corfi_linear_pp'], 0)

    def test_invalid_input_does_not_write_results(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            config = json.loads((ROOT/'config/base.json').read_text(encoding='utf-8'))
            config['household']['price_shocks']['moderate']['food'] = -2
            path = p/'invalid.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            with self.assertRaises(ValueError):
                run(path, ROOT/'data', p/'out')
            self.assertFalse((p/'out').exists())

    def test_source_average_uses_data_not_config_price(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            config = json.loads((ROOT/'config/base.json').read_text(encoding='utf-8'))
            config['diesel']['base_cop_gallon'] = 10000
            path = p/'alternative.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            result = run(path, ROOT/'data', p/'out', source_average=True)
            self.assertEqual(result['base_cop_gallon'], 11320)

    def test_evidence_and_sensitivity_are_explicit(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            run(ROOT/'config/base.json', ROOT/'data', out)
            evidence = json.loads((out/'evidence.json').read_text(encoding='utf-8'))
            self.assertEqual(evidence['household_shocks']['class'], 'user_assumption')
            self.assertEqual(evidence['creg_prices']['class'], 'official_observed_reference')
            rows = (out/'assumption_sensitivity.csv').read_text(encoding='utf-8')
            self.assertIn('secondary_extrapolation', rows)
            self.assertIn('fuel_share', rows)
            with (out/'assumption_sensitivity.csv').open(encoding='utf-8', newline='') as stream:
                historical = next(row for row in csv.DictReader(stream) if row['source_id'] == 'S08')
            self.assertAlmostEqual(float(historical['result']), 4680*.3/1904)
