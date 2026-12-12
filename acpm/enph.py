"""Resumen histórico de gasto ENPH 2016-2017, independiente del shock ACPM."""
import argparse
import csv
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from io import BytesIO, TextIOWrapper
from pathlib import Path
from urllib.request import Request, urlopen

HOUSEHOLDS_URL = 'https://microdatos.dane.gov.co/index.php/catalog/566/download/10156'
CSV_NAME = 'Viviendas y hogares.csv'


def weighted_quantile(pairs, fraction):
    target = sum(weight for _, weight in pairs) * fraction
    running = 0
    for value, weight in sorted(pairs):
        running += weight
        if running >= target:
            return value
    raise ValueError('sin observaciones válidas')


def summarize(content):
    with zipfile.ZipFile(BytesIO(content)) as archive:
        if CSV_NAME not in archive.namelist():
            raise ValueError('CSV de hogares ENPH ausente')
        with archive.open(CSV_NAME) as binary:
            reader = csv.DictReader(TextIOWrapper(binary, encoding='utf-8-sig'), delimiter=';')
            required = {'DIRECTORIO', 'SECUENCIA_ENCUESTA', 'REGION', 'FEX_C', 'GTUG', 'PERIODO'}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError('columnas ENPH incompletas')
            pairs, periods, keys, regions = [], set(), set(), {}
            excluded = 0
            for row in reader:
                key = (row['DIRECTORIO'], row['SECUENCIA_ENCUESTA'])
                if key in keys:
                    raise ValueError(f'hogar ENPH duplicado: {key}')
                keys.add(key)
                periods.add(row['PERIODO'])
                try:
                    spending = float(row['GTUG'].strip().replace(',', '.'))
                    weight = float(row['FEX_C'].strip().replace(',', '.'))
                except ValueError:
                    excluded += 1
                    continue
                if not (spending >= 0 and weight > 0 and spending < float('inf') and weight < float('inf')):
                    excluded += 1
                    continue
                pairs.append((spending, weight))
                regions.setdefault(row['REGION'].strip(), []).append((spending, weight))
    if len(pairs) < 10000 or any(not p.startswith(('2016', '2017')) for p in periods):
        raise ValueError('cobertura ENPH inesperada')
    total_weight = sum(weight for _, weight in pairs)
    mean = sum(value * weight for value, weight in pairs) / total_weight
    regional = {name: {'sample_households': len(values),
                       'weighted_mean_cop_month': sum(v*w for v, w in values)/sum(w for _, w in values),
                       'weighted_median_cop_month': weighted_quantile(values, .5)}
                for name, values in sorted(regions.items()) if name and len(values) >= 100}
    return {'period': '2016-2017', 'measure': 'GTUG: gasto total mensual de la unidad de gasto',
            'weight': 'FEX_C', 'valid_households': len(pairs), 'excluded_households': excluded,
            'weighted_mean_cop_month': mean,
            'weighted_median_cop_month': weighted_quantile(pairs, .5),
            'weighted_p10_cop_month': weighted_quantile(pairs, .1),
            'weighted_p90_cop_month': weighted_quantile(pairs, .9),
            'by_region': regional,
            'model_use': 'historical_reference_only'}


def run(out):
    request = Request(HOUSEHOLDS_URL, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'})
    with urlopen(request, timeout=60) as response:
        content = response.read(25_000_001)
    if len(content) > 25_000_000:
        raise ValueError('ZIP de hogares excede 25 MB')
    report = summarize(content)
    report.update({'source_url': HOUSEHOLDS_URL,
                   'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
                   'source_sha256': hashlib.sha256(content).hexdigest()})
    out.mkdir(parents=True, exist_ok=True)
    (out/'enph_households.zip').write_bytes(content)
    (out/'enph_household_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def verify(out):
    report = json.loads((out/'enph_household_summary.json').read_text(encoding='utf-8'))
    content = (out/'enph_households.zip').read_bytes()
    if hashlib.sha256(content).hexdigest() != report['source_sha256']:
        raise ValueError('ZIP ENPH modificado')
    current = summarize(content)
    for key, value in current.items():
        if report.get(key) != value:
            raise ValueError(f'resultado ENPH inconsistente: {key}')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true', help='repite controles sin conexión')
    args = parser.parse_args()
    print(json.dumps(verify(args.out) if args.verify else run(args.out), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
