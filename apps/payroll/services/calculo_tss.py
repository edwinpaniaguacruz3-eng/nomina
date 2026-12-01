from decimal import Decimal, ROUND_HALF_UP

from apps.parameters.models import ContributionParameter, MinimumWage

CENT = Decimal("0.01")


class MissingLegalParameter(ValueError):
    pass


def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def active_parameter(model, date, **filters):
    query = model.objects.filter(effective_from__lte=date, **filters).filter(
        models_q_effective(date)
    ).order_by("-effective_from")
    item = query.first()
    if item is None:
        raise MissingLegalParameter(f"No existe {model._meta.verbose_name} vigente al {date}.")
    return item


def models_q_effective(date):
    from django.db.models import Q
    return Q(effective_until__isnull=True) | Q(effective_until__gte=date)


def calculate_tss(base, date, company, periods_per_year=12):
    """Calculate employee/employer AFP, SFS, and employer SRL using dated parameters.

    Contribution caps are monthly caps prorated to the payroll frequency.
    Rates are sourced from administrator-managed effective-dated records.
    """
    base = money(base)
    minimum = active_parameter(MinimumWage, date)
    params = {
        p.code: p for p in ContributionParameter.objects.filter(
            code__in=["AFP", "SFS", "SRL"], effective_from__lte=date,
        ).filter(models_q_effective(date)).order_by("code", "-effective_from")
    }
    # Keep only the latest record per code.
    for code in list(params):
        params[code] = ContributionParameter.objects.filter(
            code=code, effective_from__lte=date,
        ).filter(models_q_effective(date)).order_by("-effective_from").first()
    for code in ("AFP", "SFS", "SRL"):
        if not params.get(code):
            raise MissingLegalParameter(f"Falta el parámetro TSS {code} vigente al {date}.")

    period_divisor = Decimal(periods_per_year) / Decimal("12")
    result = {}
    for code in ("AFP", "SFS", "SRL"):
        param = params[code]
        cap = None
        if param.salary_cap_multiples is not None:
            cap = money(minimum.amount * param.salary_cap_multiples / period_divisor)
        contribution_base = min(base, cap) if cap is not None else base
        employee_amount = money(contribution_base * param.employee_rate)
        employer_rate = param.employer_rate
        if code == "SRL":
            employer_rate += company.srl_risk_extra
        result[code] = {
            "base": contribution_base,
            "employee": employee_amount,
            "employer": money(contribution_base * employer_rate),
            "employee_rate": param.employee_rate,
            "employer_rate": employer_rate,
        }
    return result
