"""Combina correlativas oficiales ENPH–IPC y ENPH–CPC sin imputar códigos IPC."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

URL = 'https://www.dane.gov.co/files/sen/nomenclatura/tablasCorrelativas/Correlativa_CCIF2018ACvsIPCvsENPH.xlsx'
CPC_URL = 'https://www.dane.gov.co/files/sen/nomenclatura/tablasCorrelativas/Correlativa_ENPHvsCPCvsCIIUvsLINEAS.xls'


def extract(content, cpc_content):
    try:
        import openpyxl
        import xlrd
    except ImportError as exc:
        raise RuntimeError('instale requirements-data.txt') from exc
    book = openpyxl.load_workbook(BytesIO(content), read_only=True, data_only=True)
    sheet = book['CCIF 2018 A.C. - IPC - ENPH']
    candidates = defaultdict(set)
    for row in sheet.values:
        enph = str(row[12]).strip() if row[12] is not None else ''
        ipc = str(row[7]).strip() if row[7] is not None else ''
        if len(enph) == 8 and enph.isdigit():
            candidates[enph].add(ipc)
    if len(candidates) < 900:
        raise ValueError('cobertura de artículos ENPH inesperada')
    rows = []
    for enph, options in sorted(candidates.items()):
        valid = sorted(code for code in options if len(code) == 8 and code.isdigit())
        status = 'unique' if len(options) == 1 and len(valid) == 1 else 'review_required'
        for ipc in sorted(options):
            rows.append({'enph_article': enph, 'ipc_article': ipc,
                         'enph_division': enph[:2],
                         'status': status})
    cpc_book = xlrd.open_workbook(file_contents=cpc_content)
    cpc_sheet = cpc_book.sheet_by_name('VERS.. MEJORADA')
    cpc_codes = {str(cpc_sheet.cell_value(index, 4)).strip()
                 for index in range(cpc_sheet.nrows)}
    cpc_codes = {code for code in cpc_codes if len(code) == 8 and code.isdigit()}
    if len(cpc_codes) < 1000:
        raise ValueError('cobertura ENPH–CPC inesperada')
    division_only = cpc_codes - set(candidates)
    for enph in sorted(division_only):
        rows.append({'enph_article': enph, 'ipc_article': '',
                     'enph_division': enph[:2], 'status': 'enph_division_only'})
    rows.sort(key=lambda row: (row['enph_article'], row['ipc_article']))
    unique = {r['enph_article'] for r in rows if r['status'] == 'unique'}
    review = {r['enph_article'] for r in rows if r['status'] == 'review_required'}
    if unique & review or len(unique | review) != len(candidates):
        raise ValueError('clasificación de artículos inconsistente')
    return rows, {'enph_articles': len(set(candidates) | cpc_codes), 'unique_articles': len(unique),
                  'review_required_articles': len(review), 'enph_division_only_articles': len(division_only),
                  'source_type': 'classification_crosswalk_not_expenditure'}


def run(out):
    with urlopen(Request(URL, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'}), timeout=60) as response:
        content = response.read(2_000_001)
    if len(content) > 2_000_000:
        raise ValueError('correlativa demasiado grande')
    with urlopen(Request(CPC_URL, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'}), timeout=60) as response:
        cpc_content = response.read(2_000_001)
    if len(cpc_content) > 2_000_000:
        raise ValueError('correlativa ENPH–CPC demasiado grande')
    rows, stats = extract(content, cpc_content)
    out.mkdir(parents=True, exist_ok=True)
    (out/'enph_ipc_crosswalk.xlsx').write_bytes(content)
    (out/'enph_cpc_crosswalk.xls').write_bytes(cpc_content)
    with (out/'enph_ipc_crosswalk.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(), 'source_url': URL,
              'cpc_source_url': CPC_URL,
              'source_sha256': hashlib.sha256(content).hexdigest(),
              'cpc_source_sha256': hashlib.sha256(cpc_content).hexdigest(),
              'csv_sha256': hashlib.sha256((out/'enph_ipc_crosswalk.csv').read_bytes()).hexdigest(), **stats}
    (out/'enph_crosswalk_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def verify(out):
    report = json.loads((out/'enph_crosswalk_manifest.json').read_text(encoding='utf-8'))
    content = (out/'enph_ipc_crosswalk.xlsx').read_bytes()
    cpc_content = (out/'enph_cpc_crosswalk.xls').read_bytes()
    csv_path = out/'enph_ipc_crosswalk.csv'
    if (hashlib.sha256(content).hexdigest() != report['source_sha256'] or
        hashlib.sha256(cpc_content).hexdigest() != report['cpc_source_sha256'] or
        hashlib.sha256(csv_path.read_bytes()).hexdigest() != report['csv_sha256']):
        raise ValueError('correlativa o CSV modificado')
    rows, stats = extract(content, cpc_content)
    with csv_path.open(encoding='utf-8', newline='') as stream:
        saved = list(csv.DictReader(stream))
    if rows != saved or any(report.get(key) != value for key, value in stats.items()):
        raise ValueError('extracción de correlativa inconsistente')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    print(json.dumps(verify(args.out) if args.verify else run(args.out), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
