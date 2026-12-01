from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from apps.common.models import TimeStampedModel


class User(AbstractUser):
    email = models.EmailField("Correo", unique=True)
    employee = models.OneToOneField(
        "employees.Employee", verbose_name="Empleado vinculado", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="user_account",
    )

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"


class AuditLog(TimeStampedModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField("Acción", max_length=40)
    model_name = models.CharField("Tabla", max_length=120)
    object_id = models.CharField("ID de registro", max_length=80, blank=True)
    before = models.JSONField("Antes", default=dict, blank=True)
    after = models.JSONField("Después", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"

    def __str__(self):
        return f"{self.action} {self.model_name} #{self.object_id}"
