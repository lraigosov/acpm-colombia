import unittest
from acpm.enph_microdata import validate_dictionary


class EnphDictionaryTests(unittest.TestCase):
    def test_rejects_quantity_field_as_article(self):
        labels = {'NH_CGDU_P1': 'Nombre del artículo', 'NC2R_CA_P3': 'Nombre del artículo',
                  'P10270': 'Nombre del artículo', 'NH_CGDU_P8': 'Cuánto pagó',
                  'NC2R_CE_P2': 'Nombre del artículo', 'NH_CGPRCFH_P1S1': 'Código de artículo',
                  'NH_CGDUCFH_P1_1': 'Código de artículo', 'NC4_CC_P1_1': 'Nombre del artículo',
                  'NH_CGPUCFH_P1_S1': 'Código de artículo',
                  'NC2R_CA_P7_S1': 'Valor pagado', 'VALOR': 'Cuánto pagó',
                  'NH_CGDU_P9': 'Frecuencia', 'NC2R_CA_P8_S1': 'Frecuencia',
                  'P10270S3': 'Frecuencia'}
        def xml(values):
            return ('<codeBook>' + ''.join(f'<var name="{key}"><labl>{value}</labl></var>'
                                          for key, value in values.items()) +
                    '<txt>Inversiones no son considerados como gastos</txt></codeBook>').encode()
        self.assertEqual(validate_dictionary(xml(labels))['variable_definitions_verified'], 14)
        labels['NC2R_CA_P3'] = 'Cantidad adquirida'
        with self.assertRaises(ValueError):
            validate_dictionary(xml(labels))


if __name__ == '__main__':
    unittest.main()
