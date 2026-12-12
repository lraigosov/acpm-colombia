"""Genera resultados CSV/JSON reproducibles sin dependencias externas."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from .model import (price_change, operating_change, break_even_saving, inflation_sensitivities,
                    household_cost, freight_price_effect, fleet_metrics, nonnegative, positive, fraction)

ROOT = Path(__file__).resolve().parents[1]


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows([{k: round(v, 8) if isinstance(v, float) else v for k, v in r.items()} for r in rows])


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_inputs(c, data):
    manifest_path = data/'source_manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for name, expected in manifest['sha256'].items():
            if sha(data/name) != expected:
                raise ValueError(f'archivo de fuente modificado: {name}')
    d, i, h, fl = (c[k] for k in ('diesel', 'inflation', 'household', 'fleet'))
    p0, p1 = d['base_cop_gallon'], d['target_cop_gallon']
    operating_change(p0, p1, d['fuel_share'])
    for p in d['price_grid_cop']:
        positive(p, 'precio de la grilla')
    for e in d['fuel_savings_rates']:
        fraction(e, 'reducción de consumo')
    inflation_sensitivities(p0, p1, i['corfi_pp_per_percent'],
                            i['press_pp_per_1000_low'], i['press_pp_per_1000_high'])
    nonnegative(i['corfi_reported_closure_pp'], 'efecto reportado')
    positive(i['corfi_reported_horizon_months'], 'horizonte reportado')
    nonnegative(i['mhcp_2024_reported_pp'], 'efecto MHCP 2024')
    positive(i['mhcp_2024_price_change_cop'], 'ajuste MHCP 2024')
    if len(i['legacy_rounded_pp']) != 2:
        raise ValueError('se requieren dos efectos redondeados')
    for effect in i['legacy_rounded_pp']:
        nonnegative(effect, 'efecto redondeado')
    budgets = h['budget_grid_cop'] + [h['monthly_budget_cop']]
    for budget in budgets:
        nonnegative(budget, 'presupuesto')
    if not h['price_shocks']:
        raise ValueError('se requiere al menos un escenario de canasta')
    for shocks in h['price_shocks'].values():
        household_cost(h['monthly_budget_cop'], h['example_weights'], shocks)
    fleet_metrics(p0, p1, fl['monthly_gallons'], fl['monthly_tonne_km'],
                  fl['efficiency_rate'], fl['investment_cop'], fl['extra_monthly_maintenance_cop'])
    for share in c['freight']['logistic_price_shares']:
        for transfer in c['freight']['pass_through_rates']:
            freight_price_effect(0, share, transfer)
    for share in c.get('sensitivity', {}).get('fuel_shares', [d['fuel_share']]):
        fraction(share, 'participación combustible de sensibilidad')
    cities = read_csv(data/'creg_prices.csv')
    groups = read_csv(data/'ipc_weights.csv')
    if not cities or not groups:
        raise ValueError('los archivos de datos deben tener registros')
    for row in cities:
        positive(float(row['acpm_cop_gallon']), 'precio por ciudad')
    for row in groups:
        food = fraction(float(row['food_pct']) / 100, 'ponderación alimentos')
        transport = fraction(float(row['transport_pct']) / 100, 'ponderación transporte')
        if food + transport > 1:
            raise ValueError('ponderaciones alimentos y transporte exceden 100%')
    return cities, groups


def run(config, data, out, source_average=False, enph_annex=None):
    c = json.loads(config.read_text(encoding='utf-8'))
    city_rows, ipc_rows = validate_inputs(c, data)
    d, i, h, fl = (c[k] for k in ('diesel', 'inflation', 'household', 'fleet'))
    p0, p1, w = (d[k] for k in ('base_cop_gallon', 'target_cop_gallon', 'fuel_share'))
    source_mean = sum(float(r['acpm_cop_gallon']) for r in city_rows)/len(city_rows)
    if source_average:
        p0 = round(source_mean)
    ip = lambda p: inflation_sensitivities(p0, p, i['corfi_pp_per_percent'], i['press_pp_per_1000_low'], i['press_pp_per_1000_high'])
    out.mkdir(parents=True, exist_ok=True)
    base_cost = operating_change(p0, p1, w)
    summary = {'cutoff': c['cutoff'], 'status': 'escenario hipotético; no pronóstico',
               'base_cop_gallon': p0, 'target_cop_gallon': p1, 'price_increase_cop': p1-p0,
               'price_change_pct': 100*price_change(p0,p1), 'operating_change_pct': 100*base_cost,
               'operating_change_10pct_efficiency_pct': 100*operating_change(p0,p1,w,.1),
               'break_even_fuel_saving_pct': 100*break_even_saving(p0,p1), **ip(p1),
               'corfi_reported_closure_pp': i['corfi_reported_closure_pp'],
               'corfi_reported_horizon_months': i['corfi_reported_horizon_months'],
               'fleet_illustrative': fleet_metrics(p0,p1,fl['monthly_gallons'],fl['monthly_tonne_km'],fl['efficiency_rate'],fl['investment_cop'],fl['extra_monthly_maintenance_cop']),
               'inputs_sha256': {'config': sha(config), 'ipc_weights.csv': sha(data/'ipc_weights.csv'), 'creg_prices.csv': sha(data/'creg_prices.csv')}}
    summary['creg_simple_average_cop'] = source_mean
    if source_average:
        summary['base_price_method'] = 'promedio simple de 13 ciudades CREG redondeado al peso'
    manifest_path = data/'source_manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        summary['official_source_urls'] = manifest['sources']
        summary['official_source_sha256'] = {k: v for k, v in manifest['sha256'].items() if k.endswith(('.html', '.xlsx'))}
        summary['source_retrieved_at_utc'] = manifest['retrieved_at_utc']
        summary['creg_valid_from'] = city_rows[0]['valid_from']
        ictc_path = data/'ictc_fuel_weights.csv'
        if ictc_path.exists():
            summary['ictc_fuel_group_pct_by_axles'] = {
                row['vehicle_axles']: float(row['fuel_group_pct']) for row in read_csv(ictc_path)}
            summary['ictc_note'] = 'Combustibles incluye ACPM, gasolina y gas; no equivale a participación exclusiva del diésel.'
            write_csv(out/'fuel_share_comparison.csv', [
                {'basis': 'configuracion', 'vehicle_axles': 'no_aplica', 'fuel_share_pct': 100*w,
                 'operating_change_pct': 100*base_cost},
                *[{'basis': 'ICTC_combustibles_proxy', 'vehicle_axles': axles,
                   'fuel_share_pct': share,
                   'operating_change_pct': 100*operating_change(p0, p1, share/100)}
                  for axles, share in summary['ictc_fuel_group_pct_by_axles'].items()]])
    write_csv(out/'city_sensitivity.csv', [dict(city=r['city'], base_cop=float(r['acpm_cop_gallon']), target_cop=p1,
        price_change_pct=100*price_change(float(r['acpm_cop_gallon']),p1), operating_change_pct=100*operating_change(float(r['acpm_cop_gallon']),p1,w)) for r in city_rows])
    write_csv(out/'price_sensitivity.csv', [dict(target_cop=p, price_change_pct=100*price_change(p0,p),
        operating_change_pct=100*operating_change(p0,p,w), break_even_saving_pct=100*break_even_saving(p0,p), **ip(p)) for p in sorted(set(d['price_grid_cop']+[p1]))])
    write_csv(out/'efficiency_sensitivity.csv', [dict(saving_pct=100*e, operating_change_pct=100*operating_change(p0,p1,w,e)) for e in d['fuel_savings_rates']])
    # IPC macro y escenarios de canasta son alternativas: NO se suman.
    pp = {**ip(p1), 'legacy_rounded_low_pp': i['legacy_rounded_pp'][0], 'legacy_rounded_high_pp': i['legacy_rounded_pp'][1]}
    macro = []
    for b in sorted(set(h['budget_grid_cop']+[h['monthly_budget_cop']])):
        nonnegative(b,'presupuesto')
        for method, effect in pp.items():
            macro.append(dict(budget_cop=b, method=method, impact_pp=effect,
                monthly_extra_cop=b*effect/100, annualized_extra_cop=b*effect/100*12))
    write_csv(out/'household_macro.csv', macro)
    groups = {'ejemplo_expuesto': h['example_weights']}
    for r in ipc_rows:
        food, transport = float(r['food_pct'])/100, float(r['transport_pct'])/100
        groups[r['group']] = {'food': food, 'transport': transport, 'other': 1-food-transport}
    if enph_annex is not None:
        from .enph_annex import verify
        verify(enph_annex)
        for r in read_csv(enph_annex/'enph_category_weights.csv'):
            food, transport = float(r['food_pct'])/100, float(r['transport_pct'])/100
            groups['ENPH 2016-2017: '+r['area']] = {
                'food': food, 'transport': transport, 'other': 1-food-transport}
        summary['enph_annex_sha256'] = sha(enph_annex/'enph_category_weights.csv')
        summary['enph_annex_use'] = 'ponderaciones históricas de gasto corriente; shocks de precios hipotéticos'
    detailed = []
    for b in sorted(set(h['budget_grid_cop']+[h['monthly_budget_cop']])):
        for group, weights in groups.items():
            for scenario, shocks in h['price_shocks'].items():
                detailed.append(dict(group=group, scenario=scenario, budget_cop=b,
                    **household_cost(b,weights,shocks)))
    write_csv(out/'household_baskets.csv', detailed)
    summary['household_example'] = {s: household_cost(h['monthly_budget_cop'], h['example_weights'], shocks) for s, shocks in h['price_shocks'].items()}
    write_csv(out/'product_sensitivity.csv', [dict(logistics_share_pct=100*l,pass_through_pct=100*t,
        product_price_change_pct=100*freight_price_effect(base_cost,l,t)) for l in c['freight']['logistic_price_shares'] for t in c['freight']['pass_through_rates']])
    fuel_grid = sorted(set(c.get('sensitivity', {}).get('fuel_shares', []) + [w]))
    sensitivity = [dict(indicator='operating_change_pct', input_name='fuel_share',
                        input_value=share, result=100*operating_change(p0,p1,share),
                        evidence='assumption', source_id='config') for share in fuel_grid]
    sensitivity += [dict(indicator='inflation_impact_pp', input_name='coefficient_pp_per_1000_cop',
                         input_value=beta, result=(p1-p0)/1000*beta,
                         evidence='secondary_extrapolation', source_id='S02')
                    for beta in (i['press_pp_per_1000_low'], i['press_pp_per_1000_high'])]
    sensitivity.append(dict(indicator='inflation_impact_pp', input_name='coefficient_pp_per_percent',
                            input_value=i['corfi_pp_per_percent'],
                            result=100*price_change(p0,p1)*i['corfi_pp_per_percent'],
                            evidence='secondary_extrapolation', source_id='S04'))
    sensitivity.append(dict(indicator='inflation_impact_pp', input_name='mhcp_2024_context_pp_per_1000_cop',
                            input_value=i['mhcp_2024_reported_pp']*1000/i['mhcp_2024_price_change_cop'],
                            result=(p1-p0)*i['mhcp_2024_reported_pp']/i['mhcp_2024_price_change_cop'],
                            evidence='official_historical_context_not_comparable', source_id='S08'))
    for scenario, shocks in h['price_shocks'].items():
        sensitivity.append(dict(indicator='household_extra_cop_month', input_name='basket_shock_scenario',
                                input_value=scenario,
                                result=household_cost(h['monthly_budget_cop'],h['example_weights'],shocks)['monthly_extra_cop'],
                                evidence='assumption', source_id='config'))
    write_csv(out/'assumption_sensitivity.csv', sensitivity)
    evidence = {
        'creg_prices': {'class': 'official_observed_reference', 'source_id': 'S01',
                        'limitation': 'Referencia de 13 ciudades; no promedio nacional ponderado por ventas'},
        'ipc_weights': {'class': 'official_methodological_weight', 'source_id': 'S03',
                        'limitation': 'Ponderadores metodológicos de 2019; no gasto individual actual'},
        'ictc_fuel_group': {'class': 'official_methodological_weight', 'source_id': 'S05',
                            'limitation': 'Incluye ACPM, gasolina y gas natural'},
        'target_price': {'class': 'hypothetical_scenario', 'source_id': 'S02'},
        'fuel_share': {'class': 'secondary_estimate_and_user_assumption', 'source_id': 'S02'},
        'inflation_coefficients': {'class': 'secondary_estimate', 'source_id': 'S02/S04',
                                   'limitation': 'Sin modelos originales ni intervalos de confianza'},
        'mhcp_2024_impact': {'class': 'official_historical_context', 'source_id': 'S08',
                             'limitation': 'Otra medida y horizonte; extrapolación ilustrativa, no validación del escenario 2026'},
        'household_shocks': {'class': 'user_assumption', 'source_id': 'config'},
        'fleet_and_freight_parameters': {'class': 'user_assumption', 'source_id': 'config'},
        'calculated_outputs': {'class': 'deterministic_scenario_result',
                               'limitation': 'Resultados condicionales a los supuestos; no estimaciones causales'}
    }
    if enph_annex is not None:
        evidence['enph_annex_weights'] = {'class': 'official_historical_expenditure_weight',
                                          'source_id': 'DANE_ENPH_Cuadro_14',
                                          'limitation': 'Gasto corriente 2016-2017; no ponderación IPC actual ni shock ACPM observado'}
    (out/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--config', type=Path, default=ROOT/'config/base.json')
    ap.add_argument('--data', type=Path, default=ROOT/'data')
    ap.add_argument('--out', type=Path, default=ROOT/'outputs')
    ap.add_argument('--refresh', action='store_true', help='descarga fuentes oficiales en OUT/inputs')
    ap.add_argument('--source-average', action='store_true', help='usa el promedio CREG descargado como precio base')
    ap.add_argument('--creg-url', default=None, help='circular CREG específica para --refresh')
    ap.add_argument('--enph-annex', type=Path, help='directorio de anexos ENPH descargados y verificables')
    args = ap.parse_args()
    data = args.data
    if args.refresh:
        from .sources import refresh, CREG_URL
        data = args.out/'inputs'
        refresh(data, creg_url=args.creg_url or CREG_URL)
    s = run(args.config,data,args.out,source_average=args.source_average,enph_annex=args.enph_annex)
    print(json.dumps(s,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
