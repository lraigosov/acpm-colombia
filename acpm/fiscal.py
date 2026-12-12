"""Contabilidad condicional del FEPC; no calcula ahorro fiscal neto."""
import argparse
import json
from pathlib import Path
from .model import nonnegative, positive


def fepc_obligation(base_reference, target_reference, parity_price, baseline_gallons, target_gallons):
    """Compara compensación bruta usando precios de referencia, no PVP."""
    positive(base_reference, 'precio de referencia base')
    positive(target_reference, 'precio de referencia objetivo')
    positive(parity_price, 'precio de paridad')
    nonnegative(baseline_gallons, 'galones base')
    nonnegative(target_gallons, 'galones objetivo')
    base_gap = max(0, parity_price - base_reference)
    target_gap = max(0, parity_price - target_reference)
    baseline = base_gap * baseline_gallons
    target = target_gap * target_gallons
    return {'base_gap_cop_gallon': base_gap, 'target_gap_cop_gallon': target_gap,
            'baseline_gross_obligation_cop': baseline,
            'target_gross_obligation_cop': target,
            'gross_obligation_reduction_cop': baseline-target,
            'net_fiscal_saving_cop': None,
            'status': 'conditional_gross_fepc_accounting_not_net_fiscal_impact'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-reference-cop', type=float, required=True,
                        help='precio interno de referencia FEPC, no precio de venta al público')
    parser.add_argument('--target-reference-cop', type=float, required=True,
                        help='precio interno de referencia FEPC del escenario')
    parser.add_argument('--parity-cop', type=float, required=True)
    parser.add_argument('--baseline-gallons', type=float, required=True)
    parser.add_argument('--target-gallons', type=float, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = fepc_obligation(args.base_reference_cop, args.target_reference_cop, args.parity_cop,
                             args.baseline_gallons, args.target_gallons)
    result['assumptions'] = {'base_reference_cop_gallon': args.base_reference_cop,
                             'target_reference_cop_gallon': args.target_reference_cop,
                             'parity_cop_gallon': args.parity_cop,
                             'baseline_gallons': args.baseline_gallons,
                             'target_gallons': args.target_gallons}
    result['interpretation'] = 'Período y galones elegidos por el usuario; sin impuestos, pagos, dividendos ni deuda acumulada.'
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out/'fepc_scenario.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
