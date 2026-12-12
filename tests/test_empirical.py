import json
import unittest
from io import BytesIO
from acpm.empirical import inspect
from acpm.mip import exposure, propagate_fixed_price, diesel_to_sector_shock
from acpm.enph import weighted_quantile


class EmpiricalTests(unittest.TestCase):
    def test_weighted_quantile(self):
        pairs = [(100, 1), (200, 3), (300, 1)]
        self.assertEqual(weighted_quantile(pairs, .5), 200)
    def test_structure_check_does_not_enable_model(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest('openpyxl es dependencia opcional')
        book = openpyxl.Workbook()
        book.active.title = 'Índice'
        book.active['B8'] = 'Matriz insumo producto 2021'
        for name in ('Cuadro 1', 'Cuadro 2', 'Cuadro 3'):
            book.create_sheet(name)
        stream = BytesIO()
        book.save(stream)
        metadata = json.dumps({'study_desc': {'title_statement': {
            'idno': 'DANE-DIMPE-ENPH-2016-2017'}}}).encode()
        self.assertEqual(inspect(metadata, stream.getvalue())['model_use'], 'not_enabled')
        with self.assertRaises(ValueError):
            inspect(b'{}', stream.getvalue())

    def test_mip_exposure_is_accounting_share(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest('openpyxl es dependencia opcional')
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = 'Cuadro 3'
        book.create_sheet('Índice')['B8'] = 'Matriz insumo producto 2021'
        for col in range(3, 43):
            sheet.cell(11, col, str(col))
            sheet.cell(12, col, f'Actividad {col}')
            sheet.cell(14, col, 10)
            sheet.cell(15, col, 5)
            sheet.cell(16, col, 100)
        sheet['A14'], sheet['B14'] = 33, 'Productos de refinación de petróleo'
        sheet['A15'], sheet['B15'] = 6401, 'Servicios de transporte terrestre'
        sheet['B16'] = 'Producción total'
        stream = BytesIO()
        book.save(stream)
        rows = exposure(stream.getvalue())
        self.assertEqual(len(rows), 40)
        self.assertEqual(rows[0]['refined_products_share_pct'], 10)
        self.assertEqual(rows[0]['status'], 'accounting_exposure_not_price_impact')

    def test_fixed_sector_price_propagation(self):
        prices, iterations = propagate_fixed_price(['A', 'B'], [[0, .2], [.5, 0]], 'A', .1)
        self.assertAlmostEqual(prices[0], .1)
        self.assertAlmostEqual(prices[1], .02)
        self.assertGreater(iterations, 0)
        with self.assertRaises(ValueError):
            propagate_fixed_price(['A', 'B'], [[0, .2], [.5, 0]], 'C', .1)

    def test_diesel_share_is_explicit_assumption(self):
        self.assertEqual(diesel_to_sector_shock(40, .25), 10)
        with self.assertRaises(ValueError):
            diesel_to_sector_shock(40, 1.1)
