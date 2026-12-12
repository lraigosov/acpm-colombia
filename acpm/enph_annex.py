"""Extrae participaciones históricas de gasto del Cuadro 14 oficial ENPH."""
import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

URLS = {
    'national': 'https://www.dane.gov.co/files/investigaciones/boletines/enph/total-nacional-enph-2017.xls',
    'regional': 'https://www.dane.gov.co/files/investigaciones/boletines/enph/regiones-enph-2017.xls',
}


def extract(raw):
    try:
        import xlrd
    except ImportError as exc:
        raise RuntimeError('instale requirements-data.txt') from exc
    result = []
    for source, content in raw.items():
        sheet = xlrd.open_workbook(file_contents=content).sheet_by_name('Cuadro 14')
        area = None
        categories = {}
        for index in range(13, sheet.nrows):
            row = sheet.row_values(index)
            label = str(row[0]).strip()
            if not label:
                continue
            if label.startswith(('01 ', '07 ')):
                code = label[:2]
                if code in categories:
                    raise ValueError(f'categoría duplicada: {area} {code}')
                categories[code] = (float(row[5]), float(row[3]))
            elif label.startswith(('Total', 'Cabeceras', 'Centros poblados')) and isinstance(row[5], (int, float)):
                if categories:
                    raise ValueError(f'categorías incompletas: {area}')
                if source == 'national':
                    area = label
                total = float(row[3])
                total_households = float(row[1])
                if total <= 0 or abs(float(row[5])-100) > .01:
                    raise ValueError(f'total ENPH inválido: {area}')
            elif not isinstance(row[5], (int, float)) and label not in ('Clasificación del gasto por división',):
                if categories:
                    if set(categories) != {'01', '07'}:
                        raise ValueError(f'categorías incompletas: {area}')
                    food, transport = categories['01'], categories['07']
                    if abs(food[0]-100*food[1]/total) > .02 or abs(transport[0]-100*transport[1]/total) > .02:
                        raise ValueError(f'participación ENPH inconsistente: {area}')
                    result.append({'area': area, 'food_pct': food[0], 'transport_pct': transport[0],
                                   'other_pct': round(100-food[0]-transport[0], 2),
                                   'households_thousand': total_households,
                                   'current_expenditure_million_cop': total,
                                   'period': '2016-2017', 'basis': 'ENPH_current_expenditure'})
                    categories = {}
                area = label
        if categories:
            if set(categories) != {'01', '07'}:
                raise ValueError(f'categorías incompletas: {area}')
            food, transport = categories['01'], categories['07']
            if abs(food[0]-100*food[1]/total) > .02 or abs(transport[0]-100*transport[1]/total) > .02:
                raise ValueError(f'participación ENPH inconsistente: {area}')
            result.append({'area': area, 'food_pct': food[0], 'transport_pct': transport[0],
                           'other_pct': round(100-food[0]-transport[0], 2),
                           'households_thousand': total_households,
                           'current_expenditure_million_cop': total,
                           'period': '2016-2017', 'basis': 'ENPH_current_expenditure'})
    if len(result) != 10 or result[0]['area'] != 'Total nacional' or len({r['area'] for r in result}) != 10:
        raise ValueError('cobertura de áreas ENPH inesperada')
    return result


def run(out):
    raw = {}
    for key, url in URLS.items():
        with urlopen(Request(url, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'}), timeout=60) as response:
            content = response.read(5_000_001)
        if len(content) > 5_000_000:
            raise ValueError('anexo ENPH demasiado grande')
        raw[key] = content
    rows = extract(raw)
    out.mkdir(parents=True, exist_ok=True)
    for key, content in raw.items():
        (out/f'enph_{key}.xls').write_bytes(content)
    with (out/'enph_category_weights.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(), 'sources': URLS,
              'sha256': {key: hashlib.sha256(content).hexdigest() for key, content in raw.items()},
              'areas': len(rows), 'model_use': 'historical_basket_weights_only'}
    (out/'enph_annex_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def verify(out):
    report = json.loads((out/'enph_annex_manifest.json').read_text(encoding='utf-8'))
    raw = {key: (out/f'enph_{key}.xls').read_bytes() for key in URLS}
    for key, content in raw.items():
        if hashlib.sha256(content).hexdigest() != report['sha256'][key]:
            raise ValueError(f'anexo ENPH modificado: {key}')
    rows = extract(raw)
    with (out/'enph_category_weights.csv').open(encoding='utf-8', newline='') as stream:
        saved = list(csv.DictReader(stream))
    if len(rows) != report['areas'] or [{k: str(v) for k, v in row.items()} for row in rows] != saved:
        raise ValueError('ponderaciones ENPH modificadas')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    print(json.dumps(verify(args.out) if args.verify else run(args.out), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
