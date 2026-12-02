from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords
from apps.common.models import TimeStampedModel


class Overtime(TimeStampedModel):
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="overtime", verbose_name="Empleado")
    date = models.DateField("Fecha")
    hours = models.DecimalField("Horas", max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    category = models.CharField("Tipo", max_length=12, choices=[("DAY", "Diurna"), ("NIGHT", "Nocturna"), ("HOLIDAY", "Feriado / descanso")])
    approved = models.BooleanField("Aprobada", default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_overtime")
    history = HistoricalRecords()

    class Meta:
        ordering = ["date", "employee"]
        verbose_name = "hora extra"
        verbose_name_plural = "horas extra"

    def __str__(self):
        return f"{self.employee} — {self.hours} h ({self.date})"


class Absence(TimeStampedModel):
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="absences", verbose_name="Empleado")
    leave_type = models.ForeignKey("parameters.LeaveType", on_delete=models.PROTECT, verbose_name="Tipo de licencia")
    start_date = models.DateField("Desde")
    end_date = models.DateField("Hasta")
    days = models.DecimalField("Días", max_digits=6, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    approved = models.BooleanField("Aprobada", default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_absences")
    history = HistoricalRecords()

    class Meta:
        ordering = ["-start_date"]
        verbose_name = "ausencia"
        verbose_name_plural = "ausencias"

    def __str__(self):
        return f"{self.employee.full_name} — {self.leave_type} ({self.days:g} días, {self.start_date:%d/%m/%Y})"


class Vacation(TimeStampedModel):
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="vacations", verbose_name="Empleado")
    accrual_year = models.PositiveSmallIntegerField("Año de acumulación")
    days_earned = models.DecimalField("Días ganados", max_digits=6, decimal_places=2, default=Decimal("0"))
    days_taken = models.DecimalField("Días tomados", max_digits=6, decimal_places=2, default=Decimal("0"))
    start_date = models.DateField("Inicio del disfrute", null=True, blank=True)
    end_date = models.DateField("Fin del disfrute", null=True, blank=True)
    approved = models.BooleanField("Aprobada", default=False)
    history = HistoricalRecords()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "accrual_year"], name="uniq_vacation_employee_year")]
        verbose_name = "vacación"
        verbose_name_plural = "vacaciones"

    def __str__(self):
        return f"{self.employee.full_name} — vacaciones {self.accrual_year} ({self.days_taken:g} de {self.days_earned:g} días)"


class BonusCommission(TimeStampedModel):
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="bonuses", verbose_name="Empleado")
    period = models.ForeignKey("payroll.PayrollPeriod", on_delete=models.PROTECT, related_name="bonuses", verbose_name="Período")
    concept = models.ForeignKey("parameters.PayrollConcept", on_delete=models.PROTECT, verbose_name="Concepto")
    amount = models.DecimalField("Monto", max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    description = models.CharField("Descripción", max_length=180, blank=True)
    approved = models.BooleanField("Aprobada", default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_bonuses")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "bono o comisión"
        verbose_name_plural = "bonos y comisiones"

    def __str__(self):
        return f"{self.employee.full_name} — {self.concept} RD${self.amount:,.2f}"


class ManualAdjustment(TimeStampedModel):
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="adjustments", verbose_name="Empleado")
    period = models.ForeignKey("payroll.PayrollPeriod", on_delete=models.PROTECT, related_name="adjustments", verbose_name="Período")
    concept = models.ForeignKey("parameters.PayrollConcept", on_delete=models.PROTECT, verbose_name="Concepto")
    amount = models.DecimalField("Monto", max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    description = models.CharField("Descripción", max_length=180)
    approved = models.BooleanField("Aprobado", default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_adjustments")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "ajuste de nómina"
        verbose_name_plural = "ajustes de nómina"

    def __str__(self):
        return f"{self.employee.full_name} — {self.concept} RD${self.amount:,.2f}"


class Loan(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Activo"
        PAID = "PAID", "Pagado"
        CANCELLED = "CANCELLED", "Cancelado"

    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="loans", verbose_name="Empleado")
    total_amount = models.DecimalField("Monto original", max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    installment_amount = models.DecimalField("Cuota por período", max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    balance = models.DecimalField("Saldo", max_digits=12, decimal_places=2)
    start_date = models.DateField("Inicio")
    status = models.CharField("Estado", max_length=12, choices=Status.choices, default=Status.ACTIVE)
    history = HistoricalRecords()

    class Meta:
        ordering = ["-start_date"]
        verbose_name = "préstamo"
        verbose_name_plural = "préstamos"

    def __str__(self):
        return f"Préstamo #{self.pk} — {self.employee} (RD${self.balance})"


class LoanDeduction(TimeStampedModel):
    loan = models.ForeignKey(Loan, on_delete=models.PROTECT, related_name="deductions")
    payroll_detail = models.ForeignKey("payroll.PayrollDetail", on_delete=models.PROTECT, related_name="loan_deductions")
    amount = models.DecimalField("Monto descontado", max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    payment_date = models.DateField("Fecha de pago")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["loan", "payroll_detail"], name="uniq_loan_deduction_detail")]
        verbose_name = "cuota de préstamo"
        verbose_name_plural = "cuotas de préstamos"
