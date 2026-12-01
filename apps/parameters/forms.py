from django.forms import modelform_factory
from apps.common.forms import apply_bootstrap_classes
from .models import ContributionParameter, Holiday, IncomeTaxBracket, LeaveType, MinimumWage, OvertimeRule, PayrollConcept, WorkCalculationParameter

PARAMETER_MODELS = {
    "salario-minimo": ("Salarios mínimos", MinimumWage),
    "tss": ("Aportes TSS e INFOTEP", ContributionParameter),
    "isr": ("Escalas de ISR", IncomeTaxBracket),
    "conceptos": ("Conceptos de nómina", PayrollConcept),
    "licencias": ("Tipos de licencia", LeaveType),
    "feriados": ("Feriados", Holiday),
    "horas-extra": ("Reglas de horas extra", OvertimeRule),
    "jornada": ("Divisor de jornada", WorkCalculationParameter),
}

EXCLUDED_FIELDS = ("created_at", "updated_at", "history")


def form_for(model):
    excluded = [name for name in EXCLUDED_FIELDS if any(field.name == name for field in model._meta.fields)]
    form_class = modelform_factory(model, exclude=excluded)
    for field in form_class.base_fields.values():
        widget = field.widget
        style = "form-select" if widget.__class__.__name__.startswith("Select") else "form-control"
        widget.attrs["class"] = f"{widget.attrs.get('class', '')} {style}".strip()
    return form_class
