"""Audita la disponibilidad de ENPH y MIP sin generar impactos no validados."""
import argparse
import csv
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from .mip import exposure

ENPH_METADATA_URL = 'https://microdatos.dane.gov.co/index.php/metadata/export/566/json'
MIP_URL = 'https://www.dane.gov.co/files/operaciones/MIP/anex-MIP-2021.xlsx'
ENPH_FILES_URL = 'https://microdatos.dane.gov.co/index.php/catalog/566/get-microdata'


def download(url, limit=5_000_000):
    with urlopen(Request(url, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'}), timeout=30) as response:
        if response.url != url:
            raise ValueError(f'redirección inesperada: {response.url}')
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError('fuente demasiado grande para esta auditoría')
    return content


def inspect(enph_bytes, mip_bytes):
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError('se requiere requirements-data.txt') from exc
    metadata = json.loads(enph_bytes)
    try:
        study = metadata['study_desc']['title_statement']
    except (KeyError, TypeError) as exc:
        raise ValueError('metadatos ENPH incompletos') from exc
    if 'ENPH-2016-2017' not in study['idno']:
        raise ValueError('identificador ENPH inesperado')
    book = openpyxl.load_workbook(BytesIO(mip_bytes), read_only=True, data_only=True)
    sheets = book.sheetnames
    if not {'Cuadro 1', 'Cuadro 2', 'Cuadro 3'}.issubset(sheets):
        raise ValueError('estructura MIP inesperada')
    if '2021' not in str(book['Índice']['B8'].value):
        raise ValueError('año MIP inesperado')
    return {'enph_id': study['idno'], 'mip_year': 2021, 'mip_sheets': sheets,
            'model_use': 'not_enabled',
            'reason': 'Faltan diseño muestral ENPH, concordancia CPC-COICOP y transmisión calibrada'}


def list_enph_files(page):
    text = html.unescape(page.decode('utf-8', 'replace'))
    matches = re.findall(r"mostrarModal\('([^']+\.zip)'\s*,\s*'(https://microdatos\.dane\.gov\.co/index\.php/catalog/566/download/\d+)\s*'\)", text)
    files = [{'name': name, 'url': url} for name, url in dict.fromkeys(matches)]
    if len(files) < 10 or not any('Viviendas y hogares' in item['name'] for item in files):
        raise ValueError('catálogo de archivos ENPH incompleto')
    return files


def audit(out):
    raw = {'enph_metadata.json': download(ENPH_METADATA_URL), 'mip_2021.xlsx': download(MIP_URL),
           'enph_files_page.html': download(ENPH_FILES_URL)}
    checks = inspect(raw['enph_metadata.json'], raw['mip_2021.xlsx'])
    mip_rows = exposure(raw['mip_2021.xlsx'])
    checks['mip_activity_count'] = len(mip_rows)
    enph_files = list_enph_files(raw['enph_files_page.html'])
    checks['enph_file_count'] = len(enph_files)
    report = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
              'sources': {'enph': ENPH_METADATA_URL, 'enph_files': ENPH_FILES_URL, 'mip': MIP_URL},
              'sha256': {name: hashlib.sha256(content).hexdigest() for name, content in raw.items()},
              'checks': checks}
    out.mkdir(parents=True, exist_ok=True)
    for name, content in raw.items():
        temp = out/(name+'.tmp')
        temp.write_bytes(content)
        temp.replace(out/name)
    (out/'enph_files.json').write_text(json.dumps(enph_files, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    with (out/'mip_exposure.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(mip_rows[0]))
        writer.writeheader()
        writer.writerows(mip_rows)
    (out/'empirical_readiness.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def verify(out):
    report = json.loads((out/'empirical_readiness.json').read_text(encoding='utf-8'))
    raw = {}
    for name, expected in report['sha256'].items():
        content = (out/name).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f'archivo empírico modificado: {name}')
        raw[name] = content
    checks = inspect(raw['enph_metadata.json'], raw['mip_2021.xlsx'])
    checks['enph_file_count'] = len(list_enph_files(raw['enph_files_page.html']))
    checks['mip_activity_count'] = len(exposure(raw['mip_2021.xlsx']))
    if checks != report['checks']:
        raise ValueError('controles empíricos cambiaron respecto al manifiesto')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--verify', action='store_true', help='verifica captura local sin conexión')
    args = parser.parse_args()
    print(json.dumps(verify(args.out) if args.verify else audit(args.out), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
