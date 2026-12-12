"""Exposición y escenarios de precios MIP 2021, sin atribución exclusiva al ACPM."""
import argparse
import csv
import hashlib
import json
import math
from io import BytesIO
from pathlib import Path


def exposure(mip_bytes):
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError('se requiere requirements-data.txt') from exc
    book = openpyxl.load_workbook(BytesIO(mip_bytes), read_only=True, data_only=True)
    if '2021' not in str(book['Índice']['B8'].value):
        raise ValueError('año MIP distinto de 2021')
    sheet = book['Cuadro 3']
    rows = list(sheet.iter_rows(values_only=True))
    header_codes, header_names = rows[10], rows[11]

    def find_row(predicate, label):
        matches = [row for row in rows if predicate(row)]
        if len(matches) != 1:
            raise ValueError(f'fila MIP {label} ausente o duplicada')
        return matches[0]

    refinery = find_row(lambda r: r[0] == 33 and 'refinación de petróleo' in str(r[1]), 'refinación')
    land_transport = find_row(lambda r: r[0] == 6401 and 'transporte terrestre' in str(r[1]), 'transporte')
    production = find_row(lambda r: r[1] == 'Producción total', 'producción total')
    result = []
    for col in range(2, len(header_codes)):
        code, name = header_codes[col], header_names[col]
        if code is None or not name:
            continue
        denominator = production[col]
        if not isinstance(denominator, (int, float)) or denominator <= 0:
            raise ValueError(f'producción total MIP inválida: {code}')
        refined, transport = refinery[col], land_transport[col]
        if not all(isinstance(value, (int, float)) and value >= 0 for value in (refined, transport)):
            raise ValueError(f'insumos MIP inválidos: {code}')
        if refined > denominator or transport > denominator:
            raise ValueError(f'insumos exceden producción: {code}')
        result.append({'industry_code': str(code), 'industry_name': name.strip(),
                       'refined_products_share_pct': 100*refined/denominator,
                       'land_transport_share_pct': 100*transport/denominator,
                       'mip_year': 2021, 'status': 'accounting_exposure_not_price_impact'})
    if len(result) < 40:
        raise ValueError('demasiadas pocas actividades MIP')
    return result


def technical_coefficients(mip_bytes):
    """A[i][j] = insumo del producto i por unidad de producción j."""
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError('se requiere requirements-data.txt') from exc
    book = openpyxl.load_workbook(BytesIO(mip_bytes), read_only=True, data_only=True)
    if '2021' not in str(book['Índice']['B8'].value):
        raise ValueError('año MIP distinto de 2021')
    sheet = book['Cuadro 3']
    rows = list(sheet.iter_rows(values_only=True))
    codes = [str(value) for value in rows[10][2:70]]
    names = [str(value).strip() for value in rows[11][2:70]]
    product_rows = rows[13:81]
    if len(codes) != 68 or [str(row[0]) for row in product_rows] != codes or len(set(codes)) != 68:
        raise ValueError('códigos de productos y actividades MIP no coinciden')
    production = rows[93]
    coefficients = []
    for row in product_rows:
        coefficients.append([])
        for col in range(2, 70):
            value, denominator = row[col], production[col]
            if not isinstance(value, (int, float)) or not isinstance(denominator, (int, float)):
                raise ValueError('celda MIP no numérica')
            if value < 0 or denominator <= 0:
                raise ValueError('celda MIP fuera de rango')
            coefficients[-1].append(value/denominator)
    if any(sum(coefficients[i][j] for i in range(68)) >= 1 for j in range(68)):
        raise ValueError('columna de insumos MIP iguala o supera producción')
    return codes, names, coefficients


