from django import forms
from .models import Company, Department, Position


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("legal_name", "rnc", "address", "phone", "tss_employer_id", "srl_risk_extra")


class DepartmentForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ("company", "name", "manager")


class PositionForm(forms.ModelForm):
    class Meta:
        model = Position
        fields = ("name", "minimum_salary", "maximum_salary")
