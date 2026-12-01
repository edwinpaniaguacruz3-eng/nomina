from decimal import Decimal
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from simple_history.models import HistoricalRecords
from apps.common.models import TimeStampedModel


class EffectiveDatedModel(TimeStampedModel):
    effective_from = models.DateField("Vigente desde")
    effective_until = models.DateField("Vigente hasta", null=True, blank=True)
    source = models.URLField("Fuente oficial", blank=True)
    verified_on = models.DateField("Verificado el", null=True, blank=True)

    class Meta:
        abstract = True


class MinimumWage(EffectiveDatedModel):
    amount = models.DecimalField("Salario mínimo nacional cotizable", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    history = HistoricalRecords()

    class Meta:
        ordering = ["-effective_from"]
        verbose_name = "salario mínimo cotizable"
        verbose_name_plural = "salarios mínimos cotizables"

    def __str__(self):
        return f"RD${self.amount} desde {self.effective_from}"


class ContributionParameter(EffectiveDatedModel):
    class Code(models.TextChoices):
        AFP = "AFP", "AFP / pensiones"
        SFS = "SFS", "SFS / salud"
        SRL = "SRL", "Riesgos laborales"
        INFOTEP = "INFOTEP", "INFOTEP"

    code = models.CharField("Concepto", max_length=12, choices=Code.choices)
    employee_rate = models.DecimalField("Tasa del trabajador", max_digits=7, decimal_places=6, default=Decimal("0"), validators=[MinValueValidator(0), MaxValueValidator(1)])
    employer_rate = models.DecimalField("Tasa del empleador", max_digits=7, decimal_places=6, default=Decimal("0"), validators=[MinValueValidator(0), MaxValueValidator(1)])
    salary_cap_multiples = models.DecimalField("Tope en salarios mínimos", max_digits=5, decimal_places=2, null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["code", "-effective_from"]
        constraints = [models.UniqueConstraint(fields=["code", "effective_from"], name="uniq_contribution_effective_date")]
        verbose_name = "parámetro de aporte"
        verbose_name_plural = "parámetros de aportes"

    def __str__(self):
        return f"{self.get_code_display()} desde {self.effective_from}"


class IncomeTaxBracket(EffectiveDatedModel):
    year = models.PositiveSmallIntegerField("Año fiscal")
    lower_bound = models.DecimalField("Desde (RD$)", max_digits=14, decimal_places=2, validators=[MinValueValidator(0)])
    upper_bound = models.DecimalField("Hasta (RD$)", max_digits=14, decimal_places=2, null=True, blank=True)
    fixed_tax = models.DecimalField("Impuesto fijo del tramo (RD$)", max_digits=14, decimal_places=2, default=Decimal("0"))
    marginal_rate = models.DecimalField("Tasa marginal", max_digits=7, decimal_places=6, validators=[MinValueValidator(0), MaxValueValidator(1)])
    history = HistoricalRecords()

    class Meta:
        ordering = ["year", "lower_bound"]
        constraints = [models.UniqueConstraint(fields=["year", "lower_bound"], name="uniq_isr_year_lower")]
        verbose_name = "tramo de ISR"
        verbose_name_plural = "tramos de ISR"

    def __str__(self):
        return f"ISR {self.year}: {self.lower_bound} — {self.upper_bound or '∞'}"


class PayrollConcept(TimeStampedModel):
    class Kind(models.TextChoices):
        EARNING = "EARNING", "Ingreso"
        DEDUCTION = "DEDUCTION", "Descuento"
        EMPLOYER = "EMPLOYER", "Aporte patronal"

    code = models.SlugField("Código", max_length=40, unique=True)
    name = models.CharField("Nombre", max_length=120)
    kind = models.CharField("Tipo", max_length=12, choices=Kind.choices)
    taxable_for_isr = models.BooleanField("Grava ISR", default=True)
    contributes_to_tss = models.BooleanField("Cotiza a TSS", default=True)
    contributes_to_infotep = models.BooleanField("Base INFOTEP", default=False)
    active = models.BooleanField("Activo", default=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["name"]
        verbose_name = "concepto de nómina"
        verbose_name_plural = "conceptos de nómina"

    def __str__(self):
        return self.name


class LeaveType(TimeStampedModel):
    name = models.CharField("Nombre", max_length=100, unique=True)
    paid = models.BooleanField("Con goce de sueldo", default=True)
    maximum_days = models.PositiveSmallIntegerField("Máximo de días", null=True, blank=True)

    class Meta:
        verbose_name = "tipo de licencia"
        verbose_name_plural = "tipos de licencia"

    def __str__(self):
        return self.name


class Holiday(TimeStampedModel):
    date = models.DateField("Fecha", unique=True)
    name = models.CharField("Nombre", max_length=120)

    class Meta:
        ordering = ["date"]
        verbose_name = "feriado"
        verbose_name_plural = "feriados"

    def __str__(self):
        return f"{self.date}: {self.name}"


class OvertimeRule(EffectiveDatedModel):
    class Category(models.TextChoices):
        DAY = "DAY", "Diurna"
        NIGHT = "NIGHT", "Nocturna"
        HOLIDAY = "HOLIDAY", "Feriado / descanso"

    category = models.CharField("Tipo de hora extra", max_length=12, choices=Category.choices)
    multiplier = models.DecimalField("Multiplicador sobre hora ordinaria", max_digits=6, decimal_places=3, validators=[MinValueValidator(Decimal("1"))])
    history = HistoricalRecords()

    class Meta:
        ordering = ["category", "-effective_from"]
        constraints = [models.UniqueConstraint(fields=["category", "effective_from"], name="uniq_overtime_rule_date")]
        verbose_name = "regla de hora extra"
        verbose_name_plural = "reglas de horas extra"


class WorkCalculationParameter(EffectiveDatedModel):
    monthly_work_days = models.DecimalField("Divisor de días mensuales", max_digits=5, decimal_places=2, default=Decimal("23.83"))
    hours_per_work_day = models.DecimalField("Horas de jornada ordinaria", max_digits=4, decimal_places=2, default=Decimal("8.00"))
    history = HistoricalRecords()

    class Meta:
        ordering = ["-effective_from"]
        verbose_name = "parámetro de jornada"
        verbose_name_plural = "parámetros de jornada"
