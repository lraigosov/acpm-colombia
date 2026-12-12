"""Funciones puras. Tasas en fracción (0.10 = 10%); IPC en puntos porcentuales."""
import math


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name}: número finito requerido")
    return value


def positive(value, name):
    if finite(value, name) <= 0:
        raise ValueError(f"{name}: debe ser positivo")
    return value


def nonnegative(value, name):
    if finite(value, name) < 0:
        raise ValueError(f"{name}: debe ser no negativo")
    return value


def fraction(value, name):
    if not 0 <= finite(value, name) <= 1:
        raise ValueError(f"{name}: debe estar entre 0 y 1")
    return value


def price_change(base, target):
    return positive(target, 'precio final') / positive(base, 'precio base') - 1


def operating_change(base, target, fuel_share, saving=0):
    """Variación de costo total para igual producción, sin CAPEX ni otros cambios."""
    w = fraction(fuel_share, 'participación combustible')
    e = fraction(saving, 'reducción consumo')
    return w * ((1 + price_change(base, target)) * (1 - e) - 1)


def break_even_saving(base, target):
    """Reducción de consumo que compensa el alza del precio; cero si no hay alza."""
    return max(0.0, 1 - positive(base, 'precio base') / positive(target, 'precio final'))


def inflation_sensitivities(base, target, corfi_beta, low, high):
    """No son un intervalo estadístico; coeficientes de fuentes externas."""
    for name, x in [('corfi', corfi_beta), ('bajo', low), ('alto', high)]:
        nonnegative(x, name)
    if low > high:
        raise ValueError('coeficientes bajo/alto invertidos')
    delta = price_change(base, target)
    gap = (target - base) / 1000
    return {'corfi_linear_pp': delta * 100 * corfi_beta,
            'press_low_pp': gap * low, 'press_high_pp': gap * high}


def household_cost(budget, weights, shocks):
    """Canasta fija, efecto de nivel de precios; no es flujo mensual de inflación."""
    nonnegative(budget, 'presupuesto')
    if set(weights) != set(shocks) or not weights:
        raise ValueError('categorías de ponderaciones y shocks deben coincidir')
    if not math.isclose(sum(fraction(v, k) for k, v in weights.items()), 1, abs_tol=1e-8):
        raise ValueError('ponderaciones deben sumar 1')
    if any(finite(v, k) < -1 for k, v in shocks.items()):
        raise ValueError('shock de precio menor a -100%')
    rate = sum(weights[k] * shocks[k] for k in weights)
    return {'price_level_change_pct': rate * 100,
            'monthly_extra_cop': budget * rate, 'annualized_extra_cop': budget * rate * 12}


def freight_price_effect(operating_rate, logistics_share, pass_through):
    """Primer orden: fracción del precio final atribuible al flete; traslado único."""
    return finite(operating_rate, 'cambio costo') * fraction(logistics_share, 'participación logística') * fraction(pass_through, 'traslado')


def fleet_metrics(base, target, gallons, tonne_km, saving, investment, extra_maintenance=0):
    positive(base, 'precio base'); positive(target, 'precio final')
    nonnegative(gallons, 'galones'); positive(tonne_km, 'toneladas-km')
    fraction(saving, 'eficiencia'); nonnegative(investment, 'inversión'); nonnegative(extra_maintenance, 'mantenimiento adicional')
    after_gallons = gallons * (1 - saving)
    saved = (gallons - after_gallons) * target - extra_maintenance
    return {'monthly_fuel_before_cop': gallons * base,
            'monthly_fuel_target_no_efficiency_cop': gallons * target,
            'monthly_fuel_target_efficiency_cop': after_gallons * target,
            'monthly_fuel_increase_vs_base_cop': after_gallons * target - gallons * base,
            'monthly_net_saving_vs_no_efficiency_cop': saved,
            'simple_payback_months': investment / saved if saved > 0 else None,
            'gallons_per_1000_tonne_km_before': gallons / tonne_km * 1000,
            'gallons_per_1000_tonne_km_after': after_gallons / tonne_km * 1000}
