"""Descarga verificable de las tablas oficiales usadas por el simulador."""
import argparse
import csv
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import StringIO
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

CREG_URL = 'https://creg.gov.co/publicaciones/15565/precios-de-combustibles-liquidos/'
DANE_URL = 'https://www.dane.gov.co/index.php/estadisticas-por-tema/precios-y-costos/indice-de-precios-al-consumidor-ipc/ipc-actualizacion-metodologica-2019/ipc-ponderadores'
ICTC_URL = 'https://www.dane.gov.co/files/operaciones/ICTC/Estructura-Ponderaciones-Canasta-ICTC.xlsx'
CITIES = ['Bogotá', 'Medellín', 'Cali', 'Barranquilla', 'Cartagena', 'Montería', 'Bucaramanga',
          'Villavicencio', 'Pereira', 'Manizales', 'Ibagué', 'Pasto', 'Cúcuta']
GROUPS = ['pobres', 'vulnerables', 'clase_media', 'ingresos_altos', 'total']


def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(c)).strip()


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.captions = []
        self.table = None
        self.row = None
        self.cell = None
        self.text_chunks = []
        self.caption = None
        self.current_caption = ''

    def handle_starttag(self, tag, attrs):
        if tag == 'table' and self.table is None:
            self.table = []
            self.current_caption = ''
        elif self.table is not None and tag == 'caption':
            self.caption = []
        elif self.table is not None and tag == 'tr':
            self.row = []
        elif self.row is not None and tag in ('td', 'th'):
            self.cell = []

    def handle_data(self, data):
        self.text_chunks.append(data)
        if self.caption is not None:
            self.caption.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == 'caption' and self.caption is not None:
            self.current_caption = ' '.join(''.join(self.caption).split())
            self.caption = None
        elif tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == 'table' and self.table is not None:
            self.tables.append(self.table)
            self.captions.append(self.current_caption)
            self.table = None


def parse_creg(html):
    parser = Tables()
    parser.feed(html)
    plain = ' '.join(' '.join(parser.text_chunks).split())
    month_names = {'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5,
                   'junio': 6, 'julio': 7, 'agosto': 8, 'septiembre': 9,
                   'octubre': 10, 'noviembre': 11, 'diciembre': 12}
    fallback = re.findall(r'vigencia\s+(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(20\d{2})', normalize(plain))
    candidates = []
    for table, caption in zip(parser.tables, parser.captions):
        matches = {normalize(cell): row for row in table if len(row) >= 3
                   for cell in row[:2] if cell}
        if all(normalize(city) in matches for city in CITIES):
            dates = re.findall(r'vigentes\s+a\s+partir\s+del\s+(\d{1,2})\s+de\s+([a-z]+)\s+de(?:l)?\s+(20\d{2})',
                               normalize(caption)) or fallback
            if not dates:
                raise ValueError('fecha de vigencia CREG ausente')
            day, month, year = dates[0]
            valid_from = f'{int(year):04d}-{month_names[month]:02d}-{int(day):02d}'
            candidates.append((valid_from, matches))
    if not candidates:
        raise ValueError('no se encontró la tabla de 13 ciudades de la CREG')
    valid_from, matches = max(candidates, key=lambda item: item[0])
    result = []
    for city in CITIES:
        raw = matches[normalize(city)][-1].strip()
        if not re.fullmatch(r'\d{1,2}\.\d{3}', raw):
            raise ValueError(f'precio CREG inválido: {city}: {raw}')
        price = int(raw.replace('.', ''))
        if not 5000 <= price <= 50000:
            raise ValueError(f'precio CREG fuera de rango: {city}')
        result.append({'city': city, 'acpm_cop_gallon': price,
                       'valid_from': valid_from, 'source_id': 'S01'})
    return result


def parse_dane(html):
    parser = Tables()
    parser.feed(html)
    for table in parser.tables:
        matches = {normalize(row[0]): row for row in table if len(row) >= 6 and row[0]}
        food = next((row for name, row in matches.items() if name.startswith('alimentos y bebidas no alcoholicas')), None)
        transport = matches.get('transporte')
        if food and transport:
            result = []
            for index, group in enumerate(GROUPS, 1):
                f, t = float(food[index].replace(',', '.')), float(transport[index].replace(',', '.'))
                if not (0 <= f <= 100 and 0 <= t <= 100 and f + t <= 100):
                    raise ValueError(f'ponderadores DANE inválidos: {group}')
                result.append({'group': group, 'food_pct': f, 'transport_pct': t, 'source_id': 'S03'})
            return result
    raise ValueError('no se encontró la tabla de divisiones IPC del DANE')


def download(url):
    request = Request(url, headers={'User-Agent': 'ACPM-Colombia/1.0 (research; source verification)'})
    with urlopen(request, timeout=30) as response:
        if response.url != url:
            raise ValueError(f'redirección inesperada: {response.url}')
        content = response.read(3_000_001)
    if len(content) > 3_000_000:
        raise ValueError('fuente demasiado grande')
    return content


def parse_ictc(content):
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError('actualizar ICTC requiere instalar requirements-data.txt') from exc
    book = openpyxl.load_workbook(BytesIO(content), read_only=True, data_only=True)
    groups = {}
    for sheet in book:
        for row in sheet.iter_rows(values_only=True):
            if row[0] == 'Grupo' and row[1] in (30000, 40000, 50000, 60000):
                groups[row[1]] = row
    if len(groups) != 4:
        raise ValueError('grupos ICTC incompletos')
    for index in range(3, 9):
        total = sum(float(row[index]) for row in groups.values())
        if abs(total - 100) > .1:
            raise ValueError(f'ponderaciones ICTC no suman 100%: columna {index}')
    row = groups[30000]
    return [{'vehicle_axles': label, 'fuel_group_pct': row[index], 'source_id': 'S05'}
            for index, label in enumerate(('total', '2', '3', '4', '5', '6'), 3)]


def csv_bytes(rows):
    stream = StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


def refresh(out, creg_url=CREG_URL, dane_url=DANE_URL, ictc_url=ICTC_URL):
    """Valida ambas fuentes antes de reemplazar cualquier CSV del destino."""
    raw = {'creg': download(creg_url), 'dane': download(dane_url), 'ictc': download(ictc_url)}
    cities = parse_creg(raw['creg'].decode('utf-8', 'replace'))
    groups = parse_dane(raw['dane'].decode('utf-8', 'replace'))
    ictc = parse_ictc(raw['ictc'])
    files = {'creg_source.html': raw['creg'], 'dane_source.html': raw['dane'],
             'ictc_source.xlsx': raw['ictc'], 'creg_prices.csv': csv_bytes(cities),
             'ipc_weights.csv': csv_bytes(groups), 'ictc_fuel_weights.csv': csv_bytes(ictc)}
    manifest = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
                'sources': {'creg': creg_url, 'dane': dane_url, 'ictc': ictc_url},
                'sha256': {name: hashlib.sha256(content).hexdigest() for name, content in files.items()},
                'checks': {'city_count': len(cities), 'income_group_count': len(groups),
                           'ictc_vehicle_classes': len(ictc)}}
    files['source_manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    out.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        temp = out / (name + '.tmp')
        temp.write_bytes(content)
        temp.replace(out / name)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--creg-url', default=CREG_URL)
    parser.add_argument('--dane-url', default=DANE_URL)
    parser.add_argument('--ictc-url', default=ICTC_URL)
    args = parser.parse_args()
    print(json.dumps(refresh(args.out, args.creg_url, args.dane_url, args.ictc_url), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
