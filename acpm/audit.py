"""Comprueba trazabilidad y alcance de una ejecución antes de difundirla."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(out, config, data, empirical=None, enph=None, enph_annex=None, enph_crosswalk=None,
          enph_microdata=None, enph_incidence=None):
    summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
    evidence = json.loads((out/'evidence.json').read_text(encoding='utf-8'))
    expected = summary['inputs_sha256']
    checks = {
        'config_hash_matches': digest(config) == expected['config'],
        'creg_hash_matches': digest(data/'creg_prices.csv') == expected['creg_prices.csv'],
        'ipc_hash_matches': digest(data/'ipc_weights.csv') == expected['ipc_weights.csv'],
        'evidence_classified': all(evidence[key]['class'] for key in
                                   ('creg_prices', 'ipc_weights', 'target_price',
                                    'fuel_share', 'inflation_coefficients', 'household_shocks')),
    }
    with (out/'assumption_sensitivity.csv').open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    checks['assumptions_varied'] = len(rows) >= 5 and {'assumption', 'secondary_extrapolation'}.issubset(
        {row['evidence'] for row in rows})
    if empirical is not None:
        from .empirical import verify
        report = verify(empirical)
        checks['empirical_sources_verified'] = report['checks']['mip_activity_count'] >= 40
    if enph is not None:
        from .enph import verify
        report = verify(enph)
        checks['enph_households_verified'] = report['valid_households'] >= 10000
    if 'enph_annex_sha256' in summary and enph_annex is None:
        checks['enph_annex_verified'] = False
    if enph_annex is not None:
        from .enph_annex import verify
        report = verify(enph_annex)
        checks['enph_annex_verified'] = report['areas'] == 10 and digest(enph_annex/'enph_category_weights.csv') == summary.get('enph_annex_sha256')
    if enph_crosswalk is not None:
        from .enph_crosswalk import verify
        report = verify(enph_crosswalk)
        checks['enph_crosswalk_verified'] = report['unique_articles'] >= 900
    if enph_microdata is not None:
        from .enph_microdata import verify
        if enph is None or enph_crosswalk is None:
            raise ValueError('la auditoría de microdatos requiere hogares y correlativa ENPH')
        report = verify(enph_microdata, enph/'enph_households.zip', enph_crosswalk/'enph_ipc_crosswalk.csv')
        checks['enph_microdata_structure_verified'] = all(
            section['records'] >= (10000 if name in ('urban_daily', 'rural_weekly', 'less_frequent') else 100)
            and section['unmatched_household_records'] == 0
            for name, section in report['checks'].items())
        checks['enph_supporting_files_verified'] = len(report['supporting_files']) == 6 and all(
            section['records'] > 0 and section['unmatched_household_records'] == 0
            for section in report['supporting_files'].values())
    if enph_incidence is not None:
        from .enph_incidence import verify
        if enph is None or enph_annex is None:
            raise ValueError('la incidencia ENPH requiere hogares y anexos')
        report = verify(enph_incidence, enph/'enph_households.zip',
                        enph_annex/'enph_category_weights.csv', config)
        checks['enph_incidence_scenario_verified'] = report['calibration'] == 'regional_and_national_Cuadro_14_exact'
    result = {'checks': checks, 'scenario_reproducible': all(checks.values()),
              'acpm_specific_empirical_impact_identified': False,
              'missing_inputs': [
                  'Participación del ACPM separada de otros productos del sector 33 con año y valoración compatibles',
                  'Gastos ENPH por categoría y hogar mensualizados, unidos con pesos y validados contra anexos DANE; los anexos agregados ya están disponibles',
                  'Modelo primario de transmisión a IPC con horizonte, controles e incertidumbre',
                  'Paridad, galones, impuestos, pagos y transferencias FEPC conciliados por período para saldo fiscal neto'],
              'reason': 'No se dispone de desglose ACPM del sector de refinación ni de concordancia validada MIP-COICOP-ENPH; coeficientes de inflación sin modelo original.'}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=Path(__file__).resolve().parents[1]/'config/base.json')
    parser.add_argument('--data', type=Path, default=Path(__file__).resolve().parents[1]/'data')
    parser.add_argument('--empirical', type=Path)
    parser.add_argument('--enph', type=Path)
    parser.add_argument('--enph-annex', type=Path)
    parser.add_argument('--enph-crosswalk', type=Path)
    parser.add_argument('--enph-microdata', type=Path)
    parser.add_argument('--enph-incidence', type=Path)
    parser.add_argument('--require-empirical', action='store_true',
                        help='falla si no hay un impacto empírico específico del ACPM identificado')
    args = parser.parse_args()
    result = check(args.out, args.config, args.data, args.empirical, args.enph, args.enph_annex,
                   args.enph_crosswalk, args.enph_microdata, args.enph_incidence)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result['scenario_reproducible']:
        raise SystemExit(1)
    if args.require_empirical and not result['acpm_specific_empirical_impact_identified']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
