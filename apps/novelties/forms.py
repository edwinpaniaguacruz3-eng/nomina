from django.forms import modelform_factory
from .models import Absence, BonusCommission, Loan, ManualAdjustment, Overtime, Vacation

NOVELTY_MODELS = {
    "horas-extra": ("Horas extra", Overtime),
    "ausencias": ("Ausencias y licencias", Absence),
    "vacaciones": ("Vacaciones", Vacation),
    "bonos": ("Bonos y comisiones", BonusCommission),
    "ajustes": ("Descuentos y ajustes", ManualAdjustment),
    "prestamos": ("Préstamos", Loan),
}


def novelty_form(model):
    excluded = {"created_at", "updated_at", "history", "approved", "approved_by", "balance", "status"}
    excluded = [field.name for field in model._meta.fields if field.name in excluded]
    form_class = modelform_factory(model, exclude=excluded)
    for field in form_class.base_fields.values():
        widget = field.widget
        style = "form-select" if widget.__class__.__name__.startswith("Select") else "form-control"
        widget.attrs["class"] = f"{widget.attrs.get('class', '')} {style}".strip()
    return form_class