def propagate_fixed_price(codes, coefficients, fixed_code, shock, tolerance=1e-12, max_iterations=10000):
    """Traslado completo de insumos, con precio del sector elegido fijado exógenamente."""
    if not math.isfinite(shock) or shock < -1:
        raise ValueError('shock inválido')
    n = len(codes)
    if fixed_code not in codes or len(coefficients) != n or any(len(row) != n for row in coefficients):
        raise ValueError('matriz o sector inválido')
    fixed = codes.index(fixed_code)
    prices = [0.0] * n
    prices[fixed] = shock
    for iteration in range(1, max_iterations + 1):
        updated = [shock if j == fixed else sum(coefficients[i][j]*prices[i] for i in range(n))
                   for j in range(n)]
        if max(abs(a-b) for a, b in zip(updated, prices)) < tolerance:
            return updated, iteration
        prices = updated
    raise ValueError('el modelo de precios MIP no convergió')


def diesel_to_sector_shock(diesel_price_shock_pct, diesel_share_of_sector):
    """Promedio lineal condicionado a participación de diésel en el sector 33."""
    if not math.isfinite(diesel_price_shock_pct) or diesel_price_shock_pct < -100:
        raise ValueError('shock de diésel inválido')
    if not math.isfinite(diesel_share_of_sector) or not 0 <= diesel_share_of_sector <= 1:
        raise ValueError('participación de diésel inválida')
    return diesel_price_shock_pct * diesel_share_of_sector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True, help='anexo MIP 2021 validado')
    parser.add_argument('--out', type=Path, required=True)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--refinery-shock-pct', type=float,
                        help='shock hipotético del precio de todo el sector de refinación')
    choice.add_argument('--diesel-price-shock-pct', type=float,
                        help='shock del diésel, requiere --diesel-share-of-sector')
    parser.add_argument('--diesel-share-of-sector', type=float,
                        help='participación supuesta del diésel dentro del valor del sector 33, entre 0 y 1')
    args = parser.parse_args()
    if args.diesel_price_shock_pct is not None and args.diesel_share_of_sector is None:
        parser.error('--diesel-price-shock-pct requiere --diesel-share-of-sector')
    if args.refinery_shock_pct is not None and args.diesel_share_of_sector is not None:
        parser.error('--diesel-share-of-sector solo se usa con --diesel-price-shock-pct')
    sector_shock_pct = (args.refinery_shock_pct if args.refinery_shock_pct is not None
                        else diesel_to_sector_shock(args.diesel_price_shock_pct, args.diesel_share_of_sector))
    source = args.input.read_bytes()
    codes, names, coefficients = technical_coefficients(source)
    prices, iterations = propagate_fixed_price(codes, coefficients, '33', sector_shock_pct/100)
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out/'mip_price_proxy.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['sector_code', 'sector_name', 'price_change_pct', 'status'])
        writer.writerows((code, name, 100*price, 'refinery_sector_scenario_not_diesel_estimate')
                         for code, name, price in zip(codes, names, prices))
    report = {'mip_year': 2021, 'input_sha256': hashlib.sha256(source).hexdigest(),
              'sector_count': len(codes),
              'max_intermediate_share_pct': 100*max(sum(coefficients[i][j] for i in range(len(codes)))
                                                     for j in range(len(codes))),
              'fixed_sector_code': '33',
              'fixed_sector_scope': 'Productos de hornos de coque; refinación de petróleo y combustible nuclear',
              'fixed_price_shock_pct': sector_shock_pct,
              'diesel_price_shock_pct': args.diesel_price_shock_pct,
              'diesel_share_of_sector_assumed': args.diesel_share_of_sector,
              'iterations': iterations,
              'assumptions': ['El shock sectorial es uniforme; la participación de diésel es supuesto si se proporciona',
                              'Traslado completo de costos de insumos, demás costos constantes',
                              'Sin rezagos, sustitución ni impuestos adicionales'],
              'interpretation': 'Escenario contable con participación de diésel supuesta, si se proporciona; no impacto identificado del ACPM'}
    (args.out/'mip_price_proxy_metadata.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
