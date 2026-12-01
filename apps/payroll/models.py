from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords
from apps.common.models import TimeStampedModel


class PayrollPeriod(TimeStampedModel):
    class Type(models.TextChoices):
        BIWEEKLY = "BIWEEKLY", "Quincenal"
        MONTHLY = "MONTHLY", "Mensual"
        CHRISTMAS_BONUS = "CHRISTMAS_BONUS", "Regalía pascual"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Abierto"
        CALCULATED = "CALCULATED", "Calculado"
        APPROVED = "APPROVED", "Aprobado"
        CLOSED = "CLOSED", "Cerrado"

    company = models.ForeignKey("organization.Company", on_delete=models.PROTECT, related_name="payroll_periods", verbose_name="Empresa")
    period_type = models.CharField("Tipo", max_length=20, choices=Type.choices)
    start_date = models.DateField("Desde")
    end_date = models.DateField("Hasta")
    payment_date = models.DateField("Fecha de pago")
    status = models.CharField("Estado", max_length=12, choices=Status.choices, default=Status.OPEN)
    history = HistoricalRecords()

    class Meta:
        ordering = ["-start_date"]
        constraints = [models.UniqueConstraint(fields=["company", "period_type", "start_date", "end_date"], name="uniq_payroll_period")]
        verbose_name = "período de nómina"
        verbose_name_plural = "períodos de nómina"

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "La fecha final debe ser igual o posterior a la inicial."})
        if self.payment_date and self.end_date and self.payment_date < self.end_date:
            raise ValidationError({"payment_date": "La fecha de pago no puede ser anterior al período."})

    def __str__(self):
        return f"{self.company} — {self.get_period_type_display()} {self.start_date}"


class PayrollRun(TimeStampedModel):
    period = models.OneToOneField(PayrollPeriod, on_delete=models.PROTECT, related_name="run", verbose_name="Período")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="created_payroll_runs")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_payroll_runs")
    total_gross = models.DecimalField("Total bruto", max_digits=14, decimal_places=2, default=Decimal("0"))
    total_deductions = models.DecimalField("Total descuentos", max_digits=14, decimal_places=2, default=Decimal("0"))
    total_net = models.DecimalField("Total neto", max_digits=14, decimal_places=2, default=Decimal("0"))
    total_employer_cost = models.DecimalField("Aportes patronales", max_digits=14, decimal_places=2, default=Decimal("0"))
    calculated_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "corrida de nómina"
        verbose_name_plural = "corridas de nómina"

    def __str__(self):
        return f"Corrida {self.period}"


class PayrollDetail(TimeStampedModel):
    run = models.ForeignKey(PayrollRun, on_delete=models.PROTECT, related_name="details", verbose_name="Corrida")
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="payroll_details", verbose_name="Empleado")
    gross_salary = models.DecimalField("Bruto", max_digits=12, decimal_places=2, default=Decimal("0"))
    tss_base = models.DecimalField("Base cotizable", max_digits=12, decimal_places=2, default=Decimal("0"))
    afp_employee = models.DecimalField("AFP empleado", max_digits=12, decimal_places=2, default=Decimal("0"))
    sfs_employee = models.DecimalField("SFS empleado", max_digits=12, decimal_places=2, default=Decimal("0"))
    income_tax = models.DecimalField("ISR", max_digits=12, decimal_places=2, default=Decimal("0"))
    other_deductions = models.DecimalField("Otros descuentos", max_digits=12, decimal_places=2, default=Decimal("0"))
    net_pay = models.DecimalField("Neto", max_digits=12, decimal_places=2, default=Decimal("0"))
    history = HistoricalRecords()

    class Meta:
        ordering = ["employee__last_name", "employee__first_name"]
        constraints = [models.UniqueConstraint(fields=["run", "employee"], name="uniq_payroll_employee_run")]
        verbose_name = "detalle de nómina"
        verbose_name_plural = "detalles de nómina"

    def __str__(self):
        return f"{self.employee} — neto RD${self.net_pay}"


class PayrollLine(TimeStampedModel):
    class Kind(models.TextChoices):
        EARNING = "EARNING", "Ingreso"
        DEDUCTION = "DEDUCTION", "Descuento"
        EMPLOYER = "EMPLOYER", "Aporte patronal"

    detail = models.ForeignKey(PayrollDetail, on_delete=models.PROTECT, related_name="lines")
    concept = models.ForeignKey("parameters.PayrollConcept", null=True, blank=True, on_delete=models.PROTECT)
    code = models.CharField("Código", max_length=40)
    description = models.CharField("Descripción", max_length=180)
    kind = models.CharField("Tipo", max_length=12, choices=Kind.choices)
    amount = models.DecimalField("Monto", max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["kind", "code"]
        verbose_name = "línea de nómina"
        verbose_name_plural = "líneas de nómina"


class EmployerContribution(TimeStampedModel):
    detail = models.OneToOneField(PayrollDetail, on_delete=models.PROTECT, related_name="employer_contributions")
    afp = models.DecimalField("AFP patronal", max_digits=12, decimal_places=2, default=Decimal("0"))
    sfs = models.DecimalField("SFS patronal", max_digits=12, decimal_places=2, default=Decimal("0"))
    srl = models.DecimalField("SRL", max_digits=12, decimal_places=2, default=Decimal("0"))
    infotep = models.DecimalField("INFOTEP", max_digits=12, decimal_places=2, default=Decimal("0"))

    @property
    def total(self):
        return self.afp + self.sfs + self.srl + self.infotep

    class Meta:
        verbose_name = "aporte patronal"
        verbose_name_plural = "aportes patronales"


class Payslip(TimeStampedModel):
    detail = models.OneToOneField(PayrollDetail, on_delete=models.PROTECT, related_name="payslip")
    file = models.FileField("Volante PDF", upload_to="payslips/%Y/%m/", blank=True)
    generated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "volante de pago"
        verbose_name_plural = "volantes de pago"
