"""Audita llaves y códigos de tres archivos de compras ENPH, sin sumar montos."""
import argparse
import csv
import hashlib
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from io import TextIOWrapper
from pathlib import Path
from urllib.request import Request, urlopen

FILES = {
    'urban_daily': ('9859', 'Gastos diarios Urbanos.txt', '\t', 'NH_CGDU_P1'),
    'rural_weekly': ('9856', 'Gastos semanales Rurales.csv', ';', 'NC2R_CA_P3'),
    'less_frequent': ('9860', 'Gastos menos frecuentes - Articulos.txt', '\t', 'P10270'),
    'rural_personal': ('9852', 'Gastos personales Rural.csv', ';', 'NC2R_CE_P2'),
    'rural_prepared': ('9853', 'Gastos semanales Rural - Comidas preparadas fuera del hogar.csv', ';', 'NH_CGPRCFH_P1S1'),
    'urban_prepared': ('9854', 'Gastos diarios del hogar Urbano - Comidas preparadas fuera del hogar.csv', ';', 'NH_CGDUCFH_P1_1'),
    'rural_personal_prepared': ('9855', 'Gastos personales Rural - Comidas preparadas fuera del Hogar.csv', ';', 'NC2R_CA_P3'),
    'urban_personal': ('9861', 'Gastos diarios personales Urbano.csv', ';', 'NC4_CC_P1_1'),
    'urban_personal_prepared': ('12973', 'Gastos personales Urbano - Comidas preparadas fuera del hogar.csv', ';', 'NH_CGPUCFH_P1_S1'),
}
SUPPORT_FILES = {
    'rural_chapter_c': ('9850', 'Gastos semanales Rural - Capitulo C.csv', ';'),
    'urban_chapter_c': ('9851', 'Gastos diarios Urbano - Capitulo C.txt', '\t'),
    'rural_markets': ('9858', 'Gastos semanales Rurales - Mercados.csv', ';'),
    'urban_markets': ('9865', 'Gastos diarios Urbanos - Mercados.csv', ';'),
    'less_frequent_payment': ('12972', 'Gastos menos frecuentes - Medio de pago.csv', ';'),
    'persons': ('10155', 'Caracteristicas generales personas.csv', ';'),
}
DDI_URL = 'https://microdatos.dane.gov.co/index.php/metadata/export/566/ddi'


def validate_dictionary(content):
    root = ET.fromstring(content)
    labels = {}
    for var in root.iter():
        if not var.tag.endswith('var'):
            continue
        label = next((' '.join(node.itertext()).strip() for node in var if node.tag.endswith('labl')), '')
        if label:
            labels.setdefault(var.attrib.get('name'), set()).add(label.casefold())
    expected = {'NH_CGDU_P1': 'artículo', 'NC2R_CA_P3': 'artículo', 'P10270': 'artículo',
                'NC2R_CE_P2': 'artículo', 'NH_CGPRCFH_P1S1': 'código',
                'NH_CGDUCFH_P1_1': 'código', 'NC4_CC_P1_1': 'artículo',
                'NH_CGPUCFH_P1_S1': 'código',
                'NH_CGDU_P8': 'pagó', 'NC2R_CA_P7_S1': 'valor', 'VALOR': 'pagó',
                'NH_CGDU_P9': 'frecuencia', 'NC2R_CA_P8_S1': 'frecuencia', 'P10270S3': 'frecuencia'}
    for name, keyword in expected.items():
        if not any(keyword in label for label in labels.get(name, ())):
            raise ValueError(f'definición DDI inesperada: {name}')
    if 'no son considerados como gastos' not in ET.tostring(root, encoding='unicode').casefold():
        raise ValueError('exclusión de inversiones ausente del diccionario DDI')
    return {'variable_definitions_verified': len(expected), 'investment_exclusion_documented': True}


def household_ids(household_zip):
    with zipfile.ZipFile(household_zip) as archive:
        with archive.open('Viviendas y hogares.csv') as binary:
            reader = csv.DictReader(TextIOWrapper(binary, encoding='utf-8-sig'), delimiter=';')
            ids = [row['DIRECTORIO'].strip() for row in reader]
    if len(ids) < 80000 or len(ids) != len(set(ids)):
        raise ValueError('DIRECTORIO de hogares ausente o duplicado')
    return set(ids)


def classify(crosswalk_csv):
    mapping = {}
    with crosswalk_csv.open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            code = row['enph_article']
            current = mapping.get(code)
            if current and current != row['status']:
                raise ValueError('estado inconsistente de artículo ENPH')
            mapping[code] = row['status']
    return mapping


