import json
import tempfile
import unittest
from pathlib import Path
from acpm.__main__ import ROOT, run
from acpm.audit import check


class AuditTests(unittest.TestCase):
    def test_reproducible_scenario_does_not_claim_empirical_impact(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root/'config.json'
            config.write_bytes((ROOT/'config/base.json').read_bytes())
            out = root/'out'
            run(config, ROOT/'data', out)
            report = check(out, config, ROOT/'data')
            self.assertTrue(report['scenario_reproducible'])
            self.assertFalse(report['acpm_specific_empirical_impact_identified'])
            data = json.loads(config.read_text())
            data['diesel']['target_cop_gallon'] = 17000
            config.write_text(json.dumps(data))
            self.assertFalse(check(out, config, ROOT/'data')['scenario_reproducible'])
