"""Visualizaciones opcionales de los CSV ya calculados."""
import csv
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
def rows(out, name):
    with (out/name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def save(fig, out, name):
    fig.tight_layout(rect=(0,.05,1,1))
    fig.savefig(out/name,dpi=160,bbox_inches='tight')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'outputs')
    parser.add_argument('--budget', type=float, default=None,
                        help='Presupuesto mensual de la canasta que se grafica; por defecto, el del escenario base')
    args = parser.parse_args()
    out = args.out
    summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
    d = rows(out, 'price_sensitivity.csv')
    fig, ax = plt.subplots(figsize=(9,5))
    p = [float(r['target_cop']) for r in d]
    ax.plot(p,[float(r['operating_change_pct']) for r in d],marker='o',label='Cambio de costo operativo')
    ax.plot(p,[float(r['break_even_saving_pct']) for r in d],marker='s',label='Reducción de galones para neutralizar alza')
    ax.set(title='ACPM: sensibilidad de costos y eficiencia',xlabel='Precio objetivo (COP/galón)',ylabel='Porcentaje (%)')
    ax.legend(); ax.grid(alpha=.2)
    fig.text(.1,.015,f"Simulación: precio base ${summary['base_cop_gallon']:,.0f}; no es pronóstico.",fontsize=9)
    save(fig,out,'costos_eficiencia.png')
    all_households = rows(out, 'household_baskets.csv')
    available_budgets = {float(r['budget_cop']) for r in all_households}
    budget = args.budget if args.budget is not None else (2e6 if 2e6 in available_budgets else min(available_budgets))
    h = [r for r in all_households if float(r['budget_cop']) == budget]
    if not h:
        raise ValueError('el presupuesto solicitado no existe en household_baskets.csv')
    groups = list(dict.fromkeys(r['group'] for r in h))
    scenarios = list(dict.fromkeys(r['scenario'] for r in h))
    fig, ax = plt.subplots(figsize=(10,5.5))
    x = list(range(len(groups)))
    width = .72 / len(scenarios)
    for j, scenario in enumerate(scenarios):
        values = [float(next(r['monthly_extra_cop'] for r in h if r['group']==g and r['scenario']==scenario)) for g in groups]
        bars = ax.bar([i+(j-(len(scenarios)-1)/2)*width for i in x],values,width=width,label=scenario.capitalize())
        ax.bar_label(bars,labels=[f'{v/1000:.1f}k' for v in values],fontsize=8,padding=3)
    ax.set_xticks(x,[g.replace('_',' ').capitalize() for g in groups],rotation=18,ha='right')
    ax.set(title='Sobrecosto mensual: canastas y supuestos de estrés',ylabel=f'COP al mes, presupuesto fijo ${budget:,.0f}')
    values_all = [float(r['monthly_extra_cop']) for r in h]
    lower, upper = min(0, min(values_all)), max(0, max(values_all))
    margin = max(1, (upper-lower)*.15)
    ax.legend(); ax.grid(axis='y',alpha=.2); ax.set_ylim(lower-margin, upper+margin)
    fig.text(.08,.015,'Ponderadores DANE 2019 (excepto ejemplo expuesto); shocks de precios hipotéticos.',fontsize=9)
    save(fig,out,'hogares.png')

if __name__=='__main__': main()
