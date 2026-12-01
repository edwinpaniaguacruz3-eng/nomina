from django import forms
from .models import PayrollPeriod
from apps.common.forms import apply_bootstrap_classes


class PayrollPeriodForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        apply_bootstrap_classes(self)

    class Meta:
        model = PayrollPeriod
        fields = ("company", "period_type", "start_date", "end_date", "payment_date")
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "payment_date": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "La fecha final debe ser igual o posterior a la inicial.")
        if start and end:
            overlap = PayrollPeriod.objects.filter(company=data.get("company"), period_type=data.get("period_type"), start_date__lte=end, end_date__gte=start).exclude(period_type=PayrollPeriod.Type.CHRISTMAS_BONUS)
            if self.instance.pk:
                overlap = overlap.exclude(pk=self.instance.pk)
            if data.get("period_type") != PayrollPeriod.Type.CHRISTMAS_BONUS and overlap.exists():
                self.add_error(None, "Este período se solapa con otro período regular de la empresa.")
        return data
