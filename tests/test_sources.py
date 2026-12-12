import tempfile
import unittest
from pathlib import Path
from acpm.sources import CITIES, parse_creg, parse_dane, parse_ictc, refresh


class SourceTests(unittest.TestCase):
    def test_parse_creg(self):
        rows = ''.join(f'<tr><td>{city}</td><td>16.000</td><td>11.320</td></tr>' for city in CITIES)
        page = '<p>Vigencia 1 de diciembre de 2026</p><table>' + rows + '</table>'
        result = parse_creg(page)
        self.assertEqual(len(result), 13)
        self.assertEqual(result[0]['valid_from'], '2026-12-01')
        self.assertEqual(result[0]['acpm_cop_gallon'], 11320)
        with self.assertRaises(ValueError):
            parse_creg(page.replace('11.320', '0', 1))

    def test_creg_selects_latest_dated_table(self):
        def table(date, price):
            rows = ''.join(f'<tr><td>{n}</td><td>{city}</td><td>16.000</td><td>{price}</td></tr>'
                           for n, city in enumerate(CITIES, 1))
            return f'<table><caption>Precios vigentes a partir del {date}</caption>{rows}</table>'
        page = table('1 de noviembre del 2026', '11.000') + table('1 de diciembre del 2026', '11.320')
        result = parse_creg(page)
        self.assertEqual(result[0]['valid_from'], '2026-12-01')
        self.assertEqual(result[0]['acpm_cop_gallon'], 11320)

    def test_parse_dane(self):
        page = ('<table><tr><td>Alimentos Y Bebidas No Alcohólicas</td>'
                '<td>23,78</td><td>22,24</td><td>15,80</td><td>8,16</td><td>15,05</td></tr>'
                '<tr><td>Transporte</td><td>7,08</td><td>10,07</td><td>13,00</td>'
                '<td>15,12</td><td>12,93</td></tr></table>')
        result = parse_dane(page)
        self.assertEqual(len(result), 5)
        self.assertEqual(result[0]['food_pct'], 23.78)

    def test_failed_refresh_preserves_existing_data(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out/'creg_prices.csv').write_text('original', encoding='utf-8')
            import unittest.mock
            with unittest.mock.patch('acpm.sources.download', return_value=b'<html>invalid</html>'):
                with self.assertRaises(ValueError):
                    refresh(out)
            self.assertEqual((out/'creg_prices.csv').read_text(encoding='utf-8'), 'original')

    def test_parse_ictc_group_weights(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest('openpyxl es dependencia opcional de actualización')
        from io import BytesIO
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(['Grupo', 30000, 'Combustibles', 40.2, 41, 41, 45, 37, 38])
        for code, share in [(40000, 9.8), (50000, 45.2), (60000, 4.8)]:
            sheet.append(['Grupo', code, 'Otro', share, (100-41)/3, (100-41)/3,
                          (100-45)/3, (100-37)/3, (100-38)/3])
        output = BytesIO()
        book.save(output)
        weights = parse_ictc(output.getvalue())
        self.assertEqual(weights[0]['fuel_group_pct'], 40.2)
