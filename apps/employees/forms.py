from django import forms
from .models import Contract, Employee
from apps.common.forms import apply_bootstrap_classes


class EmployeeForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self)

    class Meta:
        model = Employee
        fields = ("company", "department", "code", "national_id", "first_name", "last_name", "birth_date", "sex", "marital_status", "address", "phone", "email", "hire_date", "termination_date", "status")
        widgets = {"birth_date": forms.DateInput(attrs={"type": "date"}), "hire_date": forms.DateInput(attrs={"type": "date"}), "termination_date": forms.DateInput(attrs={"type": "date"})}

    def clean(self):
        cleaned = super().clean()
        company = cleaned.get("company")
        department = cleaned.get("department")
        if company and department and department.company_id != company.id:
            self.add_error("department", "El departamento debe pertenecer a la empresa seleccionada.")
        return cleaned


class ContractForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self)

    class Meta:
        model = Contract
        fields = ("employee", "position", "kind", "salary", "frequency", "start_date", "end_date", "is_current")
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}), "end_date": forms.DateInput(attrs={"type": "date"})}