def inspect(files, households, mapping):
    report = {}
    for name, (download_id, member, delimiter, code_field) in FILES.items():
        counts = Counter()
        unresolved = Counter()
        seen = set()
        with zipfile.ZipFile(files[name]) as archive:
            if member not in archive.namelist():
                raise ValueError(f'archivo ENPH ausente: {member}')
            with archive.open(member) as binary:
                reader = csv.DictReader(TextIOWrapper(binary, encoding='utf-8-sig'), delimiter=delimiter)
                if not {'DIRECTORIO', code_field}.issubset(reader.fieldnames or []):
                    raise ValueError(f'columnas ENPH incompletas: {name}')
                for row in reader:
                    counts['records'] += 1
                    directory = row['DIRECTORIO'].strip()
                    if directory not in households:
                        counts['unmatched_household_records'] += 1
                    else:
                        seen.add(directory)
                    code = row[code_field].strip()
                    if not code:
                        counts['blank_article_records'] += 1
                    elif code in mapping:
                        counts[mapping[code]+'_article_records'] += 1
                    elif name == 'less_frequent' and re.fullmatch(r'inv\d{2}', code.casefold()):
                        counts['investment_records'] += 1
                    else:
                        counts['unlisted_article_records'] += 1
                        unresolved[code] += 1
        if counts['records'] < (10000 if name in ('urban_daily', 'rural_weekly', 'less_frequent') else 100):
            raise ValueError(f'pocos registros ENPH: {name}')
        report[name] = {'records': counts['records'], 'matched_households': len(seen),
                        'unmatched_household_records': counts['unmatched_household_records'],
                        'unique_article_records': counts['unique_article_records'],
                        'review_required_article_records': counts['review_required_article_records'],
                        'enph_division_only_article_records': counts['enph_division_only_article_records'],
                        'investment_records': counts['investment_records'],
                        'unlisted_article_records': counts['unlisted_article_records'],
                        'unlisted_code_counts': dict(sorted(unresolved.items())),
                        'blank_article_records': counts['blank_article_records'],
                        'interpretation': 'structure_and_crosswalk_coverage_only'}
    return report


def inspect_support(files, households):
    report = {}
    for name, (_, member, delimiter) in SUPPORT_FILES.items():
        count = unmatched = 0
        seen = set()
        with zipfile.ZipFile(files[name]) as archive:
            if member not in archive.namelist():
                raise ValueError(f'archivo ENPH ausente: {member}')
            with archive.open(member) as binary:
                reader = csv.DictReader(TextIOWrapper(binary, encoding='utf-8-sig'), delimiter=delimiter)
                if 'DIRECTORIO' not in (reader.fieldnames or []):
                    raise ValueError(f'llave DIRECTORIO ausente: {name}')
                for row in reader:
                    count += 1
                    directory = row['DIRECTORIO'].strip()
                    if directory in households:
                        seen.add(directory)
                    else:
                        unmatched += 1
        if count < 10:
            raise ValueError(f'archivo de apoyo ENPH vacío: {name}')
        report[name] = {'records': count, 'matched_households': len(seen),
                        'unmatched_household_records': unmatched,
                        'interpretation': 'supporting_file_not_additional_article_purchases'}
    return report


def run(out, household_zip, crosswalk_csv):
    out.mkdir(parents=True, exist_ok=True)
    with urlopen(Request(DDI_URL, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'}), timeout=60) as response:
        ddi = response.read(2_000_001)
    if len(ddi) > 2_000_000:
        raise ValueError('diccionario DDI demasiado grande')
    validate_dictionary(ddi)
    (out/'enph_dictionary.xml').write_bytes(ddi)
    for name, (download_id, *_rest) in {**FILES, **SUPPORT_FILES}.items():
        path = out/(name+'.zip')
        url = 'https://microdatos.dane.gov.co/index.php/catalog/566/download/'+download_id
        with urlopen(Request(url, headers={'User-Agent': 'ACPM-Colombia/1.0 (research)'}), timeout=90) as response, path.open('wb') as stream:
            size = 0
            while chunk := response.read(1_000_000):
                size += len(chunk)
                if size > 120_000_000:
                    raise ValueError(f'ZIP ENPH demasiado grande: {name}')
                stream.write(chunk)
    return summarize(out, household_zip, crosswalk_csv, save=True)


def summarize(out, household_zip, crosswalk_csv, save=False):
    files = {name: out/(name+'.zip') for name in {**FILES, **SUPPORT_FILES}}
    ddi = (out/'enph_dictionary.xml').read_bytes()
    households = household_ids(household_zip)
    report = {'files_sha256': {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()},
              'households_sha256': hashlib.sha256(household_zip.read_bytes()).hexdigest(),
              'crosswalk_sha256': hashlib.sha256(crosswalk_csv.read_bytes()).hexdigest(),
              'dictionary_sha256': hashlib.sha256(ddi).hexdigest(),
              'dictionary_checks': validate_dictionary(ddi),
              'checks': inspect(files, households, classify(crosswalk_csv)),
              'supporting_files': inspect_support(files, households)}
    if save:
        report['retrieved_at_utc'] = datetime.now(timezone.utc).isoformat()
        (out/'enph_microdata_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def verify(out, household_zip, crosswalk_csv):
    saved = json.loads((out/'enph_microdata_audit.json').read_text(encoding='utf-8'))
    current = summarize(out, household_zip, crosswalk_csv)
    if any(saved.get(key) != value for key, value in current.items()):
        raise ValueError('microdatos ENPH o diagnóstico modificados')
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--household-zip', type=Path, required=True)
    parser.add_argument('--crosswalk-csv', type=Path, required=True)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    action = verify if args.verify else run
    print(json.dumps(action(args.out, args.household_zip, args.crosswalk_csv), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
