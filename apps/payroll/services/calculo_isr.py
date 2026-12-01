from decimal import Decimal, ROUND_HALF_UP
from django.db.models import Q

from apps.parameters.models import IncomeTaxBracket
from .calculo_tss import MissingLegalParameter, money


def calculate_annual_isr(annual_taxable_income, year):
    """Apply the configured progressive annual scale for the requested fiscal year."""
    income = money(max(Decimal("0"), Decimal(annual_taxable_income)))
    brackets = list(IncomeTaxBracket.objects.filter(year=year).order_by("lower_bound"))
    if not brackets:
        raise MissingLegalParameter(f"No existe escala de ISR cargada para {year}.")
    selected = None
    for bracket in brackets:
        if income >= bracket.lower_bound and (bracket.upper_bound is None or income <= bracket.upper_bound):
            selected = bracket
    if selected is None:
        selected = brackets[0] if income < brackets[0].lower_bound else brackets[-1]
    tax = selected.fixed_tax + max(Decimal("0"), income - selected.lower_bound) * selected.marginal_rate
    return money(tax)


def calculate_period_isr(period_taxable_base, periods_per_year, year):
    annualized = money(Decimal(period_taxable_base) * Decimal(periods_per_year))
    annual_tax = calculate_annual_isr(annualized, year)
    return money(annual_tax / Decimal(periods_per_year))
