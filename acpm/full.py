"""Ejecuta una captura integral de fuentes y repite la auditoría sin conexión."""
import argparse
import json
from pathlib import Path

from . import __main__ as simulator
from . import audit, empirical, enph, enph_annex, enph_crosswalk, enph_incidence, enph_microdata, sources


def execute(root, config, offline=False):
    root = root.resolve()
    paths = {name: root/name for name in ('inputs', 'empirical', 'enph', 'enph_annex',
                                          'enph_crosswalk', 'enph_microdata', 'enph_incidence', 'results')}
    if offline:
        source_report = json.loads((paths['inputs']/'source_manifest.json').read_text(encoding='utf-8'))
        empirical_report = empirical.verify(paths['empirical'])
        household_report = enph.verify(paths['enph'])
        annex_report = enph_annex.verify(paths['enph_annex'])
        crosswalk_report = enph_crosswalk.verify(paths['enph_crosswalk'])
        microdata_report = enph_microdata.verify(paths['enph_microdata'], paths['enph']/'enph_households.zip',
                                                 paths['enph_crosswalk']/'enph_ipc_crosswalk.csv')
        incidence_report = enph_incidence.verify(paths['enph_incidence'], paths['enph']/'enph_households.zip',
                                                 paths['enph_annex']/'enph_category_weights.csv', config)
    else:
        source_report = sources.refresh(paths['inputs'])
        empirical_report = empirical.audit(paths['empirical'])
        household_report = enph.run(paths['enph'])
        annex_report = enph_annex.run(paths['enph_annex'])
        crosswalk_report = enph_crosswalk.run(paths['enph_crosswalk'])
        microdata_report = enph_microdata.run(paths['enph_microdata'], paths['enph']/'enph_households.zip',
                                              paths['enph_crosswalk']/'enph_ipc_crosswalk.csv')
        incidence_report = enph_incidence.run(paths['enph_incidence'], paths['enph']/'enph_households.zip',
                                              paths['enph_annex']/'enph_category_weights.csv', config)
    simulator.run(config, paths['inputs'], paths['results'], source_average=True,
                  enph_annex=paths['enph_annex'])
    audit_report = audit.check(paths['results'], config, paths['inputs'], paths['empirical'],
                               paths['enph'], paths['enph_annex'], paths['enph_crosswalk'],
                               paths['enph_microdata'], paths['enph_incidence'])
    if not audit_report['scenario_reproducible']:
        raise ValueError('la auditoría integral no superó todos los controles')
    report = {'mode': 'offline' if offline else 'download',
              'source_checks': source_report['checks'],
              'empirical_checks': empirical_report['checks'],
              'enph_valid_households': household_report['valid_households'],
              'enph_annex_areas': annex_report['areas'],
              'crosswalk_unique_articles': crosswalk_report['unique_articles'],
              'crosswalk_review_required_articles': crosswalk_report['review_required_articles'],
              'crosswalk_enph_division_only_articles': crosswalk_report['enph_division_only_articles'],
              'microdata_structure': microdata_report['checks'],
              'microdata_supporting_files': microdata_report['supporting_files'],
              'incidence_scenarios': [row for row in incidence_report['results'] if row['area'] == 'Total nacional'],
              'audit': audit_report}
    (root/'full_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=simulator.ROOT/'config/base.json')
    parser.add_argument('--offline', action='store_true', help='usa capturas locales y verifica sus hashes')
    args = parser.parse_args()
    print(json.dumps(execute(args.root, args.config, args.offline), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
