from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords
from apps.common.models import TimeStampedModel


class Employee(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Activo"
        SUSPENDED = "SUSPENDED", "Suspendido"
        RETIRED = "RETIRED", "Retirado"

    class Sex(models.TextChoices):
        FEMALE = "F", "Femenino"
        MALE = "M", "Masculino"
        OTHER = "X", "Otro / no indicado"

    company = models.ForeignKey("organization.Company", on_delete=models.PROTECT, related_name="employees", verbose_name="Empresa")
    department = models.ForeignKey("organization.Department", on_delete=models.PROTECT, related_name="employees", verbose_name="Departamento")
    code = models.CharField("Código", max_length=30)
    national_id = models.CharField("Cédula", max_length=20, unique=True)
    first_name = models.CharField("Nombres", max_length=100)
    last_name = models.CharField("Apellidos", max_length=100)
    birth_date = models.DateField("Fecha de nacimiento", null=True, blank=True)
    sex = models.CharField("Sexo", max_length=1, choices=Sex.choices, blank=True)
    marital_status = models.CharField("Estado civil", max_length=40, blank=True)
    address = models.TextField("Dirección", blank=True)
    phone = models.CharField("Teléfono", max_length=30, blank=True)
    email = models.EmailField("Correo", blank=True)
    hire_date = models.DateField("Fecha de ingreso")
    termination_date = models.DateField("Fecha de salida", null=True, blank=True)
    status = models.CharField("Estado", max_length=12, choices=Status.choices, default=Status.ACTIVE)
    history = HistoricalRecords()

    class Meta:
        ordering = ["company", "last_name", "first_name"]
        constraints = [models.UniqueConstraint(fields=["company", "code"], name="uniq_employee_code_company")]
        verbose_name = "empleado"
        verbose_name_plural = "empleados"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def masked_national_id(self):
        return f"***-***{self.national_id[-4:]}" if len(self.national_id) >= 4 else "***"

    def __str__(self):
        return f"{self.code} — {self.full_name}"


class Contract(TimeStampedModel):
    class Kind(models.TextChoices):
        PERMANENT = "PERMANENT", "Indefinido"
        TEMPORARY = "TEMPORARY", "Temporal"
        PROJECT = "PROJECT", "Por obra"

    class Frequency(models.TextChoices):
        MONTHLY = "MONTHLY", "Mensual"
        BIWEEKLY = "BIWEEKLY", "Quincenal"

    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="contracts", verbose_name="Empleado")
    position = models.ForeignKey("organization.Position", on_delete=models.PROTECT, related_name="contracts", verbose_name="Puesto")
    kind = models.CharField("Tipo", max_length=12, choices=Kind.choices, default=Kind.PERMANENT)
    salary = models.DecimalField("Salario de la frecuencia", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    frequency = models.CharField("Frecuencia pactada", max_length=10, choices=Frequency.choices, default=Frequency.MONTHLY)
    start_date = models.DateField("Inicio")
    end_date = models.DateField("Fin", null=True, blank=True)
    is_current = models.BooleanField("Vigente", default=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["-start_date"]
        verbose_name = "contrato"
        verbose_name_plural = "contratos"

    def __str__(self):
        return f"{self.employee} — {self.get_frequency_display()} RD${self.salary}"


class SalaryHistory(TimeStampedModel):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="salary_history", verbose_name="Empleado")
    previous_salary = models.DecimalField("Salario anterior", max_digits=12, decimal_places=2)
    new_salary = models.DecimalField("Salario nuevo", max_digits=12, decimal_places=2)
    reason = models.CharField("Motivo", max_length=240)
    effective_date = models.DateField("Fecha efectiva")
    history = HistoricalRecords()

    class Meta:
        ordering = ["-effective_date"]
        verbose_name = "historial salarial"
        verbose_name_plural = "historiales salariales"


class BankAccount(TimeStampedModel):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="bank_accounts", verbose_name="Empleado")
    bank = models.CharField("Banco", max_length=120)
    account_type = models.CharField("Tipo de cuenta", max_length=40)
    account_number = models.CharField("Número de cuenta", max_length=80)
    is_primary = models.BooleanField("Principal", default=False)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "cuenta bancaria"
        verbose_name_plural = "cuentas bancarias"


class Dependent(TimeStampedModel):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="dependents", verbose_name="Empleado")
    name = models.CharField("Nombre", max_length=180)
    relationship = models.CharField("Parentesco", max_length=60)
    birth_date = models.DateField("Fecha de nacimiento", null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "dependiente"
        verbose_name_plural = "dependientes"


def employee_document_path(instance, filename):
    return f"employees/{instance.employee_id}/{filename}"


class EmployeeDocument(TimeStampedModel):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="documents", verbose_name="Empleado")
    document_type = models.CharField("Tipo de documento", max_length=80)
    file = models.FileField("Archivo", upload_to=employee_document_path)
    expires_on = models.DateField("Vence", null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "documento del empleado"
        verbose_name_plural = "documentos del empleado"
