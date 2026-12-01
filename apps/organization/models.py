from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords
from apps.common.models import TimeStampedModel


class Company(TimeStampedModel):
    legal_name = models.CharField("Razón social", max_length=180)
    rnc = models.CharField("RNC", max_length=20, unique=True)
    address = models.TextField("Dirección", blank=True)
    phone = models.CharField("Teléfono", max_length=30, blank=True)
    tss_employer_id = models.CharField("Registro patronal TSS", max_length=40, blank=True)
    srl_risk_extra = models.DecimalField(
        "Tasa adicional SRL por riesgo", max_digits=6, decimal_places=5,
        default=Decimal("0.00100"), validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("0.00300"))],
        help_text="Fracción adicional (0.001 = 0.10%); confirmar la asignada por IDOPPRIL.",
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ["legal_name"]
        verbose_name = "empresa"
        verbose_name_plural = "empresas"

    def __str__(self):
        return self.legal_name


class Department(TimeStampedModel):
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="departments", verbose_name="Empresa")
    name = models.CharField("Nombre", max_length=120)
    manager = models.ForeignKey("employees.Employee", null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_departments", verbose_name="Jefe")
    history = HistoricalRecords()

    class Meta:
        ordering = ["company", "name"]
        constraints = [models.UniqueConstraint(fields=["company", "name"], name="uniq_department_company_name")]
        verbose_name = "departamento"
        verbose_name_plural = "departamentos"

    def __str__(self):
        return f"{self.company}: {self.name}"


class Position(TimeStampedModel):
    name = models.CharField("Nombre del puesto", max_length=120, unique=True)
    minimum_salary = models.DecimalField("Salario mínimo", max_digits=12, decimal_places=2, null=True, blank=True)
    maximum_salary = models.DecimalField("Salario máximo", max_digits=12, decimal_places=2, null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["name"]
        verbose_name = "puesto"
        verbose_name_plural = "puestos"

    def __str__(self):
        return self.name
