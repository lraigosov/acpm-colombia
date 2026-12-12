"""Escenarios distributivos con gasto GCUG y canastas regionales ENPH conciliadas."""
import argparse
import csv
import hashlib
import json
import math
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from io import TextIOWrapper
from pathlib import Path

from .enph import weighted_quantile
from .model import household_cost

REGION_TO_ANNEX = {
    'ATLÁNTICA': 'Caribe', 'BOGOTÁ': 'Bogotá', 'CENTRAL': 'Central',
    'ORIENTAL': 'Oriental', 'PACÍFICA': 'Pacífica', 'SAN ANDRÉS': 'San Andrés',
    'NUEVO DEPARTAMENTOS': 'Capitales de departamentos de la Amazonía y Orinoquía',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def calculate(household_zip, annex_csv, config):
    with annex_csv.open(encoding='utf-8', newline='') as stream:
        annex = {row['area']: row for row in csv.DictReader(stream)}
    if set(REGION_TO_ANNEX.values()) - set(annex) or 'Total nacional' not in annex:
        raise ValueError('áreas regionales ENPH incompletas')
    cfg = json.loads(config.read_text(encoding='utf-8'))
    shocks = cfg['household']['price_shocks']
    areas = defaultdict(list)
    with zipfile.ZipFile(household_zip) as archive:
        with archive.open('Viviendas y hogares.csv') as binary:
            reader = csv.DictReader(TextIOWrapper(binary, encoding='utf-8-sig'), delimiter=';')
            for row in reader:
                region = row['REGION'].strip()
                if region not in REGION_TO_ANNEX:
                    raise ValueError(f'región ENPH inesperada: {region}')
                spending = float(row['GCUG'].strip().replace(',', '.'))
                weight = float(row['FEX_C'].strip().replace(',', '.'))
                if not (math.isfinite(spending) and spending >= 0 and math.isfinite(weight) and weight > 0):
                    raise ValueError('GCUG o FEX_C inválido')
                areas[REGION_TO_ANNEX[region]].append((spending, weight))
    if sum(map(len, areas.values())) != 87201:
        raise ValueError('cobertura de hogares ENPH inesperada')
    national_weight = national_spend = 0.0
    for area, values in areas.items():
        weight = sum(w for _, w in values)
        spend_million = sum(g*w for g, w in values)/1e6
        published = annex[area]
        if abs(weight/1000-float(published['households_thousand'])) > 1e-5:
            raise ValueError(f'hogares no concilian con Cuadro 14: {area}')
        if abs(spend_million-float(published['current_expenditure_million_cop'])) > 1e-5:
            raise ValueError(f'gasto no concilia con Cuadro 14: {area}')
        national_weight += weight
        national_spend += spend_million
    published_national = annex['Total nacional']
    if abs(national_weight/1000-float(published_national['households_thousand'])) > 1e-5 or abs(
        national_spend-float(published_national['current_expenditure_million_cop'])) > 1e-5:
        raise ValueError('total nacional no concilia con Cuadro 14')
    results = []
    for scenario, shock in shocks.items():
        national_pairs = []
        for area, values in sorted(areas.items()):
            row = annex[area]
            weights = {key: float(row[key+'_pct'])/100 for key in ('food', 'transport', 'other')}
            pairs = [(household_cost(g, weights, shock)['monthly_extra_cop'], w) for g, w in values]
            national_pairs.extend(pairs)
            total_w = sum(w for _, w in pairs)
            results.append({'scenario': scenario, 'area': area, 'sample_households': len(values),
                            'weighted_households': total_w,
                            'mean_extra_cop_month': sum(x*w for x, w in pairs)/total_w,
                            'median_extra_cop_month': weighted_quantile(pairs, .5),
                            'p10_extra_cop_month': weighted_quantile(pairs, .1),
                            'p90_extra_cop_month': weighted_quantile(pairs, .9),
                            'weight_source': 'ENPH_2016_2017_Cuadro_14_region',
                            'model_use': 'ecological_scenario_not_individual_basket'})
        total_w = sum(w for _, w in national_pairs)
        results.append({'scenario': scenario, 'area': 'Total nacional', 'sample_households': 87201,
                        'weighted_households': total_w,
                        'mean_extra_cop_month': sum(x*w for x, w in national_pairs)/total_w,
                        'median_extra_cop_month': weighted_quantile(national_pairs, .5),
                        'p10_extra_cop_month': weighted_quantile(national_pairs, .1),
                        'p90_extra_cop_month': weighted_quantile(national_pairs, .9),
                        'weight_source': 'ENPH_2016_2017_Cuadro_14_regions',
                        'model_use': 'ecological_scenario_not_individual_basket'})
    return {'period': '2016-2017', 'household_spending_measure': 'GCUG',
            'calibration': 'regional_and_national_Cuadro_14_exact',
            'limitation': 'Pesos agregados por región asignados a cada hogar; shocks de precios hipotéticos',
            'results': results}


def run(out, household_zip, annex_csv, config):
    report = calculate(household_zip, annex_csv, config)
    report['sha256'] = {'household_zip': digest(household_zip), 'annex_csv': digest(annex_csv),
                        'config': digest(config)}
    report['computed_at_utc'] = datetime.now(timezone.utc).isoformat()
    out.mkdir(parents=True, exist_ok=True)
    (out/'enph_incidence.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def verify(out, household_zip, annex_csv, config):
    report = json.loads((out/'enph_incidence.json').read_text(encoding='utf-8'))
    expected = {'household_zip': digest(household_zip), 'annex_csv': digest(annex_csv), 'config': digest(config)}
    if report['sha256'] != expected:
        raise ValueError('fuentes del escenario ENPH modificadas')
    current = calculate(household_zip, annex_csv, config)
    if any(report.get(key) != value for key, value in current.items()):
        raise ValueError('escenario ENPH inconsistente')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--household-zip', type=Path, required=True)
    parser.add_argument('--annex-csv', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=Path(__file__).resolve().parents[1]/'config/base.json')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    action = verify if args.verify else run
    print(json.dumps(action(args.out, args.household_zip, args.annex_csv, args.config), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
